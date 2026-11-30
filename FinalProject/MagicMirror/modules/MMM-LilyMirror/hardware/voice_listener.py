#!/usr/bin/env python3
"""Offline voice for MMM-LilyMirror: transcribes what you say to the mirror.

Same pipeline as Lab 3's listen.py: Silero VAD (sherpa-onnx) finds where each
utterance starts and stops, then faster-whisper (tiny.en) transcribes just that
speech. Runs in the Lab 3 venv, which already has these packages:

    "/home/pi/Interactive-Lab-Hub/Lab 3/.venv/bin/python" voice_listener.py --debug

JSON lines over stdin/stdout with node_helper.js:
    <- {"cmd":"listen","on":true}          (the sketch wants speech; false = idle)
    -> {"type":"transcript","text":"I am loved"}
    -> {"type":"status","message":"..."}

The p5 sketch decides whether a transcript matches the current affirmation.
"""

import argparse
import json
import sys
import threading
import time
from pathlib import Path

SAMPLE_RATE = 16000
HERE = Path(__file__).resolve().parent

state = {"listen": False}
lock = threading.Lock()
out_lock = threading.Lock()


def emit(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def status(msg):
    emit({"type": "status", "message": f"voice: {msg}"})


def read_commands():
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if msg.get("cmd") == "listen":
            with lock:
                state["listen"] = bool(msg.get("on"))
    # mirror closed our stdin -> exit
    sys.exit(0)


def find_mic(name):
    import sounddevice as sd
    if name.isdigit():
        return int(name)
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and name.lower() in d["name"].lower():
            return i
    return None  # system default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="tiny.en")
    ap.add_argument("--vad-model", default=str(HERE / "models" / "silero_vad.onnx"))
    ap.add_argument("--mic", default="USB", help="part of the input device name, or its index")
    ap.add_argument("--min-silence", type=float, default=0.35)
    ap.add_argument("--prompt", default="I am loved. I am successful. I am intelligent. I am capable. I am strong.",
                    help="biases whisper toward the affirmation words")
    ap.add_argument("--debug", action="store_true", help="print every transcript, and listen even when the mirror isn't asking")
    args = ap.parse_args()

    try:
        import numpy as np
        import sherpa_onnx
        import sounddevice as sd
        from faster_whisper import WhisperModel
    except Exception as e:  # noqa: BLE001
        status(f"disabled – missing package ({e}); use the Lab 3 venv python")
        return

    threading.Thread(target=read_commands, daemon=True).start()

    status(f"loading whisper {args.model} …")
    recognizer = WhisperModel(args.model, device="cpu", compute_type="int8")

    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = args.vad_model
    cfg.silero_vad.min_silence_duration = args.min_silence
    cfg.silero_vad.min_speech_duration = 0.2
    cfg.sample_rate = SAMPLE_RATE
    vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=30)
    window = cfg.silero_vad.window_size

    device = find_mic(args.mic)
    dev_name = sd.query_devices(device if device is not None else sd.default.device[0])["name"]
    status(f"listening on {dev_name}")

    # USB mics often can't record at 16 kHz directly: use the mic's own rate and resample
    try:
        sd.check_input_settings(device=device, channels=1, dtype="float32", samplerate=SAMPLE_RATE)
        rate = SAMPLE_RATE
    except Exception:  # noqa: BLE001
        rate = int(sd.query_devices(device if device is not None else sd.default.device[0])["default_samplerate"])
    status(f"mic rate {rate} Hz")

    def to_16k(x):
        if rate == SAMPLE_RATE:
            return x
        n = int(len(x) * SAMPLE_RATE / rate)
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)

    buffer = np.empty(0, dtype=np.float32)
    with sd.InputStream(device=device, channels=1, dtype="float32", samplerate=rate) as stream:
        while True:
            chunk, _ = stream.read(int(0.1 * rate))
            chunk = to_16k(chunk.reshape(-1))
            with lock:
                listening = state["listen"]
            if not listening and not args.debug:
                vad.reset()  # nothing to listen for – don't spend CPU on transcription
                buffer = np.empty(0, dtype=np.float32)
                continue

            buffer = np.concatenate([buffer, chunk.reshape(-1)])
            while len(buffer) > window:
                vad.accept_waveform(buffer[:window])
                buffer = buffer[window:]

            while not vad.empty():
                utterance = np.array(vad.front.samples, dtype=np.float32)
                vad.pop()
                t0 = time.perf_counter()
                segments, _ = recognizer.transcribe(
                    utterance, beam_size=1, language="en", initial_prompt=args.prompt,
                    condition_on_previous_text=False)
                text = " ".join(s.text.strip() for s in segments)
                if args.debug:
                    print(f"[{time.perf_counter() - t0:.2f}s] heard: {text!r}", file=sys.stderr, flush=True)
                with lock:
                    listening = state["listen"]
                if text and listening:
                    emit({"type": "transcript", "text": text})


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
