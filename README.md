# VisionBot: Dual-Authentication Security Portal

VisionBot is a high-security access control system that combines **NFC Credential Verification** with **AI-Powered Face Recognition**. The system uses a NodeMCU V3 as a lightweight IoT trigger and your laptop's built-in webcam for professional-grade biometric scanning.

---

## 🛠️ Hardware Requirements
* **Microcontroller:** NodeMCU V3 (ESP8266)
* **NFC Module:** MFRC522 RFID Reader
* **Camera:** Integrated Laptop Webcam (for high-speed authentication)

### Wiring Connections (NodeMCU V3)
| MFRC522 Pin | NodeMCU V3 Pin | Description |
| :--- | :--- | :--- |
| **SDA (SS)** | **D2** (GPIO 4) | SPI Slave Select |
| **SCK** | **D5** (GPIO 14) | SPI Clock |
| **MOSI** | **D7** (GPIO 13) | SPI Master Out |
| **MISO** | **D6** (GPIO 12) | SPI Master In |
| **RST** | **D1** (GPIO 5) | Module Reset |
| **GND** | **GND** | Ground |
| **3.3V** | **3V3** | **Power (Do NOT use 5V)** |

---

## ⚡ Quick Start Commands (Daily Use)

### 1. Find your Laptop IP
```powershell
ipconfig | findstr IPv4
```

### 2. Start the Backend Server
```powershell
.\venv\Scripts\activate
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. Open the Terminal UI
Open your browser to: `http://localhost:8000`

---

## 💻 Initial Software Setup (First Time Only)
1. Ensure you have **Python 3.10+** installed.
2. Navigate to the project folder.
3. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   ```

## 🔌 Hardware Configuration (Arduino IDE)

1. Open `esp32_secucam/esp32_secucam.ino` in the Arduino IDE.
2. Install the **ESP8266 Board Core** (Tools > Board > Boards Manager).
3. Install the **MFRC522** library by GithubCommunity.
4. **Update the IP Address:**
   Modify the `PYTHON_SERVER` line in the code to match your laptop's current IP:
   ```cpp
   const char* PYTHON_SERVER = "http://192.168.1.XX:8000"; 
   ```
5. Select Board: **NodeMCU 1.0 (ESP-12E Module)** and click **Upload**.

---

## 🚀 How to Use
1. Open your browser to `http://localhost:8000`.
2. Scan a registered NFC card.
3. The Terminal UI will pulse **Green** (Authorized) and automatically open your laptop webcam.
4. Center your face in the mirror—the AI will verify your identity and grant access!

---

## 🏗️ Technical Stack
* **Backend:** FastAPI, Python, Uvicorn
* **AI/Biometrics:** Face-Recognition (dlib / OpenCV)
* **Database:** SQLite
* **Frontend:** HTML5, CSS3, JavaScript (Webcam API)
* **IoT:** C++ (ESP8266 Arduino Core)



.\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0
 --port 8000
