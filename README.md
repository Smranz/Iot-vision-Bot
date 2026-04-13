# 🤖 VisionBot: Dual-Authentication Security Portal

VisionBot is a professional-grade access control system that combines **NFC Credential Verification** with **AI-Powered Face Recognition**. It uses a NodeMCU V3 (ESP8266) as an IoT trigger and a FastAPI backend to perform biometric verification via a laptop's webcam.

---

## 🗺️ How the System Works

```
┌─────────────────────────────────────────────────────────┐
│                     YOUR LAPTOP                         │
│                                                         │
│   python -m uvicorn main:app   ← ONE command runs all  │
│                                                         │
│   Backend  (main.py)     ← FastAPI server               │
│   AI       (face_service.py) ← FaceNet recognition     │
│   Database (database.py) ← SQLite (auto-setup)         │
│   Frontend (templates/)  ← Jinja2 HTML served by API   │
│                                                         │
│   Webcam → Face AI → Access Granted / Denied            │
└──────────────────────────┬──────────────────────────────┘
                           │ WiFi (same network)
                  ┌────────▼────────┐
                  │  NodeMCU V3     │
                  │  + MFRC522 NFC  │
                  │  Scans card →   │
                  │  POST /api/...  │
                  └─────────────────┘
```

---

## ⚡ Quick Start (Daily Run)

Open PowerShell in the project folder and run:

```powershell
# 1. Start the server
python -m uvicorn main:app --host 0.0.0.0 --port 8000

# 2. Access the UI
# → Terminal: http://localhost:8000
# → Admin:    http://localhost:8000/admin
```

---

## 💻 Software Setup (First Time Only)

### 1. Install Python
Install **Python 3.10 to 3.14**. During installation, ensure you check ✅ **"Add Python to PATH"**.

### 2. Install Dependencies
Run these commands in PowerShell to install the AI engine and web framework:

```powershell
# Install core packages
python -m pip install fastapi "uvicorn[standard]" python-multipart opencv-python Pillow jinja2 websockets "passlib[bcrypt]" bcrypt python-dotenv itsdangerous starlette torch torchvision facenet-pytorch tqdm requests --no-deps -q

# Install sub-dependencies
python -m pip install urllib3 certifi charset-normalizer idna anyio httptools watchfiles websockets uvloop click h11 -q
```

### 3. Configure Environment
Copy the example environment file and set your secret key:
```powershell
copy .env.example .env
```

---

## 🔌 Hardware Configuration (NodeMCU V3)

### 1. Wiring (MFRC522 to NodeMCU)
| MFRC522 Pin | NodeMCU V3 Pin | Description |
| :--- | :--- | :--- |
| **SDA (SS)** | **D2** (GPIO 4) | SPI Slave Select |
| **SCK** | **D5** (GPIO 14) | SPI Clock |
| **MOSI** | **D7** (GPIO 13) | SPI Master Out |
| **MISO** | **D6** (GPIO 12) | SPI Master In |
| **RST** | **D1** (GPIO 5) | Module Reset |
| **GND** | **GND** | Ground |
| **3.3V** | **3V3** | **Power (3.3V ONLY)** |

### 2. Upload Firmware
1. Open `esp32_secucam/esp32_secucam.ino` in **Arduino IDE**.
2. Install **ESP8266 Board Core** and **MFRC522** library.
3. Update `SSID`, `PASSWORD`, and `PYTHON_SERVER` (your laptop's IP) in the code.
4. Select Board: **NodeMCU 1.0 (ESP-12E Module)** and click **Upload**.

---

## 🚀 How to Use
1. **Login:** Access `http://localhost:8000/admin` to create an admin account.
2. **Enroll:** Add a person with their name, NFC Card UID, and a clear face photo.
3. **Verify:** Go to `http://localhost:8000`. Scan the NFC card to trigger the webcam; look at the camera to verify your identity.

---

## 🏗️ Technical Stack
* **Backend:** FastAPI, Python, Uvicorn
* **AI Engine:** Face-Recognition (MTCNN / FaceNet) via PyTorch
* **Database:** SQLite3
* **Hardware:** C++ / Arduino (ESP8266)
* **Frontend:** HTML5, CSS3, JavaScript (Webcam API)

---

## 🔄 Changing WiFi Networks
Whenever you move to a new network:
1. Find your new Laptop IP via `ipconfig`.
2. Update `PYTHON_SERVER` in the Arduino sketch and re-upload.
3. Update `ESP32_STREAM_URL` in your `.env` file.
