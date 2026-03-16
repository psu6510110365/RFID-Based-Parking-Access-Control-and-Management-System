
from flask import Flask, jsonify, render_template, request
from db import get_db
from datetime import datetime
import requests
from flask import Response
import cv2
import numpy as np
import os
import time

# ================= CONFIG =================
LED_GREEN_API = "http://192.168.1.102:6000/led/green"
LED_RED_API   = "http://192.168.1.102:6000/led/red"
# =========================================

# ================= PARKING CONFIG =================
TOTAL_CAPACITY = 50
MEMBER_CAPACITY = 30
GUEST_CAPACITY = 20
# ==================================================

app = Flask(__name__)

from flask import send_from_directory

@app.route('/snapshots/<filename>')
def serve_snapshot(filename):
    return send_from_directory('static/snapshots', filename)

# ===== LIVE STREAM BUFFER =====
latest_frame = None

# ================= PARKING COUNT FUNCTION =================
def get_current_parking():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT channel, COUNT(*)
        FROM logs
        WHERE allowed = TRUE
        AND exit_time IS NULL
        GROUP BY channel
    """)

    rows = cur.fetchall()
    conn.close()

    member_count = 0
    guest_count = 0

    for r in rows:
        if r[0] and "MEMBER" in r[0]:
            member_count += r[1]
        else:
            guest_count += r[1]

    return member_count, guest_count

# ================= DASHBOARD =================
@app.route("/")
def dashboard():
    return render_template("dashboard.html")

# ================= CURRENT PARKED PAGE =================
@app.route("/current")
def current_page():
    return render_template("current.html")

# ================= REGISTER MEMBER =================
@app.route("/register", methods=["GET"])
def register_page():
    return render_template("register.html")

@app.route("/api/register", methods=["POST"])
def register_member():
    data = request.json

    name = data.get("name")
    phone = data.get("phone")
    plate = data.get("plate_no")
    uid = data.get("uid")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO members (uid, name, phone, plate_no, is_guest)
        VALUES (%s, %s, %s, %s, FALSE)
    """, (uid, name, phone, plate))

    conn.commit()
    conn.close()

    return jsonify({
        "status": "success",
        "message": "Member registered successfully"
    })


