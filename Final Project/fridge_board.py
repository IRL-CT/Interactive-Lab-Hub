"""
The roommates' side of Fridge Watch: run on a laptop (or any computer) to see
the shared fridge and get expiry alerts as desktop notifications.

    python fridge_board.py              # everyone's alerts
    python fridge_board.py --me Aryan   # only notify for my items

Needs paho-mqtt<2.
"""
import argparse
import json
import os
import platform
import socket
import subprocess

import paho.mqtt.client as mqtt

BROKER, PORT = "farlab.infosci.cornell.edu", 1883
ROOT = "IDD/fridgewatch"


def notify(title, msg):
    if platform.system() == "Darwin":
        safe = msg.replace('"', "'")
        subprocess.run(["osascript", "-e", f'display notification "{safe}" with title "{title}" sound name "Glass"'])


def say(msg):
    if platform.system() == "Darwin":
        subprocess.Popen(["say", msg])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--me", help="only pop up notifications for this roommate")
    ap.add_argument("--speak", action="store_true", help="read alerts aloud (macOS say)")
    args = ap.parse_args()

    def on_connect(c, u, f, rc):
        print("connected, waiting for the fridge..." if rc == 0 else f"refused rc={rc}")
        c.subscribe(f"{ROOT}/#")

    def on_message(c, u, msg):
        topic = msg.topic.split("/")[-1]
        try:
            data = json.loads(msg.payload.decode())
        except ValueError:
            data = msg.payload.decode()
        if topic == "online":
            print("fridge is", "ONLINE" if data in (1, "1") else "OFFLINE")
        elif topic == "inventory":
            print(f"\n--- fridge @ {data['t']} ---")
            for row in data["items"]:
                flag = "  !!" if row["days_left"] <= 1 else ""
                print(f"  {row['days_left']:5.1f} days  {row['owner']:<10} {row['item']}{flag}")
            if not data["items"]:
                print("  (empty)")
        elif topic == "event":
            print(f"  * {data['msg']}")
        elif topic == "alert":
            print(f"\n  >>> ALERT: {data['msg']}\n")
            if not args.me or data["owner"].lower() == args.me.lower():
                notify("Fridge Watch", data["msg"])
                if args.speak:
                    say(data["msg"])

    client = mqtt.Client(client_id=f"fridgeboard-{socket.gethostname()}-{os.getpid()}")
    client.username_pw_set("idd", "device@theFarm")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT, keepalive=30)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
