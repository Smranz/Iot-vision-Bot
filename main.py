"""
main.py – VisionBot Complete Dual-Authentication System
FastAPI application with:
  - Admin Panel (login, enroll persons with RFID + face, view logs)
  - Entry Terminal (NFC scan → face verification via ESP32 cam stream)
  - REST API for ESP32 integration
"""

import os
import json
import base64
import logging
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import (
    FastAPI, File, Form, UploadFile,
    WebSocket, WebSocketDisconnect,
    Request, HTTPException, Depends, Header
)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from face_service import face_service
import database

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
SECRET_KEY = os.getenv("SECRET_KEY", "visionbot-secret-key-change-in-production")

app = FastAPI(
    title="VisionBot – Dual Authentication Access Control",
    description="NFC Card + AI Face Recognition entry system.",
    version="2.0.0",
)

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# Static & template mounts
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.mount("/faces", StaticFiles(directory=str(BASE_DIR / "known_faces")), name="faces")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

@app.on_event("startup")
async def startup_event():
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    print("\n" + "═"*60)
    print("  🚀 VISIONBOT DUAL-AUTH SYSTEM IS LIVE!")
    print("  ────────────────────────────────────────────────────────────")
    print(f"  ➜ Access UI:  http://localhost:8000")
    print(f"  ➜ Network:    http://{local_ip}:8000")
    print("  ────────────────────────────────────────────────────────────")
    print("  Hardware must link to your Network IP address.")
    print("═"*60 + "\n")

_executor = ThreadPoolExecutor(max_workers=4)

# ESP32 camera URL – configurable via env
ESP32_STREAM_URL = os.getenv("ESP32_STREAM_URL", "http://192.168.1.100")

# Global state to capture unregistered RFIDs for the admin enrollment wizard
recent_unknown_rfid = {"uid": "", "timestamp": 0}
# Global state to capture VALID RFIDs for the Gate UI to auto-advance
recent_valid_rfid = {"uid": "", "timestamp": 0}

# ─── Helpers ───────────────────────────────────────────────────────────────────

def get_admin(request: Request):
    return request.session.get("admin")

def require_admin(request: Request):
    admin = get_admin(request)
    if not admin:
        raise HTTPException(status_code=401, detail="Login required")
    return admin


# ─── Admin Auth Routes ─────────────────────────────────────────────────────────

@app.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request):
    if get_admin(request):
        return RedirectResponse(url="/admin")
    return templates.TemplateResponse(request=request, name="admin_login.html")


@app.post("/admin/login")
async def admin_login(request: Request,
                      username_or_email: str = Form(...),
                      password: str = Form(...)):
    admin = database.authenticate_admin(username_or_email, password)
    if not admin:
        return JSONResponse({"success": False,
                             "message": "Invalid credentials."}, status_code=401)
    request.session["admin"] = {
        "id": admin["id"],
        "username": admin["username"],
        "email": admin["email"],
    }
    return JSONResponse({"success": True, "message": "Welcome back!"})


@app.post("/admin/signup")
async def admin_signup(username: str = Form(...),
                       email: str = Form(...),
                       password: str = Form(...)):
    ok, msg = database.create_admin(username, email, password)
    if not ok:
        return JSONResponse({"success": False, "message": msg}, status_code=400)
    return JSONResponse({"success": True, "message": msg})


@app.get("/admin/logout")
async def admin_logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/admin/login")


# ─── Admin Panel Routes ────────────────────────────────────────────────────────

@app.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    """Admin dashboard – manage persons and view entry logs."""
    admin = get_admin(request)
    if not admin:
        return RedirectResponse(url="/admin/login")

    persons = database.get_all_persons()
    logs = database.get_entry_logs(limit=50)
    return templates.TemplateResponse(request=request, name="admin_dashboard.html", context={
        "admin": admin,
        "persons": persons,
        "logs": logs,
        "persons_count": len(persons),
        "esp32_url": ESP32_STREAM_URL,
    })


@app.post("/admin/enroll")
async def admin_enroll_person(request: Request,
                               name: str = Form(...),
                               rfid_uid: str = Form(...),
                               file: UploadFile = File(...)):
    """
    Admin enrolls a new person by providing their full name,
    NFC card UID, and a clear face photo.
    """
    require_admin(request)

    if not name.strip():
        raise HTTPException(400, "Name cannot be empty.")
    if not rfid_uid.strip():
        raise HTTPException(400, "RFID UID cannot be empty.")

    image_bytes = await file.read()
    loop = asyncio.get_event_loop()

    # Enroll face into AI system
    ok, msg = await loop.run_in_executor(
        _executor, face_service.enroll_face, name.strip(), image_bytes
    )
    if not ok:
        return JSONResponse({"success": False, "message": msg}, status_code=422)

    # Save person record to DB
    safe = name.strip().replace(" ", "_").lower()
    face_path = f"known_faces/{safe}.jpg"
    ok2, msg2 = database.enroll_person(name.strip(), rfid_uid.strip(), face_path)
    if not ok2:
        # Roll back face enrollment if DB save failed
        face_service.delete_face(name.strip())
        return JSONResponse({"success": False, "message": msg2}, status_code=400)

    return JSONResponse({"success": True,
                         "message": f"'{name}' enrolled successfully."})


