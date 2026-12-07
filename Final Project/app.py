import time
import math
import threading
from concurrent.futures import ThreadPoolExecutor

import board
import busio
from flask import Flask, jsonify, render_template
from adafruit_apds9960.apds9960 import APDS9960
from adafruit_servokit import ServoKit
from manifest_ai import generate_manifestation

app = Flask(__name__)

# Hardware
i2c = busio.I2C(board.SCL, board.SDA)
sensor = APDS9960(i2c)
sensor.enable_color = True
sensor.enable_proximity = True

kit = ServoKit(channels=16)
servo = kit.servo[2]

# Color calibration
COLORS = {
    "RED":    (0.634, 0.181, 0.185),
    "YELLOW": (0.471, 0.321, 0.208),
    "BLUE":   (0.324, 0.356, 0.320),
    "PURPLE": (0.439, 0.255, 0.306),
}

CATEGORIES = {
    "RED": "Love & Connection",
    "YELLOW": "Career & Success",
    "BLUE": "Peace & Happiness",
    "PURPLE": "Growth & Confidence"
}

DETECT_THRESHOLD = 160
RELEASE_THRESHOLD = 120
MAX_DISTANCE = 0.08
MIN_MARGIN = 0.03
SAMPLE_COUNT = 3

CLOSED_ANGLE = 80
OPEN_ANGLE = 0

MANIFEST_TIME = 10
DROP_TIME = 2
RESULT_TIME = 15

# Backup messages if AI fails
FALLBACK = {
    "RED": {
        "affirmation": "I welcome meaningful connections into my life.",
        "action": "Reach out to someone you care about today."
    },
    "YELLOW": {
        "affirmation": "I am capable of making meaningful progress.",
        "action": "Complete one small task toward your career goal."
    },
    "BLUE": {
        "affirmation": "I allow myself to experience peace and happiness.",
        "action": "Take five quiet minutes away from your phone."
    },
    "PURPLE": {
        "affirmation": "I trust my ability to learn and grow.",
        "action": "Write down one thing you are proud of."
    }
}

# Shared web state
lock = threading.Lock()
executor = ThreadPoolExecutor(max_workers=1)

state = {
    "phase": "idle",
    "color": "",
    "category": "",
    "remaining": 0,
    "affirmation": "",
    "action": "",
    "message": "",
    "source": ""
}


def update_state(**kwargs):
    with lock:
        state.update(kwargs)


def reset_state():
    update_state(
        phase="idle",
        color="",
        category="",
        remaining=0,
        affirmation="",
        action="",
        message="",
        source=""
    )


def classify_color(rgb):
    distances = {}

    for color, reference in COLORS.items():
        distances[color] = math.sqrt(
            sum((a-b)**2 for a, b in zip(rgb, reference))
        )

    ranked = sorted(distances, key=distances.get)
    best, second = ranked[:2]

    if distances[best] > MAX_DISTANCE:
        return "UNKNOWN"

    if distances[second] - distances[best] < MIN_MARGIN:
        return "UNKNOWN"

    return best


def recognize_token():
    samples = []
    time.sleep(0.8)
    deadline = time.monotonic() + 3

    while len(samples) < SAMPLE_COUNT:
        if sensor.proximity < DETECT_THRESHOLD:
            return None

        if time.monotonic() > deadline:
            return "UNKNOWN"

        if sensor.color_data_ready:
            r, g, b, c = sensor.color_data
            total = r + g + b

            if total > 0:
                samples.append(
                    (r/total, g/total, b/total)
                )

        time.sleep(0.1)

    average = tuple(
        sum(s[i] for s in samples) / len(samples)
        for i in range(3)
    )

    print("RGB ratios:", average)

    return classify_color(average)


def wait_for_release():
    count = 0

    while count < 3:
        if sensor.proximity < RELEASE_THRESHOLD:
            count += 1
        else:
            count = 0

        time.sleep(0.1)


def manifest(color):
    category = CATEGORIES[color]

    print("Token:", color, category)

    update_state(
        phase="manifesting",
        color=color,
        category=category,
        remaining=MANIFEST_TIME
    )

    # AI generation runs in parallel
    future = executor.submit(
        generate_manifestation, category
    )

    deadline = time.monotonic() + MANIFEST_TIME

    while time.monotonic() < deadline:
        remaining = math.ceil(
            deadline - time.monotonic()
        )

        update_state(remaining=max(0, remaining))
        time.sleep(0.1)

    # Release the physical token
    update_state(phase="releasing", remaining=0)

    servo.angle = OPEN_ANGLE
    time.sleep(DROP_TIME)
    servo.angle = CLOSED_ANGLE

    # Wait for AI if necessary
    if not future.done():
        update_state(phase="generating")

    try:
        result = future.result(timeout=20)

        affirmation = result["affirmation"]
        action = result["action"]

        if not isinstance(affirmation, str) or not affirmation.strip():
            raise ValueError("Invalid affirmation")

        if not isinstance(action, str) or not action.strip():
            raise ValueError("Invalid action")

        source = "ai"

    except Exception as e:
        print("AI error:", e)
        future.cancel()
        result = FALLBACK[color]
        source = "fallback"

    # Reveal result
    update_state(
        phase="result",
        affirmation=result["affirmation"],
        action=result["action"],
        source=source
    )

    print("Manifestation complete:", source)

    time.sleep(RESULT_TIME)

    update_state(phase="waiting_release")
    wait_for_release()
    reset_state()


def hardware_loop():
    servo.angle = CLOSED_ANGLE
    time.sleep(1)

    print("MANIFEST hardware ready.")

    while True:
        try:
            if sensor.proximity >= DETECT_THRESHOLD:
                color = recognize_token()

                if color is None:
                    continue

                if color == "UNKNOWN":
                    update_state(
                        phase="error",
                        message="Please remove and reinsert your token."
                    )

                    wait_for_release()
                    reset_state()

                else:
                    manifest(color)

            time.sleep(0.1)

        except Exception as e:
            print("Hardware error:", e)
            update_state(
                phase="error",
                message="Device error. Please restart."
            )
            try:
                servo.angle = CLOSED_ANGLE
            except Exception:
                pass
            return


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/state")
def get_state():
    with lock:
        return jsonify(dict(state))


if __name__ == "__main__":
    worker = threading.Thread(
        target=hardware_loop,
        daemon=True
    )

    worker.start()

    try:
        app.run(
            host="0.0.0.0",
            port=5000,
            debug=False,
            use_reloader=False
        )
    finally:
        servo.angle = CLOSED_ANGLE
