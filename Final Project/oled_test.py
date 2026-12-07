import time
import board
import busio
import adafruit_ssd1306

i2c = busio.I2C(board.SCL, board.SDA)

oled = adafruit_ssd1306.SSD1306_I2C(
    128, 32, i2c, addr=0x3C
)

try:
    oled.fill(1)

    for brightness in [10, 50, 120, 255]:
        print("Brightness:", brightness)
        oled.contrast(brightness)
        oled.show()
        time.sleep(3)

finally:
    oled.fill(0)
    oled.show()
    print("Test complete")
