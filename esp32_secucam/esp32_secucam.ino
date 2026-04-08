#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <SPI.h>
#include <MFRC522.h>

/*
 * VisionBot – NodeMCU V3 NFC Trigger
 * ---------------------------------
 * This code is for the NodeMCU V3 (ESP8266).
 * It scans NFC cards and tells the Python backend to activate 
 * the laptop camera for dual-authentication.
 */

// --- WIFI & SERVER CONFIG ---
const char* ssid = "hello";
const char* password = "12345678";
const char* PYTHON_SERVER = "http://10.124.86.62:8000";

// --- PIN CONNECTIONS (NodeMCU V3) ---
// SDA (SS)  -> D2 (GPIO 4)
// SCK       -> D5 (GPIO 14)
// MOSI      -> D7 (GPIO 13)
// MISO      -> D6 (GPIO 12)
// RST       -> D1 (GPIO 5)
#define SS_PIN 4  
#define RST_PIN 5 

MFRC522 mfrc522(SS_PIN, RST_PIN);

void setup() {
  Serial.begin(115200);
  SPI.begin();
  mfrc522.PCD_Init();
  
  Serial.println("\n[SYSTEM] Connecting to WiFi...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  
  Serial.println("\n[READY] NodeMCU V3 NFC Reader Online.");
  Serial.print("[IP] "); Serial.println(WiFi.localIP());
}

void loop() {
  // Check for new card
  if (!mfrc522.PICC_IsNewCardPresent() || !mfrc522.PICC_ReadCardSerial()) return;
  
  // Get UID
  String uid = "";
  for (byte i = 0; i < mfrc522.uid.size; i++) {
    uid += String(mfrc522.uid.uidByte[i] < 0x10 ? "0" : "");
    uid += String(mfrc522.uid.uidByte[i], HEX);
  }
  uid.toUpperCase();
  Serial.println("Card Detected: " + uid);

  // Trigger Backend
  WiFiClient client;
  HTTPClient http;
  
  if (http.begin(client, String(PYTHON_SERVER) + "/api/verify-rfid")) {
    http.addHeader("Content-Type", "application/x-www-form-urlencoded");
    int httpCode = http.POST("rfid_uid=" + uid);
    
    if (httpCode > 0) {
      Serial.println("[SUCCESS] Auth Phase 1 Triggered.");
    } else {
      Serial.println("[ERROR] Server connection failed: " + http.errorToString(httpCode));
    }
    http.end();
  }
  
  delay(3000); // 3 second cooldown
}
