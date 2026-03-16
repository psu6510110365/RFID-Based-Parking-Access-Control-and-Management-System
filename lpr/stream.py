from flask import Flask, Response
import cv2

RTSP_URL = "rtsp://root:Axis_2025@192.168.1.101//axis-media/media.amp"
cap = cv2.VideoCapture(RTSP_URL)

app = Flask(__name__)

def gen_frames():
    while True:
        success, frame = cap.read()
        if not success:
            break

        ret, buffer = cv2.imencode('.jpg', frame)
        frame = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@app.route('/video')
def video():
    return Response(gen_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

app.run(host="0.0.0.0", port=7000)
