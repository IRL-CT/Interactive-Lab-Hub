"""Driver for the mini thermal printers that use the WalkPrint app (YHK-xxxx, YMP-xx, ...).

WalkPrint talks to these printers with a small ESC/POS-style command set, over
Classic Bluetooth serial (RFCOMM) on some firmware and BLE on others:

    1B 40                       reset
    1D 49 F0 nn                 print density, nn = 5..30
    1D 76 30 00 xL xH yL yH ..  raster image: x = bytes per row, y = rows,
                                then 1 bit per dot, 1 = black, MSB first
    0A                          feed one line
    1E 47 03 / 1D 67 39 / 1D 67 69   status / serial number / model queries

Usage:
    python -m mailbox.printer scan            find the printer's address
    python -m mailbox.printer probe           connect and show what it answers
    python -m mailbox.printer test            print a test page
    python -m mailbox.printer print FILE      print an image
"""
from __future__ import annotations

import argparse
import asyncio
import errno
import shutil
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import config

INIT = b"\x1b\x40"
RASTER = b"\x1d\x76\x30\x00"
QUERIES = {"status": b"\x1e\x47\x03", "serial": b"\x1d\x67\x39", "model": b"\x1d\x67\x69"}
KNOWN_NAMES = ("YHK", "YMP", "MX", "MPT", "MTP", "PRINTER")

# (chunk bytes, seconds between chunks). BLE writes have no flow control, so
# they must stay near the speed the head prints at or the printer drops rows.
PACING = {"rfcomm": (1024, 0.02), "ble": (200, 0.08), "dryrun": (65536, 0.0)}

BLE_WRITE_CHARS = (
    "49535343-8841-43f4-a8d4-ecbe34729bb3",  # ISSC transparent UART (YMP-01)
    "0000ff02-0000-1000-8000-00805f9b34fb",
)
BLE_GENERIC_SERVICES = ("00001800", "00001801", "0000180a")


class PrinterError(Exception):
    pass


# ---------------------------------------------------------------- encoding

def to_rows(img: Image.Image, width: int, rotate180: bool = False, threshold: int = 128):
    """Scale an image to the head width and pack it 1 bit per dot (1 = black)."""
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
    gray = img.convert("L")
    if gray.width != width:
        height = max(1, round(gray.height * width / gray.width))
        gray = gray.resize((width, height), Image.LANCZOS)
    if rotate180:
        gray = gray.rotate(180)
    black = np.asarray(gray) < threshold
    return np.packbits(black, axis=1).tobytes(), gray.height