@app.delete("/admin/person/{person_id}")
async def admin_delete_person(person_id: int, request: Request):
    """Delete an enrolled person (removes face + DB record)."""
    require_admin(request)

    persons = database.get_all_persons()
    person = next((p for p in persons if p["id"] == person_id), None)
    if not person:
        raise HTTPException(404, "Person not found.")

    face_service.delete_face(person["name"])
    database.delete_person(person_id)
    return JSONResponse({"success": True, "message": "Person removed."})


@app.get("/admin/persons")
async def list_persons(request: Request):
    """Return all enrolled persons as JSON."""
    require_admin(request)
    return {"persons": database.get_all_persons()}


@app.get("/admin/logs")
async def get_logs(request: Request, limit: int = 100):
    """Return recent entry logs as JSON."""
    require_admin(request)
    return {"logs": database.get_entry_logs(limit=limit)}


@app.get("/admin/poll-rfid")
async def admin_poll_rfid(request: Request):
    """Admin endpoint to listen for a card scan during enrollment."""
    require_admin(request)
    # Only return the UID if it was scanned in the last 30 seconds
    if time.time() - recent_unknown_rfid["timestamp"] < 30:
        return {"success": True, "rfid_uid": recent_unknown_rfid["uid"]}
    return {"success": False}


# ─── Entry Terminal Routes ─────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def entry_terminal(request: Request):
    """The main physical entry terminal interface."""
    return templates.TemplateResponse(request=request, name="entry_terminal.html", context={
        "esp32_url": ESP32_STREAM_URL,
    })


# ─── Core Dual-Auth API ────────────────────────────────────────────────────────

@app.post("/api/verify-rfid")
async def verify_rfid(rfid_uid: str = Form(...)):
    """
    Step 1 of dual-auth:
    Check if the scanned NFC card UID belongs to a registered person.
    Returns person info if found, 404 if not.
    """
    person = database.get_person_by_rfid(rfid_uid.strip())
    if not person:
        # Log the unknown RFID attempt
        database.log_entry(
            rfid_uid=rfid_uid.strip(),
            name=None, person_id=None,
            face_matched=False, confidence=0.0,
            status="DENIED – Unknown RFID"
        )
        
        # Save it globally so the Admin Enrollment page can instantly grab it
        recent_unknown_rfid["uid"] = rfid_uid.strip()
        recent_unknown_rfid["timestamp"] = time.time()
        
        return JSONResponse(
            {"success": False, "message": "Unknown NFC card. Access denied."},
            status_code=404
        )
    # Valid person found! Store it so the Gate UI can instantly react
    database.log_entry(
        rfid_uid=rfid_uid.strip(),
        name=person["name"], person_id=person["id"],
        face_matched=False, confidence=0.0,
        status="GRANTED – Hardware Stage"
    )

    recent_valid_rfid["uid"] = rfid_uid.strip()
    recent_valid_rfid["timestamp"] = time.time()

    return JSONResponse({
        "success": True,
        "person": {
            "id": person["id"],
            "name": person["name"],
            "rfid_uid": person["rfid_uid"],
        }
    })

@app.get("/api/poll-latest-scan")
async def poll_latest_scan():
    """Entry terminal UI polls this to react to ALL real-time scans (Valid & Invalid)."""
    now = time.time()
    valid_diff = now - recent_valid_rfid["timestamp"]
    invalid_diff = now - recent_unknown_rfid["timestamp"]

    # Check if a VALID scan happened recently
    if valid_diff < 5 and valid_diff <= invalid_diff:
        recent_valid_rfid["timestamp"] = 0  # Clear it
        person = database.get_person_by_rfid(recent_valid_rfid["uid"])
        if person:
            return {"scanned": True, "success": True, "person": {
                "id": person["id"], "name": person["name"], "rfid_uid": person["rfid_uid"]
            }}
            
    # Check if an INVALID scan happened recently
    elif invalid_diff < 5:
        recent_unknown_rfid["timestamp"] = 0  # Clear it
        return {"scanned": True, "success": False, "uid": recent_unknown_rfid["uid"]}

    return {"scanned": False}


