import time
import qwiic_proximity

sensor = qwiic_proximity.QwiicProximity()

if not sensor.connected:
    raise RuntimeError("Proximity sensor not connected")

sensor.begin()

DOCK_THRESHOLD = 500
LIFT_THRESHOLD = 100
STABLE_TIME = 0.5

state = None
candidate = None
since = time.monotonic()

print("MANIFEST - Crystal Dock Test")

try:
    while True:
        value = sensor.get_proximity()

        if value >= DOCK_THRESHOLD:
            detected = "DOCKED"
        elif value <= LIFT_THRESHOLD:
            detected = "LIFTED"
        else:
            detected = None

        now = time.monotonic()

        if detected != candidate:
            candidate = detected
            since = now

        if (candidate is not None
                and candidate != state
                and now - since >= STABLE_TIME):
            state = candidate
            print(f"{state} | Proximity: {value}")

        time.sleep(0.05)

except KeyboardInterrupt:
    print("\nTest complete")
