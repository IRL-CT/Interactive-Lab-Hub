import time
import qwiic_proximity

sensor = qwiic_proximity.QwiicProximity()

if not sensor.connected:
    print("Sensor not connected")
    raise SystemExit

sensor.begin()

THRESHOLD = 100

while True:
    value = sensor.get_proximity()

    if value >= THRESHOLD:
        print(f"DETECTED | Value: {value}")
    else:
        print(f"No object | Value: {value}")

    time.sleep(0.05)
