from flask import Flask, request, jsonify, render_template
from ultralytics import YOLO
from flask_cors import CORS
import os
import smtplib
import requests
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

app = Flask(__name__)
CORS(app)

# --- CONFIGURATION ---
model = YOLO(r"C:\Users\ajith\Downloads\best.pt")

# Email Config
SENDER_EMAIL = "ajithbhumireddy30@gmail.com"
APP_PASSWORD = "mtxqtelkagklijrs"
RECEIVER_EMAIL = "ajithbhumireddy30@gmail.com"

# Telegram Config
TELEGRAM_BOT_TOKEN = '8714787344:AAFBKDqL5dg7Kqobnqv3CoRY0PivGloOdb0'
TELEGRAM_USER_ID = '5493856430'

alert_active = False 

def send_alerts(detections, image_path):
    """Sends Telegram message and Email with the violation photo."""
    
    # 1. Prepare Report Text
    report = "🚨 PPE VIOLATION REPORT\n\n"
    for label, info in detections.items():
        report += f"🔹 {label}: {info['count']}\n"
    
    # --- TELEGRAM (Text Only) ---
    try:
        tg_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(tg_url, data={"chat_id": TELEGRAM_USER_ID, "text": report})
        print("✅ Telegram Sent")
    except Exception as e:
        print(f"❌ Telegram Error: {e}")

    # --- EMAIL (Text + Photo Attachment) ---
    try:
        msg = MIMEMultipart()
        msg["From"] = SENDER_EMAIL
        msg["To"] = RECEIVER_EMAIL
        msg["Subject"] = "🚨 PPE VIOLATION ALERT (Photo Attached)"

        # Attach Text Body
        msg.attach(MIMEText(report, "plain"))

        # Attach Photo
        with open(image_path, "rb") as attachment:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= violation_capture.jpg",
            )
            msg.attach(part)

        # Send via SMTP
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        print("✅ Email with Photo Sent")
        
    except Exception as e:
        print(f"❌ Email Error: {e}")

@app.route("/")
def home():
    return render_template("Detection.html")

@app.route("/predict", methods=["POST"])
def predict_api():
    global alert_active
    file = request.files.get("image")
    if not file:
        return jsonify({"error": "No image"}), 400

    os.makedirs("uploads", exist_ok=True)
    filepath = os.path.join("uploads", file.filename)
    file.save(filepath)

    results = model.predict(source=filepath, conf=0.25, verbose=False)
    detections = {}
    has_violation = False

    for r in results:
        for box in r.boxes:
            cls_id = int(box.cls[0])
            label = model.names[cls_id]
            
            if label not in detections:
                detections[label] = {"count": 0}
            detections[label]["count"] += 1
            
            # Check for violation
            if label.lower().replace(" ", "-") in ["no-mask", "no-hardhat", "no-safety-vest"]:
                has_violation = True

    if has_violation:
        if not alert_active:
            # ✅ Now passing both detections AND the image path
            send_alerts(detections, filepath)
            alert_active = True
    else:
        alert_active = False

    return jsonify(detections)

if __name__ == "__main__":
    app.run(debug=True)