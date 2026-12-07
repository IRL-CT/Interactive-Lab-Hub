import subprocess
import tempfile
from pathlib import Path

PIPER = "/home/pi/Interactive-Lab-Hub/Lab 3/.venv/bin/piper"

MODEL = "/home/pi/Interactive-Lab-Hub/Lab 3/voices/en_US-ryan-medium.onnx"

AUDIO_DEVICE = "plughw:CARD=UACDemoV10,DEV=0"

LENGTH_SCALE = 1.05
SENTENCE_SILENCE = 1.0
PITCH = -300


def speak(text):
    with tempfile.TemporaryDirectory() as folder:
        raw = str(Path(folder) / "raw.wav")
        final = str(Path(folder) / "final.wav")

        subprocess.run(
            [
                PIPER,
                "--model", MODEL,
                "--length_scale", str(LENGTH_SCALE),
                "--sentence_silence", str(SENTENCE_SILENCE),
                "--output_file", raw
            ],
            input=text,
            text=True,
            check=True
        )

        subprocess.run(
            ["sox", raw, final, "pitch", str(PITCH)],
            check=True
        )

        subprocess.run(
            ["aplay", "-D", AUDIO_DEVICE, final],
            check=True
        )


if __name__ == "__main__":
    speak(
        "Take a deep breath. "
        "Close your eyes. "
        "Focus on your intention."
    )
