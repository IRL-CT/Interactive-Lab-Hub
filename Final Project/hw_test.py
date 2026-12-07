"""Check every Raspberry Jam part at once.

    python3 hw_test.py

Lists which parts are found on the I2C bus, then shows live readings:
buttons light their LEDs, the slider fills its LEDs, the OLED shows the encoder position,
and (if plugged in) the MPR121 shows which pads are touched. Ctrl+C to quit.
"""
import time
import hardware as hw

i2c = hw.i2c_bus()
found = hw.scan(i2c)

print("I2C parts:")
for name, addr in hw.ADDR.items():
    print(f"  {name:8s} {hex(addr)}  {'OK' if addr in found else 'MISSING'}")
extra = found - set(hw.ADDR.values())
if extra:
    print("  unknown: " + ", ".join(hex(a) for a in sorted(extra)))
print()


def maybe(name, make):
    if hw.ADDR[name] not in found:
        return None
    try:
        return make()
    except Exception as e:
        print(f"  {name}: found but failed to start ({e})")
        return None


play = maybe("play", lambda: hw.Button(hw.ADDR["play"]))
stop = maybe("stop", lambda: hw.Button(hw.ADDR["stop"]))
fx1 = maybe("fx1", lambda: hw.Button(hw.ADDR["fx1"]))
fx2 = maybe("fx2", lambda: hw.Button(hw.ADDR["fx2"]))
enc = maybe("encoder", lambda: hw.Encoder(i2c))
slider = maybe("slider", lambda: hw.Slider(i2c))
oled = maybe("oled", lambda: hw.Oled(i2c))


def make_touch():
    import adafruit_mpr121
    return adafruit_mpr121.MPR121(i2c, address=hw.ADDR["mpr121"])


touch = maybe("mpr121", make_touch)

try:
    while True:
        parts = []
        if play:
            d = play.is_down(); play.led(d); parts.append(f"play:{'X' if d else '-'}")
        if stop:
            d = stop.is_down(); stop.led(d); parts.append(f"stop:{'X' if d else '-'}")
        for name, b in (("fx1", fx1), ("fx2", fx2)):
            if b:
                d = b.is_down(); b.led(d); parts.append(f"{name}:{'X' if d else '-'}")
        if enc:
            pos = enc.position()
            parts.append(f"enc:{pos:4d}{'*' if enc.is_down() else ' '}")
            if oled:
                oled.show(f"enc {pos}", "hw_test")
        if slider:
            v = slider.value(); slider.show_level(v); parts.append(f"slider:{v:4.0%}")
        if touch:
            pads = [i for i in range(12) if touch[i].value]
            parts.append(f"pads:{pads}")
        print("  ".join(parts) + "      ", end="\r")
        time.sleep(0.02)
except KeyboardInterrupt:
    print()
finally:
    for b in (play, stop, fx1, fx2):
        if b:
            b.led(False)
    if slider:
        slider.off()
    if oled:
        oled.clear()
