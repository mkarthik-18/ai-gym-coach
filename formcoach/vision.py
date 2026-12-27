"""Lazy local MediaPipe Pose Landmarker with no retained camera frames."""
from pathlib import Path
import importlib.util
import os
import base64
import binascii
import io
import time
from PIL import Image, ImageOps, UnidentifiedImageError
from .exercises import Landmark

ROOT=Path(__file__).resolve().parent.parent
MAX_FRAME_BYTES=500_000
MAX_ENCODED=4*((MAX_FRAME_BYTES+2)//3)

class VisionUnavailable(RuntimeError):
    pass

class InvalidFrame(ValueError):
    pass

def model_path():
    return Path(os.getenv("FORMCOACH_MODEL",str(ROOT/"models"/"pose_landmarker_full.task")))

def model_status():
    packages=all(importlib.util.find_spec(x) is not None for x in ("mediapipe","numpy"))
    present=model_path().is_file()
    return {"dependencies":packages,"model_present":present,"configured":packages and present,
            "message":"Model files present; camera mode validates them on first use." if packages and present else "Install pose dependencies and download the official model."}

def decode_frame(encoded):
    if not isinstance(encoded,str) or len(encoded)>MAX_ENCODED:
        raise InvalidFrame("Frame exceeds 500 KB.")
    try:
        b=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error) as e:
        raise InvalidFrame("Invalid camera frame.") from e
    if not b or len(b)>MAX_FRAME_BYTES:
        raise InvalidFrame("Frame must be nonempty and below 500 KB.")
    try:
        with Image.open(io.BytesIO(b)) as image:
            if image.format not in {"JPEG","PNG"} or image.width*image.height>1_000_000:
                raise InvalidFrame("Use a camera JPEG/PNG frame below 1 megapixel.")
            if getattr(image,"is_animated",False):
                raise InvalidFrame("Video frames must be still images.")
            return ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as e:
        raise InvalidFrame("Could not read the camera image.") from e

class PoseVision:
    def __init__(self):
        self.landmarker=None
        self._last_timestamp=-1
        self._base=time.monotonic()

    def _initialize(self):
        if not model_status()["configured"]:
            raise VisionUnavailable("Install requirements-pose.txt and the official Pose Landmarker model; demo mode is available.")
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            options=vision.PoseLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(model_path())),
                running_mode=vision.RunningMode.VIDEO,
                num_poses=1,min_pose_detection_confidence=.6,min_pose_presence_confidence=.6,min_tracking_confidence=.6,
                output_segmentation_masks=False,
            )
            self.landmarker=vision.PoseLandmarker.create_from_options(options)
        except Exception as e:
            raise VisionUnavailable("Unable to initialize MediaPipe with the local model. Check setup and model compatibility.") from e

    def detect(self,image):
        if self.landmarker is None:self._initialize()
        import numpy as np
        import mediapipe as mp
        frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(np.asarray(image,dtype=np.uint8)))
        timestamp=max(self._last_timestamp+1,int((time.monotonic()-self._base)*1000))
        self._last_timestamp=timestamp
        result=self.landmarker.detect_for_video(frame,timestamp)
        if not result.pose_landmarks:
            return None
        return [Landmark(float(p.x),float(p.y),float(p.visibility or 0)) for p in result.pose_landmarks[0]]

    def close(self):
        if self.landmarker is not None:
            try:self.landmarker.close()
            finally:self.landmarker=None