def encode_job(img: Image.Image, p: dict) -> bytes:
    """The full byte stream for one print: reset, density, raster, feed."""
    data, rows = to_rows(img, p["width"], p["rotate180"])
    if rows > 0xFFFF:
        raise PrinterError(f"image is {rows} rows tall; the printer takes at most 65535")
    density = bytes([0x1D, 0x49, 0xF0, max(5, min(30, int(p["density"])))])
    header = RASTER + struct.pack("<HH", (p["width"] + 7) // 8, rows)
    return INIT + density + header + data + b"\n" * p["feed_lines"]


def decode_job(job: bytes) -> Image.Image:
    """Turn a job's bytes back into the picture the printer would produce."""
    at = job.index(RASTER) + len(RASTER)
    row_bytes, rows = struct.unpack("<HH", job[at:at + 4])
    data = job[at + 4:at + 4 + row_bytes * rows]
    if len(data) != row_bytes * rows:
        raise PrinterError("job is shorter than its raster header says")
    bits = np.unpackbits(np.frombuffer(data, np.uint8).reshape(rows, row_bytes), axis=1)
    return Image.fromarray(((1 - bits) * 255).astype(np.uint8))


# -------------------------------------------------------------- transports

class RfcommTransport:
    """Classic Bluetooth serial port. Needs Linux (the Pi) and a paired printer."""
    max_chunk = 65536

    def __init__(self, address: str, channel: int = 0):
        self.address, self.channel, self.sock = address, channel, None

    def open(self):
        if not hasattr(socket, "AF_BLUETOOTH"):
            raise PrinterError("Classic Bluetooth sockets are not available on this OS; "
                               "run on the Pi, or use transport = \"ble\" or \"dryrun\"")
        last = None
        for channel in ([self.channel] if self.channel else range(1, 7)):
            for _attempt in range(6):
                sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
                sock.settimeout(10)
                try:
                    sock.connect((self.address, channel))
                except OSError as e:
                    sock.close()
                    last = e
                    if e.errno == errno.EHOSTDOWN:
                        continue  # the printer often misses the first few connection attempts
                    break         # refused: wrong channel, try the next one
                sock.settimeout(60)  # the printer stalls writes while its buffer is full
                self.sock, self.channel = sock, channel
                return
        raise PrinterError(f"could not connect to {self.address} over RFCOMM ({last}); "
                           "is the printer on, in range, and paired?")

    def write(self, data: bytes):
        self.sock.sendall(data)

    def read(self, timeout: float) -> bytes:
        self.sock.settimeout(timeout)
        try:
            return self.sock.recv(256)
        except TimeoutError:
            return b""
        finally:
            self.sock.settimeout(60)

    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None


class BleTransport:
    """BLE serial-style characteristic, via bleak (works on the Pi and on macOS)."""

    def __init__(self, address: str, char_uuid: str = ""):
        self.address, self.char_uuid = address, char_uuid.lower()
        self.client = self.char = None
        self.rx = bytearray()
        self.max_chunk = 20

    def _run(self, coro):
        return self.loop.run_until_complete(coro)

    def open(self):
        try:
            from bleak import BleakClient
        except ImportError:
            raise PrinterError("BLE needs the bleak package: sudo apt install python3-bleak") from None
        self.loop = asyncio.new_event_loop()
        self.client = BleakClient(self.address)
        try:
            self._run(self.client.connect())
        except Exception as e:
            raise PrinterError(f"could not connect to {self.address} over BLE ({e})") from e
        self.char = self._pick_write_char()
        self.no_response = "write-without-response" in self.char.properties
        self.max_chunk = getattr(self.char, "max_write_without_response_size", 20)
        for c in self.characteristics():
            if "notify" in c.properties and c.service_uuid == self.char.service_uuid:
                self._run(self.client.start_notify(c, lambda _c, data: self.rx.extend(data)))

    def characteristics(self):
        return [c for s in self.client.services for c in s.characteristics]

    def _pick_write_char(self):
        writable = [c for c in self.characteristics()
                    if {"write", "write-without-response"} & set(c.properties)
                    and not c.service_uuid.startswith(BLE_GENERIC_SERVICES)]
        wanted = [self.char_uuid] if self.char_uuid else BLE_WRITE_CHARS
        for uuid in wanted:
            for c in writable:
                if c.uuid.lower() == uuid:
                    return c
        if self.char_uuid or not writable:
            raise PrinterError("no usable write characteristic; run `probe` to list them")
        return sorted(writable, key=lambda c: "write-without-response" not in c.properties)[0]

    def write(self, data: bytes):
        self._run(self.client.write_gatt_char(self.char, data, response=not self.no_response))

    def read(self, timeout: float) -> bytes:
        self._run(asyncio.sleep(timeout))
        out = bytes(self.rx)
        self.rx.clear()
        return out

    def close(self):
        if self.client:
            self._run(self.client.disconnect())
            self.loop.close()
            self.client = None


class DryRunTransport:
    """No printer: saves the bytes that would be sent, and a preview of the print."""
    max_chunk = 65536

    def __init__(self, out_dir: str):
        self.out_dir, self.buf = Path(out_dir), bytearray()

    def open(self):
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def write(self, data: bytes):
        self.buf.extend(data)

    def read(self, timeout: float) -> bytes:
        return b""

    def close(self):
        if RASTER not in self.buf:
            return
        stem = self.out_dir / time.strftime("%Y%m%d-%H%M%S")
        stem.with_suffix(".bin").write_bytes(self.buf)
        decode_job(bytes(self.buf)).save(stem.with_suffix(".png"))
        print(f"dry run: wrote {stem}.bin and {stem}.png")
        self.buf.clear()


# ----------------------------------------------------------------- printer

class Printer:
    def __init__(self, p: dict):
        self.p = p
        kind = p["transport"]
        if kind == "dryrun":
            self.t = DryRunTransport(p["dryrun_dir"])
        elif not p["address"]:
            raise PrinterError("printer.address is not set; run `python -m mailbox.printer scan`")
        elif kind == "rfcomm":
            self.t = RfcommTransport(p["address"], p["channel"])
        elif kind == "ble":
            self.t = BleTransport(p["address"], p["ble_char"])
        else:
            raise PrinterError(f"unknown printer.transport {kind!r}")
        size, delay = PACING[kind]
        self.chunk_size = p.get("chunk_size") or size
        self.chunk_delay = p["chunk_delay"] if p.get("chunk_delay") is not None else delay

    def __enter__(self):
        self.t.open()
        return self

    def __exit__(self, *exc):
        self.t.close()

    def _send(self, data: bytes):
        size = min(self.chunk_size, self.t.max_chunk)
        for i in range(0, len(data), size):
            self.t.write(data[i:i + size])
            if self.chunk_delay:
                time.sleep(self.chunk_delay)

    def query(self, name: str, timeout: float = 2.0) -> bytes:
        self.t.write(QUERIES[name])
        return self.t.read(timeout)

    def print_image(self, img: Image.Image):
        job = encode_job(img, self.p)
        settle = 0 if self.p["transport"] == "dryrun" else 0.5
        start = job.index(RASTER)
        self._send(job[:start])       # reset + density
        time.sleep(settle)
        self._send(job[start:])       # raster + feed
        time.sleep(settle * 6)        # let the printer drain before disconnecting


# --------------------------------------------------------------------- CLI

def test_page(width: int) -> Image.Image:
    img = Image.new("L", (width, 300), 255)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width - 1, 299], outline=0, width=3)
    d.text((16, 14), "MAILBOX PRINTER TEST", fill=0)
    d.text((16, 34), f"{width} dots wide - this text should read left to right", fill=0)
    for i in range(8):  # stripes of 1..8 px lines: shows sharpness and density
        x0 = 16 + i * (width - 32) // 8
        for y in range(70, 170, 2 * (i + 1)):
            d.rectangle([x0, y, x0 + (width - 32) // 8 - 6, y + i], fill=0)
    d.polygon([(16, 280), (16, 190), (width - 16, 280)], fill=0)
    d.text((width - 150, 200), "TOP of page is above", fill=0)
    return img


def scan():
    """List nearby Bluetooth devices, likely printers first."""
    found = {}
    if shutil.which("bluetoothctl"):
        print("scanning for 12 s (Classic + BLE)...")
        subprocess.run(["bluetoothctl", "--timeout", "12", "scan", "on"],
                       capture_output=True, timeout=30)
        out = subprocess.run(["bluetoothctl", "devices"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            parts = line.split(" ", 2)
            if len(parts) == 3 and parts[0] == "Device":
                found[parts[1]] = parts[2]
    else:
        try:
            from bleak import BleakScanner
        except ImportError:
            sys.exit("no bluetoothctl and no bleak here; run this on the Pi")
        print("scanning for 8 s (BLE only)...")
        for dev in asyncio.run(BleakScanner.discover(timeout=8)):
            found[dev.address] = dev.name or "?"
    # devices that broadcast no name are listed by bluetoothctl under their address
    named = {a: n for a, n in found.items() if n not in ("?", a.replace(":", "-"))}
    likely = lambda name: name.upper().startswith(KNOWN_NAMES)
    for address, name in sorted(named.items(), key=lambda kv: (not likely(kv[1]), kv[1])):
        print(f"  {address}  {name}{'   <-- looks like a printer' if likely(name) else ''}")
    print(f"  ({len(found) - len(named)} unnamed devices hidden)")
    if not any(likely(n) for n in named.values()):
        print("  no printer-like name; is the printer on and not connected to a phone?")


def probe(p: dict):
    with Printer(p) as printer:
        t = printer.t
        if isinstance(t, RfcommTransport):
            print(f"connected over RFCOMM channel {t.channel}")
        elif isinstance(t, BleTransport):
            print("connected over BLE; characteristics:")
            for c in t.characteristics():
                mark = "   <-- writing here" if c is t.char else ""
                print(f"  {c.uuid}  {','.join(c.properties)}{mark}")
        for name in QUERIES:
            reply = printer.query(name)
            text = "".join(chr(b) if 32 <= b < 127 else "." for b in reply)
            print(f"{name:7} -> {reply.hex(' ') or '(no reply)'}   {text}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", help="path to mailbox.toml")
    ap.add_argument("--transport", choices=["rfcomm", "ble", "dryrun"])
    ap.add_argument("--address")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    sub.add_parser("probe")
    sub.add_parser("test")
    sub.add_parser("print").add_argument("image")
    args = ap.parse_args()

    p = config.load(args.config)["printer"]
    if args.transport:
        p["transport"] = args.transport
    if args.address:
        p["address"] = args.address
    try:
        if args.cmd == "scan":
            scan()
        elif args.cmd == "probe":
            probe(p)
        else:
            img = test_page(p["width"]) if args.cmd == "test" else Image.open(args.image)
            with Printer(p) as printer:
                printer.print_image(img)
            print("sent to printer")
    except PrinterError as e:
        sys.exit(f"printer error: {e}")


if __name__ == "__main__":
    main()
