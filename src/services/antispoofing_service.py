"""مكافحة الانتحال - MiniFASNet (ONNX) + سياسة قرار ثلاثية."""

import os
import pathlib
import urllib.request

import cv2
import numpy as np
import onnxruntime as ort

# -- Security policy: do not weaken without documented scientific validation --
FORCE_REVIEW = os.getenv("FORCE_REVIEW", "true").lower() == "true"
MODEL_VERIFIED = os.getenv("MODEL_VERIFIED", "false").lower() == "true"


try:
    from src.services import metrics as _metrics
except Exception:
    _metrics = None

MODEL_URLS = [
    "https://github.com/yakhyo/face-anti-spoofing/releases/download/weights/MiniFASNetV2.onnx",
]


# Portable model path: env var > Colab default > cwd fallback.
# This lets CI and local tests point to a model wherever it's convenient.
def _resolve_model_path() -> str:
    import os as _os

    env = _os.environ.get("MODEL_PATH")
    if env:
        return env
    colab = str(pathlib.Path(__file__).resolve().parents[2] / "models" / "MiniFASNetV2.onnx")
    if _os.path.isdir(_os.path.dirname(colab)):
        return colab
    return _os.path.abspath("MiniFASNetV2.onnx")


MODEL_PATH = _resolve_model_path()
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
YUNET_PATH = str(pathlib.Path(__file__).resolve().parents[2] / "models" / "face_detection_yunet_2023mar.onnx")
INPUT_SIZE = (80, 80)
SCALE = 2.7


# real_class_index is loaded from config/security.yaml (single source of truth).
# No hardcoded default: if the config is missing or malformed, we refuse to start.
def _load_real_class_index() -> int:
    import pathlib

    import yaml

    yaml_p = (pathlib.Path(__file__).resolve().parents[2] / "config" / "security.yaml")
    if not yaml_p.exists():
        raise RuntimeError(
            "security.yaml missing: cannot determine real_class_index; refusing to start"
        )
    cfg = yaml.safe_load(yaml_p.read_text(encoding="utf-8")) or {}
    idx = (cfg.get("antispoofing", {}).get("model", {}) or {}).get("real_class_index")
    if idx is None:
        raise RuntimeError("real_class_index missing in security.yaml; refusing to start")
    return int(idx)


# ── عتبات القرار (اضبطها حسب بياناتك) ──
# ما بينهما => مراجعة يدوية


def _download(url, path, min_bytes=1024):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and os.path.getsize(path) > min_bytes:
        return
    print("Downloading:", url)
    if not url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS URL: {url!r}")
    urllib.request.urlretrieve(url, path)  # nosec B310 - HTTPS-only, validated above
    print("OK:", path, os.path.getsize(path), "bytes")


def _load_antispoof_thresholds() -> tuple[float, float]:
    """Load the three-way policy thresholds without forbidden PAD accessors."""
    import yaml

    path = pathlib.Path(os.getenv("THRESHOLDS_PATH", "config/thresholds.yaml"))
    if not path.exists():
        raise FileNotFoundError(f"thresholds.yaml not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    overrides = {
        "antispoofing_reject": "AS_REJECT_THRESHOLD",
        "antispoofing_accept": "AS_ACCEPT_THRESHOLD",
    }
    for key, env_name in overrides.items():
        if key not in data:
            raise ValueError(f"thresholds.yaml: missing required key {key}")
        env_val = os.getenv(env_name)
        if env_val is not None:
            try:
                data[key] = float(env_val)
            except ValueError as exc:
                raise ValueError(f"{env_name}={env_val!r} is not numeric") from exc

    reject = float(data["antispoofing_reject"])
    accept = float(data["antispoofing_accept"])
    if not 0 < reject < accept < 1:
        raise ValueError(
            f"thresholds.yaml: expected 0 < antispoofing_reject ({reject}) "
            f"< antispoofing_accept ({accept}) < 1"
        )
    return reject, accept


def _softmax(x):
    e = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def _crop_face(img, bbox, scale=SCALE, out_size=INPUT_SIZE):
    x1, y1, x2, y2 = map(int, bbox)
    w, h = x2 - x1, y2 - y1
    if w <= 0 or h <= 0:
        raise ValueError("invalid bbox")
    cx, cy = x1 + w / 2, y1 + h / 2
    nw, nh = w * scale, h * scale
    nx1 = max(0, int(cx - nw / 2))
    ny1 = max(0, int(cy - nh / 2))
    nx2 = min(img.shape[1], int(cx + nw / 2))
    ny2 = min(img.shape[0], int(cy + nh / 2))
    face = img[ny1:ny2, nx1:nx2]
    if face.size == 0:
        raise ValueError("empty crop")
    return cv2.resize(face, out_size)


