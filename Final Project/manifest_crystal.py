import time
import random
import subprocess
from pathlib import Path
import board
import busio
import qwiic_proximity

from concurrent.futures import ThreadPoolExecutor
from adafruit_apds9960.apds9960 import APDS9960
from manifest_oled import ManifestOLED
from manifest_voice import speak
from manifest_ai import generate_manifestation


# =====================================
# HARDWARE CONFIGURATION
# =====================================

SERVO_ENABLED = False
SERVO_CHANNEL = 2

CLOSED_ANGLE = 130
OPEN_ANGLE = 180
DROP_TIME = 2

TOKEN_DETECT_THRESHOLD = 20
TOKEN_RELEASE_THRESHOLD = 17

DOCK_THRESHOLD = 70
LIFT_THRESHOLD = 30
STABLE_TIME = 0.5

MAX_DISTANCE = 0.08
MIN_MARGIN = 0.03
SAMPLE_COUNT = 5


# =====================================
# TOKEN CONFIGURATION
# =====================================

CATEGORIES = {
    "PINK": "Love & Connection",
    "YELLOW": "Career & Success",
    "BLUE": "Peace & Happiness",
    "GREEN": "Growth & Confidence"
}

FALLBACK = {
    "PINK": [
        "May you find a love that feels like home, where you can be fully yourself.",
        "May you be surrounded by people who see your heart and cherish your presence.",
        "May you experience the quiet beauty of being understood without having to explain yourself.",
        "May you find warmth in unexpected connections and comfort in the relationships you treasure.",
        "May you feel worthy of a love that is gentle, honest, and freely given."
    ],
    "YELLOW": [
        "May you discover opportunities that bring you closer to the life you truly want.",
        "May you find purpose in your work and courage in the pursuit of your dreams.",
        "May you recognize the possibilities hidden within each new beginning and every unexpected turn.",
        "May your efforts become something meaningful that fills you with a quiet sense of pride.",
        "May you find a path where your ambitions and your happiness can grow together."
    ],
    "BLUE": [
        "May you find peace in small moments and joy in the life you already have.",
        "May you discover a quiet place within yourself where the worries of the world grow softer.",
        "May you find comfort in ordinary moments and beauty in the things you often overlook.",
        "May you feel the gentle freedom of letting go of what no longer serves you.",
        "May you experience days filled with unhurried moments, peaceful thoughts, and unexpected little joys."
    ],
    "GREEN": [
        "May you embrace who you are today while making room for everything you are becoming.",
        "May you trust yourself a little more with every step into the unknown.",
        "May you find strength in your imperfections and beauty in the process of becoming.",
        "May you discover the courage to grow beyond the limits you once believed were yours.",
        "May you recognize how far you have come and feel hopeful about who you are becoming."
    ]
}


def get_fallback(color):
    return {
        "affirmation": random.choice(FALLBACK[color]),
        "action": ""
    }



# =====================================
# VOICE GUIDANCE
# =====================================

PICKUP_MESSAGE = (
    "Your intention has been received. "
    "Pick up the crystal and hold it in your hands."
)

MANIFEST_MESSAGE = (
    "Close your eyes. Breathe deeply. "
    "Focus on your intention. "
    "Return the crystal when you are ready."
)

RELEASE_MESSAGE = (
    "Your intention has been released into the universe."
)


# =====================================
# HARDWARE INITIALIZATION
# =====================================

i2c = busio.I2C(board.SCL, board.SDA)

token_sensor = APDS9960(i2c)
token_sensor.enable_color = False
token_sensor.enable_proximity = True

dock_sensor = qwiic_proximity.QwiicProximity()

if not dock_sensor.connected:
    raise RuntimeError("Dock sensor not connected")

dock_sensor.begin()

oled = ManifestOLED(i2c)

servo = None

if SERVO_ENABLED:
    from adafruit_servokit import ServoKit
    kit = ServoKit(channels=16)
    servo = kit.servo[SERVO_CHANNEL]
    servo.angle = CLOSED_ANGLE

voice_executor = ThreadPoolExecutor(max_workers=1)
ai_executor = ThreadPoolExecutor(max_workers=1)


