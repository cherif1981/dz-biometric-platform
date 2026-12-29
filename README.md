# DZ Biometric Platform

<p align="center">
  <strong>A modular, API-first biometric identity verification platform</strong><br/>
  Face verification · Document OCR integration · Presentation-attack research · Auditable decisions
</p>

<p align="center">
  <a href="https://github.com/cherif1981/dz-biometric-platform">Repository</a> ·
  <a href="SECURITY.md">Security model</a> ·
  <a href="evaluation_report.json">Evaluation report</a> ·
  <a href="diagnostic_matrix.json">Diagnostic matrix</a>
</p>

---

## Project status

> **Research / development status — not production-ready for unattended identity decisions.**

The current decision policy is **`FORCE_REVIEW`**: verification requests must be routed to human review. The anti-spoofing (PAD) model has not demonstrated reliable generalisation and must not be used to approve or reject a person's identity automatically.

| Area | Current status | Notes |
|---|---|---|
| API service | Implemented | FastAPI application |
| Face verification | Implemented; evaluation results require context | Do not interpret a benchmark score as a production guarantee |
| Document OCR | Integration present; accuracy not independently established | Requires representative, labelled documents |
| Liveness / PAD | **Not validated** | Current model results are not suitable for automated decisions |
| Decision policy | **FORCE_REVIEW** | Human review for every request |
| Audit trail | Security controls documented | See [Security Model](SECURITY.md) |
| Deployment | Development setup | Production hardening and independent testing remain necessary |

This status is intentional: biometric systems must fail safely when a model, dependency, or evidence source is unavailable or unreliable.

## Overview

DZ Biometric Platform is a Python-based identity-verification service built around a FastAPI backend. It brings together image-based verification workflows, document-processing integration, decision-policy components, and audit-oriented security controls.

The repository is being developed with an emphasis on:

- Server-side processing of submitted biometric evidence.
- Separation of face matching, liveness / presentation-attack detection, OCR, and decision policy.
- Explicit handling of uncertain, failed, or unavailable model outputs.
- Traceable decisions and tamper-evident audit records.
- Reproducible evaluation and transparent reporting of limitations.

**Important:** face matching and liveness detection solve different problems. A face match does not prove that the submitted image came from a live person, and a liveness result does not establish identity.

## Main capabilities

### Face verification

The verification API accepts image evidence and performs processing on the server. The legacy endpoint that accepted client-supplied biometric scores has been disabled because trusting scores supplied by a client would allow forged decisions.

### Document processing and OCR

The codebase includes document-processing and OCR integration points. OCR quality has not yet been established through a published, independently reproducible evaluation on representative identity documents. Treat extracted text as unverified until application-level validation is complete.

### Liveness and presentation-attack detection

The current PAD model is **not approved for decision-making**. Diagnostic testing found that its outputs did not reliably distinguish bona fide samples from attack samples across the tested conditions. No claim of ISO/IEC 30107-3 conformance is made.

### Decision policy and human review

The current operating policy is `FORCE_REVIEW`. Model scores must not be interpreted as an automatic approval. Human review remains required until the relevant models, thresholds, failure modes, and security controls have passed documented validation.

### Audit and security controls

The security documentation describes server-side score computation, state-transition restrictions, replay protection, audit-chain integrity, append-only audit storage, rate limiting, and monitoring. Review [SECURITY.md](SECURITY.md) for implementation notes, known limitations, and the pre-production checklist.

## Architecture at a glance

The repository is organised around the following logical layers:

```text
Client
  |
  |  identity document + selfie image
  v
FastAPI application (src/main.py)
  |
  +--> API v1 routes
  |      +--> Verification
  |      +--> Authentication
  |      +--> Audit
  |
  +--> Processing services
  |      +--> Face verification
  |      +--> Document / OCR integration
  |      +--> Liveness / PAD (not validated)
  |
  +--> Decision policy
  |      +--> FORCE_REVIEW
  |
  +--> Audit and monitoring
         +--> Audit storage
         +--> Integrity verification
         +--> Metrics / health endpoints
```

This is a logical overview, not a claim that every component is independently production-hardened. Consult the source code and security documentation for implementation details.

## Technology

The project currently uses or declares the following technologies:

- **Python** — application runtime.
- **FastAPI** — HTTP API framework.
- **Pydantic** — request and settings validation.
- **OpenCV / NumPy** — image processing.
- **ONNX Runtime** — model inference runtime.
- **InsightFace** — face-analysis integration in the codebase.
- **SQLAlchemy / SQLite / PostgreSQL** — persistence integrations.
- **Redis** — state and distributed rate-limit support.
- **Pytest** — automated testing.

See [requirements.txt](requirements.txt) for the declared Python dependencies. Optional integrations and deployment services may require additional configuration.

## Getting started

### Requirements

- Python 3.10 or newer is recommended.
- Git.
- A supported operating system for the Python dependencies.
- Redis and a database for deployments that enable those integrations.

### 1. Clone the repository

