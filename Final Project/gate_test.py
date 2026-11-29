import time
from adafruit_servokit import ServoKit

kit = ServoKit(channels=16)
servo = kit.servo[2]

try:
    print("Gate closed: 60 degrees")
    servo.angle = 60
    time.sleep(3)

    print("Gate open: 90 degrees")
    servo.angle = 90
    time.sleep(3)

    print("Gate closed: 60 degrees")
    servo.angle = 60
    time.sleep(1)

    print("Servo test complete!")

finally:
    servo.angle = None
