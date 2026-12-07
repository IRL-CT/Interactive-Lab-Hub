
import time
import math
import board
import busio
from adafruit_apds9960.apds9960 import APDS9960

# Initialize sensor
i2c = busio.I2C(board.SCL, board.SDA)
sensor = APDS9960(i2c)

sensor.enable_color = True
sensor.enable_proximity = True

# Calibrated RGB ratios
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

# Initial detection settings
DETECT_THRESHOLD = 80
RELEASE_THRESHOLD = 20
MAX_DISTANCE = 0.08
MIN_MARGIN = 0.03
SAMPLE_COUNT = 3

samples = []
token_detected = False
release_count = 0


def classify_color(rgb):
    distances = {}

    for color, reference in COLORS.items():
        distance = math.sqrt(
            sum((a - b) ** 2 for a, b in zip(rgb, reference))
        )
        distances[color] = distance

    ranked = sorted(distances, key=distances.get)
    best = ranked[0]
    second = ranked[1]

    if distances[best] > MAX_DISTANCE:
        return "UNKNOWN"

    if distances[second] - distances[best] < MIN_MARGIN:
        return "UNKNOWN"

    return best


print("================================")
print("MANIFEST - Token Recognition")
print("Waiting for a token...")
print("================================")

try:
    while True:
        proximity = sensor.proximity

        if token_detected:
            if proximity < RELEASE_THRESHOLD:
                release_count += 1
            else:
                release_count = 0

            if release_count >= 3:
                token_detected = False
                release_count = 0
                samples.clear()
                print("\nWaiting for a new token...")

        elif proximity >= DETECT_THRESHOLD:
            if not samples:
                time.sleep(0.8)

            if sensor.color_data_ready:
                r, g, b, c = sensor.color_data
                total = r + g + b

                if total > 0:
                    samples.append(
                        (r / total, g / total, b / total)
                    )

                if len(samples) >= SAMPLE_COUNT:
                    average = tuple(
                        sum(s[i] for s in samples) / len(samples)
                        for i in range(3)
                    )

                    color = classify_color(average)

                    print("\n------------------------")
                    print("Token detected!")
                    print(f"RGB ratios: {average}")
                    print(f"Color: {color}")

                    if color != "UNKNOWN":
                        print(f"Category: {CATEGORIES[color]}")
                    else:
                        print("Unable to identify token.")

                    print("------------------------")

                    token_detected = True
                    samples.clear()

        else:
            samples.clear()

        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nMANIFEST stopped.")