```bash
git clone https://github.com/cherif1981/dz-biometric-platform.git
cd dz-biometric-platform
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows PowerShell
.venv\\Scripts\\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file for the settings required by the enabled services. At minimum, configure secrets and backing services before exposing the application beyond a local development environment.

Typical deployment settings include:

| Variable | Purpose |
|---|---|
| `HMAC_SECRET` | Secret used to sign integrity-sensitive tokens / receipts |
| `REDIS_URL` | Redis connection for shared state and distributed rate limiting |
| `AUDIT_DB_URL` | Audit database connection |
| `AUDIT_DB_URL_RO` | Read-only audit connection for integrity checks |

Use strong, unique secrets from a secret manager. Never commit real credentials, private keys, biometric samples, or production environment files to Git.

> **Security warning:** the security documentation identifies a development fallback for `HMAC_SECRET`. Do not use the fallback in any deployed environment. A process-local rate-limit fallback is also unsuitable for multi-instance production deployments.

### 5. Start the API

From the repository root:

```bash
uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```

The command above is intended for local development. Do not use `--reload` in production.

### 6. Check service health

Open:

- Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI schema: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

The API documentation may be disabled in hardened deployments.

## API entry points

The application exposes the following documented entry points in the current source:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Basic application health |
| `GET` | `/` | Service information |
| `GET` | `/metrics` | Prometheus-compatible metrics, when enabled |
| `POST` | `/api/v1/verify/` | Verification workflow; accepts `id_image` and `selfie` files |
| `POST` | `/verify-legacy` | Permanently disabled; returns HTTP 410 |

Authentication and audit routes are also registered under the API v1 route structure. Consult the live OpenAPI documentation and route definitions for their exact request schemas and access requirements.

**Never send client-calculated face, liveness, or anti-spoofing scores as evidence of identity.** The legacy score-based endpoint was disabled for this reason.

## Evaluation and scientific transparency

Evaluation results must be interpreted in the context of the dataset, sample selection, preprocessing, scoring method, and evaluation protocol. A benchmark result is not a guarantee of performance in a different population, camera environment, document type, or attack scenario.

### PAD diagnostic results

The latest committed diagnostic artifacts report:

| Evaluation item | Result |
|---|---:|
| Best reported LFW PAD diagnostic AUC | **0.8201** |
| Best reported Kaggle out-of-distribution AUC | **0.4150** |
| Current decision policy | **FORCE_REVIEW** |

The LFW result does not establish reliable real-world PAD performance. The substantially weaker out-of-distribution result is a warning against generalising from a single dataset. The current PAD model is therefore not cleared for automated decisions.

The earlier `0.9753` AUC claim for PAD was found to be non-reproducible and must not be cited as a validated PAD result. See:

- [Evaluation report](evaluation_report.json)
- [Diagnostic matrix](diagnostic_matrix.json)

Historical face-verification metrics appearing in earlier project notes should be treated as dataset- and protocol-specific until their complete evaluation artifacts and methodology are independently reproduced. Face verification metrics must not be conflated with PAD metrics.

### Reproducing and extending evaluation

Before making performance claims, record at least:

1. Dataset name, version, licence, and provenance.
2. Inclusion / exclusion criteria and sample counts.
3. Subject-disjoint train, validation, and test splits where applicable.
4. Preprocessing, model version, and inference configuration.
5. Threshold-selection procedure, kept separate from final test evaluation.
6. ROC-AUC, EER, FAR / FRR for verification, and APCER / BPCER / ACER for PAD where the protocol supports them.
7. Confidence intervals, subgroup analysis, failure-to-acquire rates, and out-of-distribution testing.
8. Reproducible commands, environment versions, and machine-readable result files.

Do not describe the system as ISO/IEC 30107-3 compliant unless a suitable conformance evaluation has actually been completed.

## Security and privacy

Biometric and identity-document data are highly sensitive. Any deployment must implement appropriate legal, organisational, and technical safeguards.

Minimum expectations include:

- TLS for all network traffic.
- Strong authentication and least-privilege authorisation.
- Secrets stored outside source control.
- Strict upload size and file-type validation.
- Encryption and access controls for stored data.
- Explicit retention and secure-deletion policies.
- Audit-log access restrictions and integrity monitoring.
- Rate limiting backed by shared infrastructure in multi-instance deployments.
- No logging of raw biometric images, credentials, or unnecessary personal data.
- A documented incident-response and vulnerability-disclosure process.

The repository's [Security Model](SECURITY.md) contains known limitations and a pre-production checklist. Documentation of a control does not by itself prove that the control is correctly deployed or independently audited.

## Testing

Install the project dependencies, then run the available test suite from the repository root:

```bash
pytest
```

For a focused test run, pass the relevant test path or marker used by the repository. Confirm the current test layout before relying on any single test command as a complete security assessment.

## Repository map

The following paths are referenced by the current project documentation and application entry point:

```text
.
├── config/
│   └── thresholds.yaml
├── src/
│   ├── main.py
│   ├── api/
│   │   └── v1/
│   │       └── endpoints/
│   ├── core/
│   ├── modules/
│   │   └── ai/
│   └── services/
├── SECURITY.md
├── requirements.txt
├── evaluation_report.json
└── diagnostic_matrix.json
```

This is a high-level map, not an exhaustive file listing.

## Roadmap

- [ ] Replace or retrain the PAD model and validate it on bona fide and presentation-attack datasets.
- [ ] Establish a reproducible PAD evaluation protocol, including APCER / BPCER / ACER.
- [ ] Validate face verification on independent, representative datasets and document subgroup performance.
- [ ] Evaluate OCR using labelled identity-document samples and report field-level error rates.
- [ ] Enforce explicit model states and fail-closed behaviour across all verification paths.
- [ ] Complete deployment hardening, secret management, and distributed rate-limit configuration.
- [ ] Conduct independent security and privacy reviews.
- [ ] Publish versioned evaluation artifacts and deployment guidance.

## Contributing

Contributions are welcome, especially in testing, reproducible evaluation, security hardening, documentation, and model validation.

1. Open an issue describing the proposed change.
2. Keep changes focused and include tests where practical.
3. Do not submit real personal documents, biometric images, credentials, or other sensitive data.
4. Document any change that affects security assumptions, thresholds, or evaluation methodology.

## Responsible use

This project is a software and research platform, not a certification of identity and not a substitute for human judgement. Do not use it as the sole basis for decisions that affect access to essential services, employment, financial services, legal status, or other significant rights.

Deployers are responsible for obtaining a valid legal basis, providing appropriate notice, assessing bias and accessibility, securing personal data, and offering an effective human-review and appeal process.

## Author

**cherif1981**  
Contact: meddourcherif1981@gmail.com

## License

The repository currently identifies the project as MIT-licensed. See the repository's [LICENSE](LICENSE) file for the authoritative licence text.

---

# النسخة العربية

## نبذة عن المشروع

**DZ Biometric Platform** منصة برمجية للتحقق من الهوية بالاعتماد على تقنيات القياسات الحيوية، مبنية باستخدام Python وFastAPI. تهدف إلى تنظيم عمليات التحقق من الوجه والوثائق، وربطها بمحرك لاتخاذ القرار وسجل تدقيق قابل للتحقق.

تشمل المنصة مكونات للتحقق من الوجه، ومعالجة الوثائق وOCR، ومكافحة هجمات الانتحال، وإدارة القرارات والتدقيق الأمني.

## الحالة الحالية

**المشروع في مرحلة التطوير والبحث، وليس جاهزاً لاتخاذ قرارات آلية في بيئة إنتاجية.**

سياسة القرار الحالية هي `FORCE_REVIEW`، أي إحالة جميع طلبات التحقق إلى مراجعة بشرية. كما أن نموذج مكافحة الانتحال PAD لم يثبت بعد قدرته على التمييز الموثوق بين الصور الحقيقية ومحاولات الانتحال، ولذلك لا يجوز الاعتماد عليه لمنح الموافقة الآلية.

## المكونات الرئيسية

- **التحقق من الوجه:** مقارنة السمات الحيوية للوجه على الخادم.
- **معالجة الوثائق وOCR:** استخراج البيانات النصية من الوثائق، مع ضرورة استكمال التقييم على عينات مرجعية.
- **الحيوية ومكافحة الانتحال:** مكوّن بحثي غير معتمد حالياً لاتخاذ القرارات.
- **محرك القرار:** يطبق سياسة مراجعة بشرية إلزامية في الوضع الحالي.
- **التدقيق الأمني:** تسجيل القرارات والتحقق من سلامة سلسلة السجلات وفق الضوابط الموثقة.

## نتائج التقييم

تشير ملفات التقييم الحالية إلى أن أفضل نتيجة تشخيصية مسجلة لـPAD على LFW هي AUC قدرها **0.8201**، بينما بلغت النتيجة المسجلة على مجموعة Kaggle خارج نطاق التوزيع **0.4150**. هذه النتائج لا تثبت صلاحية النموذج للاستخدام الواقعي، بل تؤكد ضرورة مواصلة الاختبار والتحسين.

أما الرقم السابق **0.9753** فلم يكن قابلاً لإعادة الإنتاج بوصفه نتيجة موثقة لـPAD، ولذلك لا ينبغي تقديمه كدليل على موثوقية مكافحة الانتحال.

## التشغيل

بعد تثبيت المتطلبات وإعداد متغيرات البيئة اللازمة، يمكن تشغيل واجهة التطوير بالأمر:

```bash
uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```

ثم فتح واجهة التوثيق:

```text
http://127.0.0.1:8000/docs
```

## مبدأ الأمان

لا ينبغي اتخاذ قرار هوية اعتماداً على درجة يرسلها العميل، ولا يجوز اعتبار تطابق الوجه دليلاً على حيوية الصورة. يجب التعامل مع فشل النموذج أو غياب التقييم أو عدم اليقين بإحالة الحالة إلى المراجعة البشرية أو تطبيق سياسة الرفض الآمن وفق المسار المعتمد.

للتفاصيل التقنية، يرجى مراجعة [SECURITY.md](SECURITY.md) وملفات التقييم المرفقة.

---

*آخر تحديث للتوثيق: 2026-12-29*
