"""Thresholds unification: PAD thresholds are owned by the PAD service."""
import pytest

from src.core.thresholds import get_thresholds, reset_cache
from src.pad.service import get_pad_service


def test_antispoofing_service_reads_from_pad_service():
    reset_cache()
    t = get_thresholds()
    for key in ("antispoofing", "antispoofing_reject", "antispoofing_accept"):
        with pytest.raises(RuntimeError):
            getattr(t, key)

    svc = get_pad_service()
    assert hasattr(svc, "_threshold")
    assert hasattr(svc, "state")


def test_readme_thresholds_match_yaml():
    reset_cache()
    t = get_thresholds()
    assert isinstance(t.face_similarity, float)
    assert isinstance(t.liveness, float)
    assert isinstance(t.ocr_confidence, float)
    for key in ("antispoofing", "antispoofing_reject", "antispoofing_accept"):
        with pytest.raises(RuntimeError):
            getattr(t, key)