# ================= GET LOGS =================
@app.route("/api/logs")
def get_logs():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            COALESCE(m.name,'Guest'),
            l.plate_no,
            l.entry_time,
            l.allowed,
            l.channel,
            l.image_path
        FROM logs l
        LEFT JOIN members m ON l.member_id = m.id
        ORDER BY l.entry_time DESC
        LIMIT 30
    """)
    rows = cur.fetchall()

    cur.execute("SELECT COUNT(*) FROM logs")
    total = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM logs WHERE allowed = TRUE")
    allowed = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM logs WHERE allowed = FALSE")
    denied = cur.fetchone()[0]

    conn.close()

    logs = []
    for r in rows:
        logs.append({
            "name": r[0],
            "plate": r[1],
            "time": r[2].strftime("%Y-%m-%d %H:%M:%S"),
            "status": "Allowed" if r[3] else "Denied",
            "channel": r[4],
            "image_path": r[5]
        })

    return jsonify({
        "total": total,
        "allowed": allowed,
        "denied": denied,
        "logs": logs
    })

# ================= LPR ENTRY =================
@app.route("/api/lpr/entry", methods=["POST"])
def lpr_entry():

    plate = request.form.get("plate_no")
    image_file = request.files.get("image")

    filename = None

    if image_file:
        os.makedirs("static/snapshots", exist_ok=True)
        filename = image_file.filename
        save_path = os.path.join("static/snapshots", filename)
        image_file.save(save_path)


    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT id FROM members WHERE plate_no = %s", (plate,))
    member = cur.fetchone()

    if member:
        allowed = True
        member_id = member[0]
        channel = "LPR-MEMBER"
    else:
        allowed = True      # Guest ก็ผ่านได้
        member_id = None
        channel = "LPR-GUEST"

       # ===== CHECK PARKING CAPACITY =====
    member_count, guest_count = get_current_parking()

    if not member and guest_count >= GUEST_CAPACITY:
        try:
            requests.post(LED_RED_API, timeout=2)
        except:
            pass
        return jsonify({"status": "parking_full_guest"})


    cur.execute("""
        INSERT INTO logs (member_id, plate_no, entry_time, allowed, channel, image_path)
        VALUES (%s, %s, NOW(), %s, %s, %s)
    """, (member_id, plate, allowed, channel,   f"snapshots/{filename}" if filename else None ))

    conn.commit()
    conn.close()

    # 🔥 สั่งไฟ LED เป็นสีเขียว
    try:
        requests.post(LED_GREEN_API, timeout=2)
    except:
        pass

    return jsonify({"status": "allowed", "plate": plate})

# ================= RFID ENTRY =================

@app.route("/api/rfid/entry", methods=["POST"])
def rfid_entry():
    data = request.json
    uid = data.get("uid")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT id, plate_no FROM members WHERE uid = %s", (uid,))
    member = cur.fetchone()

    if member:
        allowed = True
        member_id = member[0]
        plate = member[1]

        # ✅ เช็คว่ารถคันนี้ยังอยู่ในลานหรือยัง
        cur.execute("""
            SELECT COUNT(*) FROM logs
            WHERE member_id = %s
            AND exit_time IS NULL
        """, (member_id,))
        already_inside = cur.fetchone()[0]

        # ถ้ายังไม่อยู่ในลาน → ให้เข้า
        if already_inside == 0:
            cur.execute("""
                INSERT INTO logs (member_id, plate_no, entry_time, allowed, channel)
                VALUES (%s, %s, NOW(), %s, 'RFID-MEMBER')
            """, (member_id, plate, allowed))

        conn.commit()
        conn.close()

        try:
            requests.post(LED_GREEN_API, timeout=2)
        except:
            pass

        return jsonify({"status": "allowed", "plate": plate})

    else:
        # ไม่ใช่สมาชิก
        cur.execute("""
            INSERT INTO logs (member_id, plate_no, entry_time, allowed, channel)
            VALUES (NULL, '-', NOW(), FALSE, 'RFID')
        """)
        conn.commit()
        conn.close()

        try:
            requests.post(LED_RED_API, timeout=2)
        except:
            pass

        return jsonify({"status": "denied"})

latest_uid = None

@app.route("/api/rfid/latest")
def get_latest_uid():
    return jsonify({"uid": latest_uid})

@app.route("/api/rfid/scan", methods=["POST"])
def rfid_scan():
    global latest_uid
    data = request.json
    latest_uid = data.get("uid")
    return jsonify({"status": "ok"})

@app.route("/api/latest")
def latest():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT plate_no, allowed, image_path
        FROM logs
        ORDER BY entry_time DESC
        LIMIT 1
    """)
    row = cur.fetchone()
    conn.close()

    if not row:
        return jsonify({})

    return jsonify({
        "plate": row[0],
        "allowed": row[1],
        "image": row[2]
    })


# ================= ACTIVITY CHART DATA =================
@app.route("/api/activity")
def activity_data():
    mode = request.args.get("mode", "daily")  # daily หรือ monthly
    date = request.args.get("date")  # รูปแบบ: 2026-01-14

    conn = get_db()
    cur = conn.cursor()

    if date:
        # ====== เลือกวันย้อนหลัง ======
        cur.execute("""
            SELECT
                TO_CHAR(entry_time, 'HH24') AS hour,
                SUM(CASE WHEN allowed = TRUE THEN 1 ELSE 0 END) AS allowed,
                SUM(CASE WHEN allowed = FALSE THEN 1 ELSE 0 END) AS denied
            FROM logs
            WHERE entry_time::date = %s
            GROUP BY hour
            ORDER BY hour
        """, (date,))

    elif mode == "monthly":

 # ====== รายเดือน (แสดงเป็นรายวัน) ======
        cur.execute("""
            SELECT
                TO_CHAR(entry_time, 'DD') AS day,
                SUM(CASE WHEN allowed = TRUE THEN 1 ELSE 0 END) AS allowed,
                SUM(CASE WHEN allowed = FALSE THEN 1 ELSE 0 END) AS denied
            FROM logs
            WHERE DATE_TRUNC('month', entry_time) = DATE_TRUNC('month', CURRENT_DATE)
            GROUP BY day
            ORDER BY day
        """)

    else:
 # ====== รายวัน (แสดงเป็นรายชั่วโมง) ======

       cur.execute("""
           SELECT
              to_char(entry_time, 'HH24:MI') AS hour,
              SUM(CASE WHEN allowed = TRUE THEN 1 ELSE 0 END) AS allowed,
              SUM(CASE WHEN allowed = FALSE THEN 1 ELSE 0 END) AS denied
           FROM logs
           WHERE entry_time::date = CURRENT_DATE
           GROUP BY hour
           ORDER BY hour
       """)

    rows = cur.fetchall()
    conn.close()

    rows.reverse()  # ให้เรียงจากเวลาเก่า -> ใหม่

    return jsonify({
        "labels": [r[0] for r in rows],
        "allowed": [r[1] for r in rows],
        "denied": [r[2] for r in rows]
    })

