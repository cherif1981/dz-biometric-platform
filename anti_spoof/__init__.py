"""Anti-spoofing module — FORCE_REVIEW policy. See SECURITY.md."""

from .decision import Decision, ModelStatus, decide
from .preprocess import liveness_from_output, preprocess
