import math
import adafruit_ssd1306
from PIL import Image, ImageDraw, ImageFont


class ManifestOLED:

    def __init__(self, i2c):
        self.oled = adafruit_ssd1306.SSD1306_I2C(
            128, 32, i2c, addr=0x3C
        )
        self.oled.contrast(180)
        self.clear()

    def clear(self):
        self.oled.fill(0)
        self.oled.show()

    def render(self, color, t, phase="active"):
        image = Image.new("1", (128, 32))
        draw = ImageDraw.Draw(image)

        if phase == "select":
            font = ImageFont.load_default()
            draw.text(
                (64, 5), "FIND YOUR TOKEN",
                font=font, fill=1, anchor="mt"
            )

            label = (color or "").upper()
            text_image = Image.new("1", (64, 12))
            td = ImageDraw.Draw(text_image)
            td.text((32, 0), label, font=font,
                    fill=1, anchor="mt")
            text_image = text_image.resize(
                (128, 24), Image.Resampling.NEAREST
            )
            image.paste(text_image, (0, 12))

        elif phase == "idle":
            level = 0.08 + 0.92 * (
                0.5 - 0.5 * math.cos(t * 2 * math.pi / 4)
            )

            for y in range(32):
                for x in range(128):
                    threshold = (
                        x*37 + y*53 + x*y*7
                    ) % 100

                    if threshold < level * 100:
                        image.putpixel((x, y), 1)

        elif phase == "complete":
            draw.rectangle((0, 0, 127, 31), fill=1)

        elif color == "YELLOW":
            for i in range(5):
                p = max(0, min(
                    1, (t % 3.4 - i * 0.24) / 0.48
                ))
                h = int((8 + i * 4) * p)
                x = 22 + i * 18

                if h > 0:
                    draw.rectangle(
                        (x, 28-h, x+8, 28), fill=1
                    )

        elif color == "PINK":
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

        elif color == "GREEN":
            for i in range(3):
                r = 4 + ((t * 0.45 + i/3) % 1) * 54
                h = r * 0.25

                draw.ellipse(
                    (64-r, 16-h, 64+r, 16+h),
                    outline=1, width=2
                )

        elif color == "BLUE":
            points = [
                (x, 16 + 8*math.sin(x*0.09-t*2.1))
                for x in range(128)
            ]

            draw.line(points, fill=1, width=3)

        self.oled.image(image)
        self.oled.show()