# ================= PARKING STATUS API =================
@app.route("/api/parking_status")
def parking_status():
    member_count, guest_count = get_current_parking()

    return jsonify({
        "member": member_count,
        "guest": guest_count,
        "member_available": MEMBER_CAPACITY - member_count,
        "guest_available": GUEST_CAPACITY - guest_count
    })

# ================= SIMULATE EXIT =================
@app.route("/api/exit", methods=["POST"])
def simulate_exit():
    plate = request.json.get("plate_no")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        UPDATE logs
        SET exit_time = NOW()
        WHERE id = (
            SELECT id FROM logs
            WHERE plate_no = %s
            AND exit_time IS NULL
            ORDER BY entry_time DESC
            LIMIT 1
        )
    """, (plate,))

    conn.commit()
    conn.close()

    return jsonify({"status": "exited", "plate": plate})


# ================= ANALYTICS API =================
@app.route("/api/analytics")
def analytics():
    conn = get_db()
    cur = conn.cursor()

    # ===== Hourly traffic today =====
    cur.execute("""
        SELECT EXTRACT(HOUR FROM entry_time) as hour,
               COUNT(*)
        FROM logs
        WHERE entry_time::date = CURRENT_DATE
        GROUP BY hour
        ORDER BY hour
    """)
    rows = cur.fetchall()

    if not rows:
        conn.close()
        return jsonify({})

    hours = [int(r[0]) for r in rows]
    counts = [r[1] for r in rows]

    # ===== Linear Regression =====
    n = len(hours)
    sum_x = sum(hours)
    sum_y = sum(counts)
    sum_xy = sum(x*y for x,y in zip(hours,counts))
    sum_x2 = sum(x*x for x in hours)

    slope = (n*sum_xy - sum_x*sum_y) / (n*sum_x2 - sum_x*sum_x + 1e-9)
    intercept = (sum_y - slope*sum_x) / n

    next_hour = max(hours) + 1
    predicted = int(slope * next_hour + intercept)

    peak_hour = hours[counts.index(max(counts))]
    avg = round(sum_y/n,2)

    # ===== Heatmap (0-23) =====
    heatmap = {h:0 for h in range(24)}
    for h,c in zip(hours,counts):
        heatmap[h] = c

    # ===== Member / Guest Ratio =====
    cur.execute("""
        SELECT
            SUM(CASE WHEN member_id IS NOT NULL THEN 1 ELSE 0 END),
            SUM(CASE WHEN member_id IS NULL THEN 1 ELSE 0 END)
        FROM logs
        WHERE entry_time::date = CURRENT_DATE
    """)
    member_count, guest_count = cur.fetchone()

    total = (member_count or 0) + (guest_count or 0)

    member_ratio = round((member_count/total)*100,2) if total else 0
    guest_ratio = round((guest_count/total)*100,2) if total else 0

    # ===== Average Duration =====
    cur.execute("""
        SELECT AVG(EXTRACT(EPOCH FROM (exit_time - entry_time))/3600)
        FROM logs
        WHERE exit_time IS NOT NULL
    """)
    avg_duration = cur.fetchone()[0]
    avg_duration = round(avg_duration,2) if avg_duration else 0

    conn.close()

    return jsonify({
        "peak_hour": peak_hour,
        "average_per_hour": avg,
        "prediction_next_hour": predicted,
        "member_ratio": member_ratio,
        "guest_ratio": guest_ratio,
        "average_duration": avg_duration,
        "heatmap": heatmap
    })

# ================= CURRENT PARKED API =================
@app.route("/api/current_parked")
def current_parked():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            plate_no,
            channel,
            entry_time,
            EXTRACT(EPOCH FROM (NOW() - entry_time))/60 AS minutes
        FROM logs
        WHERE exit_time IS NULL
        AND allowed = TRUE
        ORDER BY entry_time ASC
    """)

    rows = cur.fetchall()
    conn.close()

    data = []
    for r in rows:
        data.append({
            "plate": r[0],
            "channel": r[1],
            "entry_time": r[2].strftime("%Y-%m-%d %H:%M:%S"),
            "minutes": int(r[3])
        })

    return jsonify(data)

# ================= RUN =================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)