"""USB camera inference, isolated from the sensor loop. JSON lines on stdout."""
import argparse
import base64
import json
import math
from pathlib import Path
import sys
import time
from urllib.request import urlopen

MODELS = {
    'A': ('hand_landmarker', 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'),
    'B': ('face_landmarker', 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'),
}


def emit(**data):
    print(json.dumps(data, allow_nan=False), flush=True)


def ratio(points, role, aspect=4/3):
    def gap(a, b):
        return math.hypot((points[a].x-points[b].x)*aspect, points[a].y-points[b].y)
    numerator, denominator = (gap(4, 8), gap(5, 17)) if role == 'A' else (gap(13, 14), gap(61, 291))
    if denominator < 0.015:
        return None
    return min(5.0, numerator/denominator)


def model_file(role, cache):
    name, url = MODELS[role]
    path = cache / (name+'.task')
    if not path.exists():
        emit(valid=False, status='Downloading recognition model. First start may take a minute.')
        cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.download')
        try:
            with urlopen(url, timeout=60) as source, tmp.open('wb') as target:
                while chunk := source.read(1024*1024):
                    target.write(chunk)
            if tmp.stat().st_size < 100000:
                raise RuntimeError('Recognition model download was incomplete')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return path


def run(args):
    emit(valid=False, status='Loading USB camera recognition…')
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    path = model_file(args.role, Path(args.cache))
    base = python.BaseOptions(model_asset_path=str(path))
    if args.role == 'A':
        detector = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=base, running_mode=vision.RunningMode.VIDEO, num_hands=1,
            min_hand_detection_confidence=0.45, min_tracking_confidence=0.45))
    else:
        detector = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=base, running_mode=vision.RunningMode.VIDEO, num_faces=1,
            min_face_detection_confidence=0.45, min_tracking_confidence=0.45))
    camera, smooth, preview, preview_at = None, None, None, 0
    try:
        while True:
            if camera is None:
                devices = [args.device] if args.device is not None else sorted(Path('/dev').glob('video*'), key=lambda p: int(p.name[5:]))
                for device in devices:
                    candidate = cv2.VideoCapture(str(device), cv2.CAP_V4L2)
                    candidate.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    candidate.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    candidate.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    ok, frame = candidate.read() if candidate.isOpened() else (False, None)
                    if ok:
                        camera = candidate
                        break
                    candidate.release()
                if camera is None:
                    emit(valid=False, status='USB camera unavailable. Check its cable and close other camera programs.')
                    time.sleep(2)
                    continue
            ok, frame = camera.read()
            if not ok:
                emit(valid=False, status='USB camera disconnected; reconnecting…')
                camera.release()
                camera, smooth = None, None
                time.sleep(1)
                continue
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), time.monotonic_ns()//1_000_000)
            landmarks = result.hand_landmarks if args.role == 'A' else result.face_landmarks
            value = ratio(landmarks[0], args.role, frame.shape[1]/frame.shape[0]) if landmarks else None
            smooth = (value if smooth is None else smooth*0.45+value*0.55) if value is not None else None
            if landmarks:
                for i in ([4, 8, 5, 17] if args.role == 'A' else [13, 14, 61, 291]):
                    point = landmarks[0][i]
                    cv2.circle(frame, (int(point.x*frame.shape[1]), int(point.y*frame.shape[0])), 4, (80, 230, 130), -1)
            now = time.monotonic()
            if now-preview_at >= 0.3:
                small = cv2.resize(frame, (240, 180))
                success, jpeg = cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 40])
                preview = base64.b64encode(jpeg).decode() if success else None
                preview_at = now
            emit(valid=smooth is not None, value=smooth, preview=preview,
                 status='Tracking' if smooth is not None else ('Show your whole hand, palm facing the camera.' if args.role == 'A' else 'Face the camera with your mouth clearly visible.'))
            time.sleep(0.06)
    finally:
        if camera is not None:
            camera.release()
        detector.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--role', choices=['A', 'B'], required=True)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--device')
    args = parser.parse_args()
    try:
        run(args)
    except Exception as exc:
        emit(valid=False, status=f'Camera setup failed: {exc}. Check camera dependencies and restart the sensor service.')
        sys.exit(1)
