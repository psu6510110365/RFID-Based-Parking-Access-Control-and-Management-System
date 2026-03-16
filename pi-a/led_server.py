from flask import Flask
import RPi.GPIO as GPIO
import time

GREEN = 27
RED = 17

GPIO.setmode(GPIO.BCM)
GPIO.setup(GREEN, GPIO.OUT)
GPIO.setup(RED, GPIO.OUT)

def green_on():
    GPIO.output(GREEN, True)
    GPIO.output(RED, False)
    time.sleep(5)
    GPIO.output(GREEN, False)
    GPIO.output(RED, True)

def red_on():
    GPIO.output(RED, True)
    GPIO.output(GREEN, False)

red_on()

app = Flask(__name__)

@app.route("/led/green", methods=["POST"])
def green():
    green_on()
    return "GREEN 5s"

@app.route("/led/red", methods=["POST"])
def red():
    red_on()
    return "RED"

app.run(host="0.0.0.0", port=6000)