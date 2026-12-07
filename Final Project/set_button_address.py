"""Change a SparkFun Qwiic button's I2C address (it's saved on the button).

Every Qwiic button ships as 0x6F, so with several on the chain they all answer at once.
Connect ONLY the button you want to change (unplug the other 0x6F buttons), then:

    python3 set_button_address.py 0x6D        # from 0x6F to 0x6D
    python3 set_button_address.py 0x6C 0x6F   # explicit: to 0x6C from 0x6F
"""
import sys
import time

import qwiic_button

if len(sys.argv) < 2:
    sys.exit(__doc__)
new = int(sys.argv[1], 16)
old = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x6F

b = qwiic_button.QwiicButton(old)
if not b.begin():
    sys.exit(f"No button found at {hex(old)}.")
b.set_I2C_address(new)
time.sleep(0.1)
check = qwiic_button.QwiicButton(new)
print(f"Moved button {hex(old)} -> {hex(new)}" if check.begin() else
      f"Sent the change, but nothing answers at {hex(new)} yet. Run i2cdetect -y 1 to check.")
