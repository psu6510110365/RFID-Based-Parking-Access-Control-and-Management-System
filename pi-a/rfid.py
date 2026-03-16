from mfrc522 import SimpleMFRC522
import requests
import time

API = "http://192.168.1.100:5000/api/rfid/entry"

reader = SimpleMFRC522()

print("แตะบัตร RFID...")

while True:
    uid, _ = reader.read()
    uid = str(uid)

    print("UID:", uid)

    try:
        res = requests.post(API, json={"uid": uid}, timeout=3)
        print(res.json())
    except Exception as e:
        print("API Error:", e)

    time.sleep(2)