class YuNetDetector:
    name = "YuNet"

    def __init__(self):
        self.cascade = None
        if hasattr(cv2, "FaceDetectorYN_create"):
            try:
                _download(YUNET_URL, YUNET_PATH, 100_000)
                self.model = cv2.FaceDetectorYN_create(
                    YUNET_PATH,
                    "",
                    (320, 320),
                    score_threshold=0.6,
                    nms_threshold=0.3,
                    top_k=5000,
                )
                self.mode = "FaceDetectorYN"
            except Exception:
                self.model = None
                self.mode = self._haar_mode()
        else:
            self.model = None
            self.mode = self._haar_mode()

    def _haar_mode(self) -> str:
        if not hasattr(cv2, "CascadeClassifier") or not hasattr(cv2, "data"):
            return "unavailable"
        try:
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            self.cascade = cv2.CascadeClassifier(cascade_path)
            if not self.cascade.empty():
                return "haar"
        except Exception:
            pass
        self.cascade = None
        return "unavailable"

    def detect(self, img):
        h, w = img.shape[:2]
        if self.mode == "FaceDetectorYN":
            try:
                self.model.setInputSize((w, h))
                _, faces = self.model.detect(img)
                if faces is None:
                    return []
                return [(int(f[0]), int(f[1]), int(f[0] + f[2]), int(f[1] + f[3])) for f in faces]
            except Exception:
                # Fall back to Haar when YuNet cannot be executed by this
                # OpenCV build, rather than returning a false "no face".
                self.mode = self._haar_mode()
        if self.mode == "haar":
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            detected = self.cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(24, 24),
            )
            if len(detected):
                return [
                    (int(x), int(y), int(x + bw), int(y + bh))
                    for x, y, bw, bh in detected
                ]
        return []


