import time
import math
import board
import busio
import adafruit_ssd1306
from PIL import Image, ImageDraw

i2c = busio.I2C(board.SCL, board.SDA)
oled = adafruit_ssd1306.SSD1306_I2C(
    128, 32, i2c, addr=0x3C
)
oled.contrast(180)

def draw_pattern(category, t):
    image = Image.new("1", (128, 32))
    draw = ImageDraw.Draw(image)

    if category == "YELLOW":
        for i in range(5):
            p = max(0, min(1, (t % 3.4 - i * 0.24) / 0.48))
            h = int((8 + i * 4) * p)
            x = 22 + i * 18
            if h > 0:
                draw.rectangle(
                    (x, 28-h, x+8, 28), fill=1
                )

    elif category == "RED":
        for i in range(3):
            cx = 24 + i * 40
            s = 0.85 + 0.15 * math.sin(t * 5)
            points = []
            for j in range(100):
                a = j * 2 * math.pi / 100
                x = 16 * math.sin(a)**3
                y = -(13*math.cos(a)
                      - 5*math.cos(2*a)
                      - 2*math.cos(3*a)
                      - math.cos(4*a))
                points.append(
                    (cx+x*s*0.8, 15+y*s*0.8)
                )
            draw.polygon(points, fill=1)

    elif category == "PURPLE":
        for i in range(3):
            r = 4 + ((t * 0.45 + i/3) % 1) * 54
            h = r * 0.25
            draw.ellipse(
                (64-r, 16-h, 64+r, 16+h),
                outline=1, width=2
            )

    elif category == "BLUE":
        points = [
            (x, 16 + 8*math.sin(x*0.09-t*2.1))
            for x in range(128)
        ]
        draw.line(points, fill=1, width=3)

    oled.image(image)
    oled.show()

try:
    for category in ["YELLOW", "RED", "PURPLE", "BLUE"]:
        print("Testing:", category)
        start = time.monotonic()
        while time.monotonic() - start < 8:
            draw_pattern(
                category, time.monotonic()-start
            )
            time.sleep(0.05)

finally:
    oled.fill(0)
    oled.show()
