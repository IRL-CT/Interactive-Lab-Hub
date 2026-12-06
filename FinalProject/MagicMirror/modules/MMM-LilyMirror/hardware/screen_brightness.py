#!/usr/bin/env python3
"""Set the monitor's own brightness (and contrast) over HDMI using DDC/CI,
so the picture shows through the two-way mirror as strongly as possible.

No extra packages: talks to the monitor directly on the HDMI I2C bus
(the user needs to be in the i2c group, which pi is).

    python3 screen_brightness.py              # brightness 100 (max), find the monitor's bus
    python3 screen_brightness.py --get        # just print the current values
    python3 screen_brightness.py --brightness 80 --contrast 75
"""
import argparse
import fcntl
import glob
import os
import sys
import time

I2C_SLAVE = 0x0703
DDC_ADDR = 0x37   # DDC/CI
EDID_ADDR = 0x50  # monitor's EDID (used to find which bus has a monitor)
BRIGHTNESS, CONTRAST = 0x10, 0x12


def open_addr(bus, addr):
    fd = os.open(f"/dev/i2c-{bus}", os.O_RDWR)
    fcntl.ioctl(fd, I2C_SLAVE, addr)
    return fd


def monitor_name(bus):
    """The monitor's name from its EDID, or None if no monitor on this bus."""
    try:
        fd = open_addr(bus, EDID_ADDR)
        try:
            os.write(fd, bytes([0]))
            edid = os.read(fd, 128)
        finally:
            os.close(fd)
    except OSError:
        return None
    if edid[:8] != b"\x00\xff\xff\xff\xff\xff\xff\x00":
        return None
    for k in range(4):
        blk = edid[54 + 18 * k: 72 + 18 * k]
        if blk[:3] == b"\0\0\0" and blk[3] == 0xFC:
            return blk[5:].split(b"\n")[0].decode(errors="replace").strip()
    return "monitor"


def checksum(data, first=0x6E):
    c = first
    for b in data:
        c ^= b
    return c


def get_vcp(bus, code):
    """(current, max) of a monitor setting."""
    msg = [0x51, 0x82, 0x01, code]
    fd = open_addr(bus, DDC_ADDR)
    try:
        os.write(fd, bytes(msg + [checksum(msg)]))
        time.sleep(0.05)
        r = os.read(fd, 12)
    finally:
        os.close(fd)
    # r: 6E 88 02 result code type maxH maxL curH curL chk
    if len(r) < 11 or r[2] != 0x02 or r[3] != 0x00 or r[4] != code:
        raise OSError(f"unexpected reply {r.hex(' ')}")
    return (r[8] << 8) | r[9], (r[6] << 8) | r[7]


def set_vcp(bus, code, value):
    msg = [0x51, 0x84, 0x03, code, (value >> 8) & 0xFF, value & 0xFF]
    fd = open_addr(bus, DDC_ADDR)
    try:
        os.write(fd, bytes(msg + [checksum(msg)]))
    finally:
        os.close(fd)
    time.sleep(0.1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bus", type=int, help="I2C bus number (default: find the monitor)")
    ap.add_argument("--brightness", type=int, default=None, help="0-100, default = the monitor's max")
    ap.add_argument("--contrast", type=int, default=None, help="0-100, leave unset to keep it")
    ap.add_argument("--get", action="store_true", help="only print the current values")
    args = ap.parse_args()

    buses = [args.bus] if args.bus is not None else sorted(
        int(p.rsplit("-", 1)[1]) for p in glob.glob("/dev/i2c-*"))
    done = False
    for bus in buses:
        name = monitor_name(bus)
        if not name:
            continue
        try:
            cur, mx = get_vcp(bus, BRIGHTNESS)
            if args.get:
                c_cur, c_max = get_vcp(bus, CONTRAST)
                print(f"{name} (i2c-{bus}): brightness {cur}/{mx}, contrast {c_cur}/{c_max}")
            else:
                target = mx if args.brightness is None else max(0, min(mx, args.brightness))
                set_vcp(bus, BRIGHTNESS, target)
                if args.contrast is not None:
                    set_vcp(bus, CONTRAST, max(0, min(100, args.contrast)))
                now, _ = get_vcp(bus, BRIGHTNESS)
                print(f"{name} (i2c-{bus}): brightness {cur} -> {now} (max {mx})")
            done = True
        except OSError as e:
            print(f"{name} (i2c-{bus}): DDC/CI not answering ({e}) – turn on DDC/CI in the monitor's menu",
                  file=sys.stderr)
    if not done:
        print("no monitor answered", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
