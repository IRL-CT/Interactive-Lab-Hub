from adafruit_servokit import ServoKit

kit = ServoKit(channels=16)
servo = kit.servo[2]

while True:
    value = input("Enter angle (0-180), or q: ")
    if value == "q":
        break
    try:
        angle = float(value)
        if 0 <= angle <= 180:
            servo.angle = angle
            print("Servo angle:", angle)
    except ValueError:
        print("Invalid angle")
