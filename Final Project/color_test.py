import time
import board
import busio
from adafruit_apds9960.apds9960 import APDS9960

i2c = busio.I2C(board.SCL, board.SDA)
sensor = APDS9960(i2c)

sensor.enable_color = True
sensor.enable_proximity = True

print("MANIFEST - Color Sensor Test")
print("Press Ctrl+C to stop")

try:
    while True:
        if sensor.color_data_ready:
            r, g, b, c = sensor.color_data
            proximity = sensor.proximity

            print(
                f"R: {r:5} | G: {g:5} | B: {b:5} | "
                f"Clear: {c:5} | Proximity: {proximity}"
            )

        time.sleep(0.3)

except KeyboardInterrupt:
    print("\nTest stopped.")
