"""
face_service.py – Core face detection & recognition logic for VisionBot.
Taken from teammate's work and extended for dual-authentication use-case.
Uses the `face_recognition` library (dlib) + OpenCV for image processing.
"""

import os
import io
import cv2
import numpy as np
import face_recognition
import base64
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from PIL import Image as PILImage

logger = logging.getLogger(__name__)

KNOWN_FACES_DIR = Path(__file__).parent / "known_faces"
TOLERANCE = 0.60           # Balanced tolerance for hardware cameras and busy backgrounds
SCALE_FACTOR = 1.0         # 1:1 scale for QVGA accuracy
FRAME_THICKNESS = 2
FONT = cv2.FONT_HERSHEY_DUPLEX


class FaceService:
    def __init__(self):
        self.known_encodings: List[np.ndarray] = []
        self.known_names: List[str] = []
        self.known_faces_dir: Path = KNOWN_FACES_DIR
        KNOWN_FACES_DIR.mkdir(parents=True, exist_ok=True)
        self.load_known_faces()

    # ------------------------------------------------------------------
    # Enrollment / Known Faces
    # ------------------------------------------------------------------

    def load_known_faces(self) -> None:
        """Scan the known_faces/ directory and build face encodings."""
        self.known_encodings = []
        self.known_names = []

        for img_path in KNOWN_FACES_DIR.iterdir():
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            name = img_path.stem.replace("_", " ").title()
            image = face_recognition.load_image_file(str(img_path))
            encodings = face_recognition.face_encodings(image)
            if encodings:
                self.known_encodings.append(encodings[0])
                self.known_names.append(name)
                logger.info(f"Loaded face: {name}")
            else:
                logger.warning(f"No face found in enrolled image: {img_path.name}")

        logger.info(f"Total known faces loaded: {len(self.known_names)}")

    def enroll_face(self, name: str, image_bytes: bytes) -> Tuple[bool, str]:
        """
        Save a new face image and reload encodings.
        Returns (success, message).
        """
        safe_name = name.strip().replace(" ", "_").lower()
        save_path = KNOWN_FACES_DIR / f"{safe_name}.jpg"

        image_rgb = self._pil_to_rgb8(image_bytes)
        if image_rgb is None:
            return False, "Could not decode image."

        encodings = face_recognition.face_encodings(image_rgb)
        if not encodings:
            return False, "No face detected in the enrollment image. Please use a clear, front-facing photo."

        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(save_path), image_bgr)
        logger.info(f"Enrolled new face: {name} → {save_path}")
        self.load_known_faces()
        return True, f"Successfully enrolled '{name}'."

    def delete_face(self, name: str) -> bool:
        """Remove an enrolled face image by name."""
        safe_name = name.strip().replace(" ", "_").lower()
        for ext in [".jpg", ".jpeg", ".png"]:
            path = self.known_faces_dir / f"{safe_name}{ext}"
            if path.exists():
                path.unlink()
                self.load_known_faces()
                return True
        return False

    # ------------------------------------------------------------------
    # NEW: Verify a specific person (for dual-auth)
    # ------------------------------------------------------------------

    def verify_person(self, person_name: str, image_bytes: bytes) -> Tuple[bool, float, str]:
        """
        Given a person's enrolled name and a live image,
        check if the face in the image belongs specifically to that person.

        Returns: (matched: bool, confidence: float, detected_name: str)
        """
        image_rgb = self._pil_to_rgb8(image_bytes)
        if image_rgb is None:
            return False, 0.0, "Unknown"

        results = self.detect_and_recognize(image_rgb)

        if not results:
            return False, 0.0, "No face detected"

        # Take the best detection (first one, highest confidence)
        best = results[0]
        detected_name = best["name"]
        confidence = best["confidence"]

        # Normalize names for comparison
        expected = person_name.strip().lower()
        detected = detected_name.strip().lower()

        matched = (detected != "unknown") and (detected == expected)
        return matched, confidence, detected_name

    # ------------------------------------------------------------------
    # Detection & Recognition
    # ------------------------------------------------------------------

    def decode_image(self, image_bytes: bytes) -> Optional[np.ndarray]:
        """Decode raw image bytes → contiguous uint8 RGB (safe for face_recognition)."""
        return self._pil_to_rgb8(image_bytes)

    @staticmethod
    def _pil_to_rgb8(image_bytes: bytes) -> Optional[np.ndarray]:
        """
        Use PIL to decode image bytes to a contiguous uint8 RGB numpy array.
        PIL handles ALL formats: JPEG, PNG, WEBP, RGBA, grayscale — converts cleanly.
        """
        try:
            pil_img = PILImage.open(io.BytesIO(image_bytes)).convert('RGB')
            arr = np.array(pil_img, dtype=np.uint8)
            return np.ascontiguousarray(arr)
        except Exception as e:
            logger.error(f"PIL decode error: {e}")
            return None

    def decode_base64_frame(self, b64_data: str) -> Optional[np.ndarray]:
        """Decode a base64-encoded JPEG frame from the browser to RGB array."""
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        image_bytes = base64.b64decode(b64_data)
        return self.decode_image(image_bytes)

    def detect_and_recognize(self, image_rgb: np.ndarray) -> List[Dict]:
        """
        Run face detection + recognition on an RGB image.
        Returns a list of dicts: {name, confidence, top, right, bottom, left}
        """
        h, w = image_rgb.shape[:2]

        small = cv2.resize(
            image_rgb,
            (int(w * SCALE_FACTOR), int(h * SCALE_FACTOR)),
        )

        # Upsample once (1) to find smaller faces further from the camera
        face_locations = face_recognition.face_locations(small, number_of_times_to_upsample=1, model="hog")
        if not face_locations:
            return []

        face_encodings = face_recognition.face_encodings(small, face_locations)

        results = []
        for (top, right, bottom, left), encoding in zip(face_locations, face_encodings):
            top = int(top / SCALE_FACTOR)
            right = int(right / SCALE_FACTOR)
            bottom = int(bottom / SCALE_FACTOR)
            left = int(left / SCALE_FACTOR)

            name = "Unknown"
            confidence = 0.0

            if self.known_encodings:
                distances = face_recognition.face_distance(self.known_encodings, encoding)
                best_idx = int(np.argmin(distances))
                best_dist = float(distances[best_idx])

                if best_dist <= TOLERANCE:
                    name = self.known_names[best_idx]
                    confidence = round(max(0.0, 1.0 - best_dist), 3)

            results.append({
                "name": name,
                "confidence": confidence,
                "top": top, "right": right, "bottom": bottom, "left": left,
            })

        return results

    def annotate_image(self, image_rgb: np.ndarray, results: List[Dict]) -> str:
        """
        Draw bounding boxes + labels on the image.
        Returns a base64-encoded JPEG string.
        """
        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)

        for r in results:
            top, right, bottom, left = r["top"], r["right"], r["bottom"], r["left"]
            name = r["name"]
            conf = r["confidence"]

            color = (0, 220, 100) if name != "Unknown" else (30, 130, 255)

            cv2.rectangle(image_bgr, (left, top), (right, bottom), color, FRAME_THICKNESS)

            label = f"{name} ({conf:.0%})" if name != "Unknown" else "Unknown"
            (tw, th), _ = cv2.getTextSize(label, FONT, 0.6, 1)
            cv2.rectangle(image_bgr, (left, bottom - th - 10),
                          (left + tw + 6, bottom), color, cv2.FILLED)
            cv2.putText(image_bgr, label, (left + 3, bottom - 6),
                        FONT, 0.6, (255, 255, 255), 1)

        _, buffer = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return base64.b64encode(buffer).decode("utf-8")


# Singleton instance
face_service = FaceService()
