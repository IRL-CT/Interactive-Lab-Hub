"""Sweep the arcade servo and count balls passing the hoop sensor."""

import time

import board
import pi_servo_hat
from adafruit_apds9960.apds9960 import APDS9960

# APDS9960 proximity ranges from 0 (far) to 255 (near).
# Adjust these values for your mounting position and ball if needed.
DETECT_THRESHOLD = 80
CLEAR_THRESHOLD = 50
POLL_INTERVAL = 0.02

SERVO_MIN = 0
SERVO_MAX = 90
SERVO_CH = 0
SERVO_STEP_INTERVAL = 0.01


def main():
    sensor = APDS9960(board.I2C())
    sensor.enable_proximity = True
    servo = pi_servo_hat.PiServoHat()
    servo.restart()
    score = 0

    # If a ball is already in front of the sensor at startup, wait for it
    # to move away rather than counting it as a new pass.
    ready = sensor.proximity <= CLEAR_THRESHOLD
    angle = SERVO_MIN
    direction = 1
    next_poll = time.monotonic()

    try:
        while True:
            servo.move_servo_position(SERVO_CH, angle)
            if (angle == SERVO_MAX and direction > 0) or (
                angle == SERVO_MIN and direction < 0
            ):
                direction = -direction
            angle += direction

            if time.monotonic() >= next_poll:
                proximity = sensor.proximity
                if ready and proximity >= DETECT_THRESHOLD:
                    score += 1
                    print("Ball through hoop!", "Score: ", score, flush=True)
                    ready = False
                elif not ready and proximity <= CLEAR_THRESHOLD:
                    ready = True
                next_poll = time.monotonic() + POLL_INTERVAL
            time.sleep(SERVO_STEP_INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        servo.move_servo_position(SERVO_CH, 60)


if __name__ == "__main__":
    main()