# =====================================
# COLOR RECOGNITION
# =====================================

class DockTracker:

    def __init__(self):
        self.state = None
        self.candidate = None
        self.since = time.monotonic()

    def update(self):
        value = dock_sensor.get_proximity()
        now = time.monotonic()

        if value >= DOCK_THRESHOLD:
            candidate = "DOCKED"

        elif value <= LIFT_THRESHOLD:
            candidate = "LIFTED"

        else:
            candidate = None

        if candidate != self.candidate:
            self.candidate = candidate
            self.since = now

        if (
            candidate is not None
            and candidate != self.state
            and now - self.since >= STABLE_TIME
        ):
            self.state = candidate
            print("Crystal:", self.state, value)

        return self.state


dock = DockTracker()


# =====================================
# ANIMATION AND BACKGROUND TASKS
# =====================================

def animate(color=None, phase="idle"):
    oled.render(color, time.monotonic(), phase)


def animate_for(seconds, color=None, phase="idle"):
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        dock.update()
        animate(color, phase)
        time.sleep(0.05)


def wait_for_voice(future, color=None, phase="active"):
    while not future.done():
        dock.update()
        animate(color, phase)
        time.sleep(0.05)

    try:
        future.result()
    except Exception as error:
        print("Voice error:", error)


def say(message, color=None, phase="active"):
    print("VOICE:", message)

    future = voice_executor.submit(speak, message)

    wait_for_voice(future, color, phase)



# =====================================
# AUDIO SOUNDSCAPE
# =====================================

SOUND_DIR = Path(__file__).resolve().parent / "sounds"

TOKEN_SOUND = SOUND_DIR / "token_loud.wav"
MEDITATION_SOUND = SOUND_DIR / "meditation_v2.wav"
RETURN_SOUND = SOUND_DIR / "return_v5.wav"

ambient_process = None


def play_sound(path, color=None, phase="active"):
    if not path.exists():
        print("Sound missing:", path)
        return

    process = None
    try:
        process = subprocess.Popen(
            ["aplay", "-q", "-D", "plughw:CARD=UACDemoV10,DEV=0", str(path)]
        )
        while process.poll() is None:
            dock.update()
            animate(color, phase)
            time.sleep(0.05)
        if process.returncode != 0:
            print("Audio playback failed:", path)
    except OSError as error:
        print("Audio error:", error)
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait()
        time.sleep(0.5)


def start_ambient():
    global ambient_process

    if ambient_process is not None:
        return

    if not MEDITATION_SOUND.exists():
        print("Meditation sound missing")
        return

    try:
        ambient_process = subprocess.Popen(
            ["sox", "-q", str(MEDITATION_SOUND), "-t", "alsa", "plughw:CARD=UACDemoV10,DEV=0",
             "repeat", "100"]
        )
        print("AUDIO: Meditation started")
    except OSError as error:
        print("Ambient audio error:", error)


def stop_ambient():
    global ambient_process

    if ambient_process is not None:
        if ambient_process.poll() is None:
            ambient_process.terminate()
            ambient_process.wait()
        ambient_process = None
        time.sleep(0.5)
        print("AUDIO: Meditation stopped")


def generate_message(color):
    try:
        result = generate_manifestation(CATEGORIES[color])

        blessing = result.get("affirmation", "")
        if not isinstance(blessing, str) or not blessing.strip():
            raise ValueError("Invalid blessing")
        if not blessing.strip().lower().startswith("may you"):
            raise ValueError("Unexpected blessing format")
        print("AI generation successful")
        return result

    except Exception as error:
        print("AI error:", error)
        print("Using fallback message")
        return get_fallback(color)


# =====================================
# TOKEN RELEASE
# =====================================