def _verify_model_integrity(model_path: str) -> None:
    """يتحقق من SHA256 النموذج ضد القيمة في security.yaml.

    Fail-closed: if security.yaml is missing or sha256 is empty, refuse to load.
    """
    import hashlib
    import pathlib

    import yaml

    yaml_p = (pathlib.Path(__file__).resolve().parents[2] / "config" / "security.yaml")
    if not yaml_p.exists():
        raise RuntimeError(
            "security.yaml missing: cannot verify model integrity; refusing to load model"
        )
    try:
        cfg = yaml.safe_load(yaml_p.read_text(encoding="utf-8")) or {}
    except Exception as e:
        raise RuntimeError(f"security.yaml unreadable: {e}") from e

    expected = (cfg.get("antispoofing", {}).get("model", {}).get("sha256") or "").strip()
    if not expected:
        raise RuntimeError(
            "sha256 missing in security.yaml: cannot verify model integrity; refusing to load model"
        )

    h = hashlib.sha256()
    with open(model_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    actual = h.hexdigest()
    if actual != expected:
        raise RuntimeError(
            f"تلاعب بنموذج مكافحة الانتحال! متوقع: {expected[:16]}..., حصلنا: {actual[:16]}..."
        )


from enum import Enum


class PADState(str, Enum):
    VERIFIED = "VERIFIED"
    LOADED = "LOADED"
    HEURISTIC = "HEURISTIC"
    UNAVAILABLE = "UNAVAILABLE"


class AntiSpoofingService:
    def __init__(
        self, threshold_reject: float | None = None, threshold_accept: float | None = None
    ):
        # المصدر الوحيد: config/thresholds.yaml; PAD keys are forbidden on Thresholds.
        if threshold_reject is None or threshold_accept is None:
            loaded_reject, loaded_accept = _load_antispoof_thresholds()
            if threshold_reject is None:
                threshold_reject = loaded_reject
            if threshold_accept is None:
                threshold_accept = loaded_accept
        assert (
            0 < threshold_reject < threshold_accept < 1
        ), f"يجب أن يكون 0 < reject < accept < 1 (حصلنا {threshold_reject}, {threshold_accept})"
        self.threshold_reject = float(threshold_reject)
        self.threshold_accept = float(threshold_accept)
        _download(MODEL_URLS[0], MODEL_PATH, 100_000)
        _verify_model_integrity(MODEL_PATH)
        self.real_class_index = _load_real_class_index()
        self.session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
        if self.session is None:
            self.state = PADState.HEURISTIC
        elif MODEL_VERIFIED:
            self.state = PADState.VERIFIED
        else:
            self.state = PADState.LOADED
        self.input_name = self.session.get_inputs()[0].name
        self.detector = YuNetDetector()
        print(
            f"AntiSpoofingService ready | reject<{self.threshold_reject} "
            f"review<{self.threshold_accept} accept>={self.threshold_accept}"
        )

    def _decide(self, score: float) -> str:
        """يستخدم self.threshold_reject / self.threshold_accept (وليس ثوابت الوحدة)."""
        if score < self.threshold_reject:
            return "REJECT"
        if score >= self.threshold_accept:
            return "ACCEPT"
        return "REVIEW"

    def check(self, image_bytes: bytes) -> dict:
        return self.verify(image_bytes)

    def verify(self, image_bytes: bytes) -> dict:
        # ── فك الترميز ──
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return self._result(0.0, "REJECT", "decode failed", "YuNet")

        # ── اكتشاف الوجه ──
        try:
            faces = self.detector.detect(img)
        except Exception as e:
            return self._result(0.0, "REJECT", f"detector failed: {e}", self.detector.name)
        if not faces:
            return self._result(0.0, "REJECT", "no face", self.detector.name)

        # ── قصّ الوجه ──
        bbox = max(faces, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        try:
            face = _crop_face(img, bbox)
        except Exception as e:
            return self._result(0.0, "REJECT", f"crop failed: {e}", self.detector.name)

        face = face.astype(np.float32)  # BGR, [0,255]
        face = np.expand_dims(np.transpose(face, (2, 0, 1)), 0)

        # ── الاستدلال ──
        try:
            logits = self.session.run(None, {self.input_name: face})[0][0]
        except Exception as e:
            return self._result(0.0, "REJECT", f"inference failed: {e}", self.detector.name)

        probs = _softmax(logits)
        real_score = float(probs[self.real_class_index])
        decision = self._decide(real_score)

        # ── بناء النتيجة ──
        if decision == "ACCEPT":
            reason = "live"
        elif decision == "REVIEW":
            reason = f"borderline score ({real_score:.3f}) - manual review"
        else:
            reason = f"spoof (score={real_score:.3f})"

        return self._result(real_score, decision, reason, self.detector.name)

    def _result(self, score: float, decision: str, reason: str, detector: str) -> dict:
        # A loaded model is not necessarily a scientifically validated model.
        # Only an explicitly approved model may produce a trusted live signal.
        model_trusted = self.state == PADState.VERIFIED and MODEL_VERIFIED
        if decision == "ACCEPT" and (FORCE_REVIEW or not model_trusted):
            decision = "FORCE_REVIEW"
            reason = "model not approved for automated acceptance"
        is_live = decision == "ACCEPT" and model_trusted and not FORCE_REVIEW
        if _metrics:
            _metrics.record_antispoof_result(decision, score)
        return {
            "is_live": is_live,  # compatibility field; true only for trusted acceptance
            "decision": decision,
            "antispoofing_score": float(score),
            "state": self.state.value,
            "model_verified": bool(MODEL_VERIFIED),
            "model_trusted": bool(model_trusted),
            "reason": reason,
            "detector": detector,
        }


# ═══════════════════════════════════════════════════════════════════
# توافق خلفي: الكود القديم (verification_service.py) يستورد AntiSpoofing
# ═══════════════════════════════════════════════════════════════════
AntiSpoofing = AntiSpoofingService


# -- Safety net: enforce FORCE_REVIEW on AntiSpoofingService public methods --
def _install_antispoof_guard(cls):
    import functools

    for name in list(vars(cls).keys()):
        if name.startswith("_"):
            continue
        attr = getattr(cls, name)
        if not callable(attr):
            continue

        @functools.wraps(attr)
        def wrapper(self, *a, __orig=attr, **kw):
            r = __orig(self, *a, **kw)
            if (
                isinstance(r, dict)
                and r.get("decision") == "ACCEPT"
                and (FORCE_REVIEW or not MODEL_VERIFIED)
            ):
                r = {**r, "decision": "FORCE_REVIEW", "is_live": False, "model_trusted": False}
            return r

        setattr(cls, name, wrapper)


_install_antispoof_guard(AntiSpoofingService)
print("[guard] installed on AntiSpoofingService public methods")
