from types import SimpleNamespace

from src.services.verification_service import VerificationEngine, VerificationStatus


class FakeOCR:
    def extract(self, _image):
        return {"fields": {"document_number": "DEMO-001"}, "confidence": 0.99}


class FakeFace:
    def verify(self, _document, _selfie):
        return {"similarity": 0.99}


class FakeLiveness:
    def check(self, _selfie):
        return {"score": 0.99}


class FakeRisk:
    def compute(self, _scores):
        return SimpleNamespace(score=0.01)


def _engine(pad_result):
    engine = VerificationEngine.__new__(VerificationEngine)
    engine.ocr = FakeOCR()
    engine.antispoof = SimpleNamespace(check=lambda _image: pad_result)
    engine.face = FakeFace()
    engine.liveness = FakeLiveness()
    engine.risk_engine = FakeRisk()
    engine.ft = 0.56
    engine.lt = 0.70
    engine.ast = 0.50
    engine.band = 0.10
    engine._fin = lambda status, *args, **kwargs: status
    return engine


def test_unapproved_pad_model_never_produces_verified():
    engine = _engine(
        {
            "decision": "FORCE_REVIEW",
            "state": "LOADED",
            "model_verified": False,
            "model_trusted": False,
            "is_live": False,
            "antispoofing_score": 0.999,
        }
    )
    assert engine.verify(b"document", b"selfie") == VerificationStatus.MANUAL_REVIEW


def test_pad_runtime_failure_routes_to_manual_review_not_false_fraud():
    engine = _engine({})
    engine.antispoof = SimpleNamespace(check=lambda _image: (_ for _ in ()).throw(RuntimeError()))
    assert engine.verify(b"document", b"selfie") == VerificationStatus.MANUAL_REVIEW


def test_trusted_pad_spoof_decision_is_rejected():
    engine = _engine(
        {
            "decision": "REJECT",
            "state": "VERIFIED",
            "model_verified": True,
            "model_trusted": True,
            "is_live": False,
            "antispoofing_score": 0.10,
        }
    )
    assert engine.verify(b"document", b"selfie") == VerificationStatus.REJECTED


def test_only_trusted_pad_acceptance_can_reach_verified():
    engine = _engine(
        {
            "decision": "ACCEPT",
            "state": "VERIFIED",
            "model_verified": True,
            "model_trusted": True,
            "is_live": True,
            "antispoofing_score": 0.99,
        }
    )
    assert engine.verify(b"document", b"selfie") == VerificationStatus.VERIFIED
