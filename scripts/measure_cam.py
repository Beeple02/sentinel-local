"""Mesure le FPS brut de la webcam selon backend / format / résolution.
Ferme Sentinel avant de lancer. Allume bien la pièce : en basse lumière beaucoup de webcams
réduisent leur cadence (auto-exposition)."""

import time

import cv2

CASES = [
    ("MSMF  defaut", cv2.CAP_MSMF, None, 0, 0),
    ("MSMF  MJPG 640x480", cv2.CAP_MSMF, "MJPG", 640, 480),
    ("DSHOW defaut", cv2.CAP_DSHOW, None, 0, 0),
    ("DSHOW MJPG 640x480", cv2.CAP_DSHOW, "MJPG", 640, 480),
    ("DSHOW MJPG 1280x720", cv2.CAP_DSHOW, "MJPG", 1280, 720),
]

for label, backend, fourcc, w, h in CASES:
    cap = cv2.VideoCapture(0, backend)
    if fourcc:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc))
    if w:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
    ok, frame = cap.read()
    if not ok:
        print(f"{label:22s} ouverture impossible")
        cap.release()
        continue
    count, start = 0, time.perf_counter()
    while time.perf_counter() - start < 3:
        count += bool(cap.read()[0])
    fps = count / (time.perf_counter() - start)
    print(f"{label:22s} {fps:5.1f} fps   image {frame.shape[1]}x{frame.shape[0]}")
    cap.release()
