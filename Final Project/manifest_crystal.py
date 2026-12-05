import time
import math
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

CLOSED_ANGLE = 0
OPEN_ANGLE = 80
DROP_TIME = 2

TOKEN_DETECT_THRESHOLD = 80
TOKEN_RELEASE_THRESHOLD = 20

DOCK_THRESHOLD = 500
LIFT_THRESHOLD = 100
STABLE_TIME = 0.5

MAX_DISTANCE = 0.08
MIN_MARGIN = 0.03
SAMPLE_COUNT = 5


# =====================================
# TOKEN CONFIGURATION
# =====================================

COLORS = {
    "RED":    (0.604, 0.167, 0.229),
    "YELLOW": (0.524, 0.281, 0.196),
    "BLUE":   (0.364, 0.294, 0.343),
    "PURPLE": (0.510, 0.194, 0.296),
}

CATEGORIES = {
    "RED": "Love & Connection",
    "YELLOW": "Career & Success",
    "BLUE": "Peace & Happiness",
    "PURPLE": "Growth & Confidence"
}

FALLBACK = {
    "RED": {
        "affirmation": "May you find warmth in meaningful connections and feel loved for who you truly are.",
        "action": ""
    },
    "YELLOW": {
        "affirmation": "May you discover meaningful opportunities and find the courage to pursue your dreams.",
        "action": ""
    },
    "BLUE": {
        "affirmation": "May you find peace in quiet moments and joy in the little things around you.",
        "action": ""
    },
    "PURPLE": {
        "affirmation": "May you embrace your imperfections and discover the strength that has always been within you.",
        "action": ""
    },
}


# =====================================
# VOICE GUIDANCE
# =====================================

PICKUP_MESSAGE = (
    "Your intention has been received. "
    "Pick up the crystal and hold it in your hands."
)

MANIFEST_MESSAGE = (
    "Close your eyes. "
    "Take a deep breath. "
    "Focus on what you wish to manifest. "
    "When you are ready, return the crystal "
    "to its resting place."
)

RELEASE_MESSAGE = (
    "Your intention has been released."
)


# =====================================
# HARDWARE INITIALIZATION
# =====================================

i2c = busio.I2C(board.SCL, board.SDA)

token_sensor = APDS9960(i2c)
token_sensor.enable_color = True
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

def classify_color(rgb):
    distances = {
        color: math.sqrt(
            sum((a-b)**2 for a, b in zip(rgb, ref))
        )
        for color, ref in COLORS.items()
    }

    ranked = sorted(distances, key=distances.get)
    best, second = ranked[:2]

    if distances[best] > MAX_DISTANCE:
        return "UNKNOWN"

    if distances[second] - distances[best] < MIN_MARGIN:
        return "UNKNOWN"

    return best


def recognize_token():
    time.sleep(2.0)

    samples = []
    deadline = time.monotonic() + 6

    while time.monotonic() < deadline:

        if token_sensor.proximity < TOKEN_RELEASE_THRESHOLD:
            return None

        if token_sensor.color_data_ready:
            r, g, b, c = token_sensor.color_data
            total = r + g + b

            if total > 0:
                samples.append(
                    (r/total, g/total, b/total)
                )

        if len(samples) >= SAMPLE_COUNT:
            average = tuple(
                sum(s[i] for s in samples) / len(samples)
                for i in range(3)
            )

            print("RGB ratios:", average)
            return classify_color(average)

        time.sleep(0.1)

    return "UNKNOWN"


# =====================================
# CRYSTAL DETECTION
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
        return FALLBACK[color]


# =====================================
# TOKEN RELEASE
# =====================================

def release_token():
    if SERVO_ENABLED:
        print("Opening servo gate")
        servo.angle = OPEN_ANGLE

    else:
        print("[SIMULATION] Servo gate opened")

    animate_for(DROP_TIME)

    if SERVO_ENABLED:
        servo.angle = CLOSED_ANGLE
        print("Servo gate closed")

    else:
        print("[SIMULATION] Servo gate closed")


# =====================================
# COMPLETE MANIFESTATION EXPERIENCE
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

    # 3. Wait for the user to return the crystal

    while dock.update() != "DOCKED":
        animate(color, "active")
        time.sleep(0.05)

    # 4. Crystal returned

    print("STATE: CRYSTAL_RETURNED")

    animate_for(0.8, color, "complete")

    release_token()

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
        result = FALLBACK[color]

    blessing = result["affirmation"].strip()
    print("Blessing:", blessing)
    animate_for(1.5, phase="idle")
    say(blessing, phase="idle")
    print("STATE: COMPLETE")


# =====================================
# MAIN LOOP
# =====================================

def wait_for_token_removal():
    print("Waiting for token removal...")

    count = 0

    while count < 3:

        if token_sensor.proximity < TOKEN_RELEASE_THRESHOLD:
            count += 1
        else:
            count = 0

        dock.update()
        animate()
        time.sleep(0.1)


def main():

    print("================================")
    print("MANIFEST - THE ORACLE CRYSTAL")
    print("Servo enabled:", SERVO_ENABLED)
    print("================================")

    wait_for_token_removal()

    while True:

        crystal_state = dock.update()

        animate()

        if (
            crystal_state == "DOCKED"
            and token_sensor.proximity >= TOKEN_DETECT_THRESHOLD
        ):

            color = recognize_token()

            if color == "UNKNOWN":
                print("Unknown token color")

                say(
                    "Please remove your token "
                    "and try again.",
                    phase="idle"
                )

                wait_for_token_removal()

            elif color is not None:
                manifest(color)

                if not SERVO_ENABLED:
                    print(
                        "TEST MODE: Remove the token manually."
                    )

                wait_for_token_removal()

                print("Ready for the next intention")

        time.sleep(0.05)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nMANIFEST stopped.")

    finally:
        if servo is not None:
            servo.angle = CLOSED_ANGLE

        oled.clear()

        voice_executor.shutdown(
            wait=False, cancel_futures=True
        )

        ai_executor.shutdown(
            wait=False, cancel_futures=True
        )
