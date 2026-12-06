"""Move the hoop across its existing servo range until stopped."""

from itertools import chain, cycle
from threading import Event
from time import monotonic, sleep


SERVO_MIN = 0
SERVO_MAX = 90
SERVO_CENTER = (SERVO_MIN + SERVO_MAX) // 2
SERVO_CH = 0
STEP_SECONDS = 0.01
PARK_SETTLE_SECONDS = 0.5


def run_motor(stop, deadline=float('inf')):
    if stop.is_set() or monotonic() >= deadline:
        return

    import pi_servo_hat

    servo = pi_servo_hat.PiServoHat()
    if not servo.is_connected():
        raise RuntimeError('Pi Servo pHAT not found at I2C address 0x40')

    moved = False
    try:
        if stop.is_set() or monotonic() >= deadline:
            return
        # Resume the controller after a previous round without resetting the I2C bus.
        if servo.PCA9685.get_restart_bit():
            servo.PCA9685.restart_pwm_channels()
        else:
            servo.wake()
        descending = range(SERVO_MAX, SERVO_MIN, -1)
        ascending = range(SERVO_MIN, SERVO_MAX)
        angles = chain(range(SERVO_CENTER, SERVO_MAX), cycle(chain(descending, ascending)))
        for angle in angles:
            if stop.is_set() or monotonic() >= deadline:
                break
            servo.move_servo_position(SERVO_CH, angle)
            moved = True
            stop.wait(min(STEP_SECONDS, deadline - monotonic()))
    finally:
        try:
            if moved:
                servo.move_servo_position(SERVO_CH, SERVO_CENTER)
                sleep(PARK_SETTLE_SECONDS)
        finally:
            servo.sleep()


if __name__ == '__main__':
    try:
        run_motor(Event())
    except KeyboardInterrupt:
        print('Hoop motor stopped.')
