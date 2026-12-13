"""Thresholds: YAML loading, validation, and PAD-key prohibition."""
import pytest
import yaml
from pathlib import Path

from src.core import thresholds as T
from src.core.thresholds import Thresholds, get_thresholds, reset_cache


YAML_PATH = Path("config/thresholds.yaml")


def _yaml_data():
    with YAML_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_yaml_values_loaded():
    reset_cache()
    t = get_thresholds()
    data = _yaml_data()
    assert t.face_similarity == float(data["face_similarity"])
    assert t.liveness == float(data["liveness"])
    assert t.ocr_confidence == float(data["ocr_confidence"])


def test_env_override_applied(monkeypatch):
    """Env override replaces a YAML value for any key in _ENV_OVERRIDES."""
    key, env_name = next(iter(T._ENV_OVERRIDES.items()))
    reset_cache()
    monkeypatch.setenv(env_name, "0.77")
    try:
        t = get_thresholds()
        assert getattr(t, key) == 0.77
    finally:
        reset_cache()


def test_missing_key_rejected():
    data = _yaml_data()
    del data["liveness"]
    with pytest.raises(ValueError, match="missing required"):
        Thresholds(data)


def test_non_numeric_rejected():
    data = _yaml_data()
    data["liveness"] = "not-a-number"
    with pytest.raises(ValueError, match="not numeric"):
        Thresholds(data)


def test_out_of_range_rejected():
    data = _yaml_data()
    data["liveness"] = 1.5
    with pytest.raises(ValueError, match="outside"):
        Thresholds(data)


@pytest.mark.parametrize("key", ["antispoofing", "antispoofing_reject", "antispoofing_accept"])
def test_pad_keys_are_forbidden_on_instance(key):
    t = Thresholds(_yaml_data())
    with pytest.raises(RuntimeError, match=key):
        _ = getattr(t, key)
