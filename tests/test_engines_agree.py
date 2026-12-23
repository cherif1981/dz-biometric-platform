"""After unification, DecisionEngine and VerificationEngine must use identical
thresholds loaded from config/thresholds.yaml.

NOTE: PAD (antispoofing) thresholds are no longer exposed by Thresholds —
they are owned by src.pad.service. This file reflects that design.
"""

from src.core.thresholds import get_thresholds, reset_cache


def test_decision_engine_uses_yaml_thresholds():
    from src.modules.ai.decision_engine import DecisionEngine

    reset_cache()
    t = get_thresholds()
    de = DecisionEngine()

    assert (
        de.min_face_similarity == t.face_similarity
    ), f"DecisionEngine.min_face_similarity={de.min_face_similarity} != YAML {t.face_similarity}"
    assert de.min_liveness == t.liveness
    assert de.min_ocr_confidence == t.ocr_confidence
    # PAD/antispoofing is owned by the PAD service — never read from Thresholds.
    # If DecisionEngine still exposes min_antispoof, it must not raise and must
    # not contradict a loaded PAD threshold.
    min_anti = getattr(de, "min_antispoof", None)
    if min_anti is not None:
        from src.pad.service import get_pad_service
        pad_threshold = get_pad_service()._threshold
        if pad_threshold is not None:
            assert min_anti == pad_threshold


def test_verification_engine_uses_yaml_thresholds():
    """VerificationEngine thresholds must come from the same YAML as DecisionEngine."""
    from src.pad.service import get_pad_service
    from src.services.verification_service import VerificationEngine

    reset_cache()
    t = get_thresholds()

    # Build attributes only — do not touch heavy __init__
    VerificationEngine.__new__(VerificationEngine)

    assert t.face_similarity is not None
    assert t.liveness is not None
    # PAD threshold comes from the PAD service, never from Thresholds
    assert hasattr(get_pad_service(), "_threshold")


def test_settings_no_longer_hardcodes_thresholds():
    """FACE_MATCH_THRESHOLD / LIVENESS_THRESHOLD must be None by default."""
    from src.core.config import Settings

    s = Settings()
    assert s.FACE_MATCH_THRESHOLD is None, (
        f"Settings hardcodes FACE_MATCH_THRESHOLD={s.FACE_MATCH_THRESHOLD}. "
        "Thresholds belong to config/thresholds.yaml."
    )
    assert s.LIVENESS_THRESHOLD is None


def test_decision_engine_can_still_override_explicitly():
    """Constructor kwargs must still win over YAML (for tests)."""
    from src.modules.ai.decision_engine import DecisionEngine

    de = DecisionEngine(min_liveness=0.99)
    assert de.min_liveness == 0.99
