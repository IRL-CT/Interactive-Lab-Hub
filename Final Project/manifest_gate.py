import time
from adafruit_servokit import ServoKit

kit = ServoKit(channels=16)
servo = kit.servo[2]

CLOSED_ANGLE = 60
OPEN_ANGLE = 90
MANIFEST_TIME = 10
DROP_TIME = 2

try:
    servo.angle = CLOSED_ANGLE
    time.sleep(1)

    input("Press Enter to begin manifestation...")

    print("Manifestation started!")

    for remaining in range(MANIFEST_TIME, 0, -1):
        print(f"Manifesting... {remaining}s")
        time.sleep(1)

    print("Releasing token...")
    servo.angle = OPEN_ANGLE
    time.sleep(DROP_TIME)

    servo.angle = CLOSED_ANGLE
    time.sleep(1)

    print("Manifestation complete!")

except KeyboardInterrupt:
    print("\nTest stopped.")

finally:
    servo.angle = CLOSED_ANGLE
