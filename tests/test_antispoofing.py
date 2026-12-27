"""Antispoofing tests.

PAD thresholds are owned by the PAD service and YAML, NOT by Thresholds.
Reading YAML directly here avoids the forbidden Thresholds.antispoofing_* API.
"""
import os
from pathlib import Path

import pytest
import yaml

from src.core.thresholds import reset_cache
from src.services.antispoofing_service import AntiSpoofingService, PADState


def _pad_thresholds():
    """Read PAD thresholds from YAML (not from Thresholds)."""
    path = Path(os.getenv("THRESHOLDS_PATH", "config/thresholds.yaml"))
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return float(data["antispoofing_reject"]), float(data["antispoofing_accept"])


def test_real_face_is_accepted_or_reviewed(antispoof_service, real_face_bytes):
    r = antispoof_service.check(real_face_bytes)
    assert r["decision"] in ("ACCEPT", "REVIEW", "FORCE_REVIEW"), f"face rejected: {r}"
    assert r["is_live"] is (r["decision"] == "ACCEPT" and r["model_trusted"])
    assert r["model_trusted"] is (r["state"] == PADState.VERIFIED.value and os.environ.get("MODEL_VERIFIED", "false").lower() == "true")
    assert 0.0 <= r["antispoofing_score"] <= 1.0


def test_corrupt_image_is_rejected_fail_closed(antispoof_service, corrupt_bytes):
    r = antispoof_service.check(corrupt_bytes)
    assert r["decision"] == "REJECT"
    assert r["is_live"] is False
    assert r["antispoofing_score"] == 0.0


def test_blank_image_is_rejected(antispoof_service, blank_image_bytes):
    r = antispoof_service.check(blank_image_bytes)
    assert r["decision"] == "REJECT"
    assert r["is_live"] is False


def test_custom_thresholds_are_used_not_module_constants(real_face_bytes):
    """Prevent regression of shadowing bug: custom thresholds must apply."""
    svc = AntiSpoofingService(threshold_reject=0.01, threshold_accept=0.999)
    r = svc.check(real_face_bytes)
    assert r["decision"] == "REVIEW", f"custom thresholds ignored: {r}"


def test_invalid_thresholds_raise():
    with pytest.raises((AssertionError, ValueError)):
        AntiSpoofingService(threshold_reject=0.8, threshold_accept=0.2)


def test_three_decision_bands_are_consistent(antispoof_service, real_face_bytes):
    reset_cache()
    reject_th, accept_th = _pad_thresholds()
    score = antispoof_service.check(real_face_bytes)["antispoofing_score"]
    if score < reject_th:
        expected = "REJECT"
    elif score >= accept_th:
        force_review = os.environ.get("FORCE_REVIEW", "true").lower() == "true"
        model_verified = os.environ.get("MODEL_VERIFIED", "false").lower() == "true"
        expected = "ACCEPT" if (model_verified and not force_review) else "FORCE_REVIEW"
    else:
        expected = "REVIEW"
    assert antispoof_service.check(real_face_bytes)["decision"] == expected