def manifest(color):

    print("\n================================")
    print("Category:", CATEGORIES[color])
    print("================================")

    # Ensure the crystal is docked before starting
    if dock.update() != "DOCKED":
        print("STATE: WAITING_FOR_DOCK")
        say(
            "Please return the crystal to its resting place.",
            color
        )

        while dock.update() != "DOCKED":
            animate(color, "active")
            time.sleep(0.05)

    # 1. Invite the user to lift the crystal

    print("STATE: WAITING_FOR_PICKUP")

    say(PICKUP_MESSAGE, color)

    while dock.update() != "LIFTED":
        animate(color, "active")
        time.sleep(0.05)

    # 2. Crystal lifted: begin AI generation

    print("STATE: MANIFESTING")

    ai_future = ai_executor.submit(
        generate_message, color
    )

    say(MANIFEST_MESSAGE, color)

    # 3. Meditation soundscape
    try:
        if dock.update() != "DOCKED":
            start_ambient()

        while dock.update() != "DOCKED":
            animate(color, "active")
            time.sleep(0.05)
    finally:
        stop_ambient()

    # 4. Crystal returned

    print("STATE: CRYSTAL_RETURNED")



    play_sound(RETURN_SOUND, color, "complete")
    say(RELEASE_MESSAGE, phase="idle")

    # 5. Wait for AI result

    print("STATE: ORACLE_MESSAGE")

    deadline = time.monotonic() + 20

    while (
        not ai_future.done()
        and time.monotonic() < deadline
    ):
        animate(None, "idle")
        time.sleep(0.05)

    if ai_future.done():
        result = ai_future.result()
    else:
        ai_future.cancel()
        result = get_fallback(color)

    blessing = result["affirmation"].strip()
    print("Blessing:", blessing)
    animate_for(1.5, phase="idle")
    say(blessing, phase="idle")
    print("STATE: COMPLETE")


# =====================================
# MAIN LOOP
# =====================================

def wait_for_token_clear():
    clear_since = None

    while True:
        value = token_sensor.proximity

        if value < TOKEN_RELEASE_THRESHOLD:
            if clear_since is None:
                clear_since = time.monotonic()

            if time.monotonic() - clear_since >= 0.3:
                return
        else:
            clear_since = None

        dock.update()
        time.sleep(0.01)


def main():
    print("MANIFEST - THE ORACLE CRYSTAL")
    print("Mode: Lift-to-Wake Oracle")

    while True:

        # Wait until crystal is docked
        while dock.update() != "DOCKED":
            animate()
            time.sleep(0.05)

        # Standby: wait for a new crystal lift
        print("STATE: STANDBY")
        print("Lift the crystal to begin.")

        while dock.update() != "LIFTED":
            animate()
            time.sleep(0.05)

        print("STATE: WAKE_UP")

        say(
            "Welcome to Manifest. Return the crystal to begin.",
            phase="idle"
        )

        # Wait for the crystal to be returned
        print("STATE: WAITING_FOR_START")

        while dock.update() != "DOCKED":
            animate()
            time.sleep(0.05)

        # Make sure the token path is clear
        wait_for_token_clear()

        # Randomly select an intention
        color = random.choice(list(CATEGORIES))

        print("STATE: TOKEN_SELECTED")
        print("Selected token:", color)
        print("Category:", CATEGORIES[color])

        animate(color, "select")

        message = (
            "The oracle has chosen "
            + CATEGORIES[color]
            + ". Find the "
            + color.lower()
            + " token and drop it into the crystal."
        )

        future = voice_executor.submit(speak, message)

        print("STATE: WAITING_FOR_TOKEN")

        # Fast polling to catch a falling token
        while True:
            value = token_sensor.proximity

            if value >= TOKEN_DETECT_THRESHOLD:
                print("Token detected:", value)
                break

            time.sleep(0.005)

        wait_for_voice(future, color, "select")

        # Begin manifestation ritual
        print("AUDIO: Token chime")
        play_sound(TOKEN_SOUND, color, "active")
        manifest(color)

        print("STATE: RESET")
        animate_for(3)

if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nMANIFEST stopped.")

    finally:
        stop_ambient()
        if servo is not None:
            servo.angle = CLOSED_ANGLE

        oled.clear()

        voice_executor.shutdown(
            wait=False, cancel_futures=True
        )

        ai_executor.shutdown(
            wait=False, cancel_futures=True
        )
