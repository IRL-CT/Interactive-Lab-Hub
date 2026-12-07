import time
import math
import board
import busio
from adafruit_apds9960.apds9960 import APDS9960
from adafruit_servokit import ServoKit

# ==============================
# Hardware initialization
# ==============================

i2c = busio.I2C(board.SCL, board.SDA)

sensor = APDS9960(i2c)
sensor.enable_color = True
sensor.enable_proximity = True

kit = ServoKit(channels=16)
servo = kit.servo[2]

# ==============================
# Color calibration
# ==============================

COLORS = {
    "RED": (0.748, 0.093, 0.159),
    "YELLOW": (0.538, 0.273, 0.189),
    "BLUE": (0.310, 0.355, 0.335),
    "PURPLE": (0.466, 0.188, 0.346)
}

CATEGORIES = {
    "RED": "Love & Connection",
    "YELLOW": "Career & Success",
    "BLUE": "Peace & Happiness",
    "PURPLE": "Growth & Confidence"
}

# ==============================
# Prototype settings
# ==============================

DETECT_THRESHOLD = 160
RELEASE_THRESHOLD = 120

MAX_DISTANCE = 0.08
MIN_MARGIN = 0.03
SAMPLE_COUNT = 3

CLOSED_ANGLE = 60
OPEN_ANGLE = 90

MANIFEST_TIME = 10
DROP_TIME = 2

# ==============================
# Color classification
# ==============================

def classify_color(rgb):
    distances = {}

    for color, reference in COLORS.items():
        distances[color] = math.sqrt(
            sum((a - b) ** 2 for a, b in zip(rgb, reference))
        )

    ranked = sorted(distances, key=distances.get)

    best = ranked[0]
    second = ranked[1]

    if distances[best] > MAX_DISTANCE:
        return "UNKNOWN"

    if distances[second] - distances[best] < MIN_MARGIN:
        return "UNKNOWN"

    return best

# ==============================
# Token recognition
# ==============================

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
                    (r / total, g / total, b / total)
                )

        time.sleep(0.1)

    average = tuple(
        sum(s[i] for s in samples) / len(samples)
        for i in range(3)
    )

    print(f"RGB ratios: {average}")

    return classify_color(average)

# ==============================
# Manifestation experience
# ==============================

def manifest(color):

    category = CATEGORIES[color]

    print("\n------------------------")
    print("Token detected!")
    print(f"Color: {color}")
    print(f"Category: {category}")
    print("------------------------")

    print("\nTake a moment to focus on your intention.")

    for remaining in range(MANIFEST_TIME, 0, -1):
        print(f"Manifesting... {remaining}s")
        time.sleep(1)

    print("\nReleasing token...")

    servo.angle = OPEN_ANGLE
    time.sleep(DROP_TIME)

    servo.angle = CLOSED_ANGLE
    time.sleep(1)

    print("Manifestation complete!")

# ==============================
# Automatic reset
# ==============================

def wait_for_release():

    release_count = 0

    print("Waiting for token removal...")

    while release_count < 3:

        if sensor.proximity < RELEASE_THRESHOLD:
            release_count += 1
        else:
            release_count = 0

        time.sleep(0.1)

    print("\nWaiting for a new token...")

# ==============================
# Main interaction loop
# ==============================

try:

    servo.angle = CLOSED_ANGLE
    time.sleep(1)

    print("================================")
    print("MANIFEST")
    print("A Tangible Manifestation Experience")
    print("================================")
    print("Waiting for a token...")

    while True:

        if sensor.proximity >= DETECT_THRESHOLD:

            color = recognize_token()

            if color is None:
                time.sleep(0.1)
                continue

            if color == "UNKNOWN":
                print("Unable to identify token.")
                print("Please remove the token and try again.")
            else:
                manifest(color)

            wait_for_release()

        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nMANIFEST stopped.")

finally:
    servo.angle = CLOSED_ANGLE