@app.post("/api/verify-face")
async def verify_face(person_name: str = Form(...),
                      rfid_uid: str = Form(...),
                      frame: str = Form(...)):
    """
    Step 2 of dual-auth:
    Receive a base64 from the browser. 
    AI verifies if it matches the person.
    """
    # Find person by name or ID (browser might send name)
    # For now search by name as the terminal does
    person = database.get_person_by_name(person_name)
    if not person:
        return JSONResponse({"success": False, "message": "User not found."}, status_code=404)

    image_rgb = face_service.decode_base64_frame(frame)
    if image_rgb is None:
         return JSONResponse({"success": False, "message": "Decode fail"}, status_code=400)

    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(
        _executor, face_service.detect_and_recognize, image_rgb
    )
    
    matched = False
    confidence = 0.0
    detected_name = "Unknown"
    
    if results:
        best = results[0]
        detected_name = best["name"]
        confidence = best["confidence"]
        if detected_name.strip().lower() == person["name"].strip().lower():
            matched = True

    if matched:
        status = "GRANTED"
        message = f"Welcome, {person['name']}! Access granted."
    else:
        status = "DENIED"
        message = "Face mismatch."

    # Log only on Success or final attempt to avoid log spamming
    if matched:
        database.log_entry(
            rfid_uid=person["rfid_uid"],
            name=person["name"],
            person_id=person["id"],
            face_matched=matched,
            confidence=confidence,
            status=status
        )

    return JSONResponse({
        "success": matched,
        "message": message,
        "person_name": person["name"],
        "confidence": round(confidence * 100, 1),
    })


@app.websocket("/ws/live-verify")
async def live_verify_ws(websocket: WebSocket):
    """
    WebSocket for continuous live-frame recognition during the face scan phase.
    The browser sends base64 frames from the ESP32 stream; we send back detections.
    """
    await websocket.accept()
    logger.info("Live-verification WebSocket connected.")
    loop = asyncio.get_event_loop()
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)

            b64_frame = payload.get("frame", "")
            expected_name = payload.get("expected_name", "")

            image_rgb = face_service.decode_base64_frame(b64_frame)
            if image_rgb is None:
                await websocket.send_text(json.dumps({"error": "Invalid frame"}))
                continue

            raw_results = await loop.run_in_executor(
                _executor, face_service.detect_and_recognize, image_rgb
            )

            # Check if the expected person is detected
            matched = False
            confidence = 0.0
            detected = "Unknown"
            if raw_results:
                best = raw_results[0]
                detected = best["name"]
                confidence = best["confidence"]
                if expected_name and detected.lower() == expected_name.strip().lower():
                    matched = True

            annotated = face_service.annotate_image(image_rgb, raw_results)

            await websocket.send_text(json.dumps({
                "matched": matched,
                "detected_name": detected,
                "confidence": round(confidence * 100, 1),
                "faces_count": len(raw_results),
                "annotated_image": annotated,
            }))

    except WebSocketDisconnect:
        logger.info("Live-verification WebSocket disconnected.")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_text(json.dumps({"error": str(e)}))
        except Exception:
            pass


@app.post("/api/esp32/direct-verify")
async def esp32_direct_verify(request: Request, x_rfid_uid: str = Header(None)):
    """
    Direct hardware-to-cloud endpoint for ESP32.
    Receives raw JPEG in body and RFID UID in Header.
    """
    if not x_rfid_uid:
        return JSONResponse({"success": False, "message": "Missing RFID Header"}, status_code=400)
    
    rfid_uid = x_rfid_uid.strip().upper()
    image_bytes = await request.body()
    
    # 1. Identify person from RFID
    person = database.get_person_by_rfid(rfid_uid)
    if not person:
        return JSONResponse({"success": False, "message": "Unknown Card"}, status_code=404)

    # 2. AI Face Recognition
    image_rgb = face_service.decode_image(image_bytes)
    if image_rgb is None:
        return JSONResponse({"success": False, "message": "Image Decode Failed"}, status_code=400)
    
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(_executor, face_service.detect_and_recognize, image_rgb)
    
    matched = False
    confidence = 0.0
    detected = "Unknown"
    
    if results:
        best = results[0]
        if best.get("is_quality_face", False):
            detected = best["name"]
            confidence = best["confidence"]
            if detected.lower() == person["name"].strip().lower():
                matched = True

    # 3. Log and Update State (So website sees it)
    status = "GRANTED" if matched else "DENIED"
    database.log_entry(
        rfid_uid=rfid_uid,
        name=person["name"],
        person_id=person["id"],
        face_matched=matched,
        confidence=confidence,
        status=status
    )
    
    # Update global state so polling frontend reacts
    global recent_valid_rfid
    recent_valid_rfid = {"uid": rfid_uid, "timestamp": time.time(), "auto_authorized": matched}
    
    return JSONResponse({
        "success": matched,
        "detected": detected,
        "confidence": confidence
    })

# ─── Dev Run ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
