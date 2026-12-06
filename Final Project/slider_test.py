import time, board
try:
    from adafruit_ads1x15 import ADS1115, AnalogIn, ads1x15
    ads = ADS1115(board.I2C()); ch = AnalogIn(ads, ads1x15.Pin.A0)
except ImportError:
    import adafruit_ads1x15.ads1115 as ADS
    from adafruit_ads1x15.analog_in import AnalogIn
    ads = ADS.ADS1115(board.I2C()); ch = AnalogIn(ads, ADS.P0)
while True:
    print(f"{ch.voltage:.2f} V")
    time.sleep(0.2)

