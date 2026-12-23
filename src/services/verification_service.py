import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from loguru import logger

# === AI Risk Engine : import déplacé dans __init__ (lazy loading) ===
# L'import en haut du fichier chargeait cv2 via src.modules.ai,
# ce qui faisait échouer la collecte pytest si opencv n'était pas installé.
# from src.modules.ai import RiskEngine, DecisionEngine, DocumentAI, BiometricAI, ReportBuilder


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class AuditUnavailableError(RuntimeError):
    """Raised when the audit DB cannot persist a decision.

    Per SECURITY.md: no decision may be issued without a durable audit record.
    """

    pass


@dataclass
class VerificationResult:
    status: VerificationStatus
    confidence: float
    face_similarity: Optional[float] = None
    liveness_score: Optional[float] = None
    antispoof_score: Optional[float] = None
    ocr_fields: Dict[str, Any] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)
    scores: Dict[str, float] = field(default_factory=dict)
    audit_id: Optional[int] = None
    ai_report: Optional[Dict[str, Any]] = None


class VerificationEngine:
    def __init__(self, ft=None, lt=None, ast=None):
        # === Imports lourds déplacés ici (lazy loading) ===
        from src.core.thresholds import get_thresholds
        from src.modules.ai import (
            BiometricAI,
            DecisionEngine,
            DocumentAI,
            ReportBuilder,
            RiskEngine,
        )
        from src.services.antispoofing_service import AntiSpoofing
        from src.services.audit_db import AuditDB
        from src.services.face_service import FaceVerificationService as FaceService
        from src.services.liveness_service import LivenessService
        from src.services.ocr_service import OCRService

        # === end ===

        _t = get_thresholds()
        ft = ft if ft is not None else _t.face_similarity
        lt = lt if lt is not None else _t.liveness
        ast = ast if ast is not None else _t.antispoofing

        self.face = FaceService.get()
        self.ocr = OCRService()
        self.document_ai = DocumentAI(ocr_service=self.ocr)
        self.biometric_ai = BiometricAI(face_app=getattr(self, "face", None))
        self.report_builder = ReportBuilder()
        self.risk_engine = RiskEngine()
        self.decision_engine = DecisionEngine()
        self.liveness = LivenessService()
        self.antispoof = _make_antispoof(ast)
        self.db = AuditDB()
        self.ft, self.lt, self.ast, self.band = ft, lt, ast, 0.10

    def verify(self, id_bytes, selfie_bytes, expected=None, client_ip=None):
        reasons, scores, ocr_fields = [], {}, {}
        fs = ls = asc = None

        try:
            o = self.ocr.extract(id_bytes)
            ocr_fields = o.get("fields", {})
            scores["ocr_confidence"] = float(o.get("confidence", 0))
            if not ocr_fields:
                reasons.append("OCR_FAILED")
        except Exception as e:
            return self._fin(
                VerificationStatus.REJECTED,
                0,
                None,
                None,
                None,
                {},
                [f"OCR_ERROR:{e}"],
                {},
                client_ip,
            )

        pad_needs_review = False
        try:
            ar = self.antispoof.check(selfie_bytes)
            # The PAD service publishes antispoofing_score and an explicit trust state.
            # Do not infer trust from a numeric score or a legacy boolean field.
            asc = float(ar.get("antispoofing_score", ar.get("score", 0.0)))
            scores["antispoof"] = asc
            pad_model_trusted = (
                ar.get("state") == "VERIFIED" and ar.get("model_verified") is True
            )
            if not pad_model_trusted:
                pad_needs_review = True
                reasons.append("PAD_MODEL_NOT_APPROVED")
            elif ar.get("decision") == "REJECT":
                reasons.append(f"SPOOF:{asc:.3f}")
            elif ar.get("decision") != "ACCEPT" or ar.get("is_live") is not True:
                pad_needs_review = True
                reasons.append(f"PAD_REVIEW:{ar.get('decision', 'UNKNOWN')}")
        except Exception:
            # Model/runtime failure is not evidence that the person is an impostor.
            # It must never turn into an automated acceptance or a false fraud claim.
            pad_needs_review = True
            reasons.append("PAD_UNAVAILABLE")


        try:
            fr = self.face.verify(id_bytes, selfie_bytes)
            fs_raw = fr.get("similarity")
            if fs_raw is None:
                reasons.append("FACE_DETECTION_FAILED")
                raise ValueError("face detection failed")  # يذهب إلى _fin الرفض
            fs = float(fs_raw)
            scores["face_similarity"] = fs
            if fs < self.ft:
                reasons.append(f"FACE:{fs:.3f}")
        except Exception as e:
            return self._fin(
                VerificationStatus.REJECTED,
                0,
                None,
                None,
                asc,
                ocr_fields,
                [f"FACE_ERR:{e}"],
                scores,
                client_ip,
            )

        try:
            lr = self.liveness.check(selfie_bytes)
            ls = float(lr.get("score", 0))
            scores["liveness"] = ls
            if ls < self.lt:
                reasons.append(f"LIVE:{ls:.3f}")
        except Exception as e:
            return self._fin(
                VerificationStatus.REJECTED,
                0,
                fs,
                None,
                asc,
                ocr_fields,
                [f"LIVE_ERR:{e}"],
                scores,
                client_ip,
            )

        if expected:
            for k, v in expected.items():
                if (ocr_fields.get(k) or "").strip().upper() != v.strip().upper():
                    reasons.append(f"FIELD:{k}")

        _risk_result = self.risk_engine.compute(scores)
        conf = 1.0 - (
            _risk_result.score
            if (_risk_result is not None and hasattr(_risk_result, "score"))
            else 0.0
        )

        hard_failure = any(
            reason.startswith(("SPOOF:", "FACE:", "LIVE:", "FIELD:"))
            for reason in reasons
        )
        if hard_failure:
            st = VerificationStatus.REJECTED
        elif pad_needs_review:
            st = VerificationStatus.MANUAL_REVIEW
        elif not reasons:
            st = VerificationStatus.VERIFIED
        elif (
            fs >= self.ft - self.band
            and ls >= self.lt - self.band
            and (asc or 0) >= self.ast - self.band
            and len(reasons) <= 1
        ):
            st = VerificationStatus.MANUAL_REVIEW
        else:
            st = VerificationStatus.REJECTED

        return self._fin(
            st,
            conf,
            fs,
            ls,
            asc,
            ocr_fields,
            reasons,
            scores,
            client_ip,
            risk_result=_risk_result,
        )

    def _fin(self, st, conf, fs, ls, asc, ocr, reasons, scores, ip, risk_result=None):
        r = VerificationResult(st, conf, fs, ls, asc, ocr, reasons, scores)

        try:
            from src.services.audit_db import AuditRecord

            r.audit_id = self.db.log(
                AuditRecord(None, time.time(), st.value, conf, fs, ls, asc, ocr, reasons, ip)
            )
        except Exception as e:
            logger.error(f"audit: {e}")
            raise AuditUnavailableError(f"AUDIT_FAILED:{e}") from e

        # Phase 4: build unified AI report
        try:
            dr = type(
                "DR",
                (),
                {
                    "decision": st,
                    "risk": risk_result,
                    "reasons": reasons,
                    "raw_scores": scores,
                },
            )()
            try:
                r.ai_report = self.report_builder.build(
                    decision_result=dr, signals=scores
                ).to_dict()
            except Exception:
                r.ai_report = None  # التقرير الداخلي غير حرج — تجاهل الفشل بصمت
        except Exception as _e:
            r.ai_report = {"error": str(_e)}
            logger.warning(f"report_builder failed: {_e}")

        return r


# ═══════════════════════════════════════════════════════════════════
# مساعد إنشاء AntiSpoofing بأمان (مضاف في نهاية الملف)
# ═══════════════════════════════════════════════════════════════════
def _make_antispoof(cfg=None):
    """
    ينشئ AntiSpoofing مع استخراج العتبات من cfg بأمان.
    يدعم dict / object / None، ويعود للافتراضيات عند الفشل.
    """
    from src.services.antispoofing_service import AntiSpoofing

    def _get(name, default=None):
        if cfg is None:
            return default
        if isinstance(cfg, dict):
            return cfg.get(name, default)
        return getattr(cfg, name, default)

    reject = _get("threshold_reject")
    accept = _get("threshold_accept")
    if reject is None:
        reject = _get("antispoofing_threshold_reject")
    if accept is None:
        accept = _get("antispoofing_threshold_accept")

    try:
        reject = float(reject) if reject is not None else None
        accept = float(accept) if accept is not None else None
    except (TypeError, ValueError):
        reject = accept = None

    if reject is None or accept is None:
        return AntiSpoofing()
    return AntiSpoofing(threshold_reject=reject, threshold_accept=accept)
