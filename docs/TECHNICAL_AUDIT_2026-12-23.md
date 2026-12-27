# DZ BIOMETRIC — Technical Audit / التدقيق التقني الأولي
**Project:** DZ BIOMETRIC – المنصة الجزائرية للتحقق البيومتري  
**Audit date:** 2026-12-23  
**Scope:** Static source review of repository files and configuration. No production environment, live database, biometric sample, or external penetration test was accessed.

## Executive decision
**NO-GO for national or production identity decisions.** Keep the fail-safe/manual-review posture until the controls and independent evaluations below are completed. The repository documents that PAD is not yet trustworthy and OCR has not been evaluated. Historical README metrics conflict with later corrections and must not be presented as production accuracy claims.

## Findings

### Critical / P0 — resolve before automated acceptance
1. **PAD trust boundary is inconsistent.** The anti-spoof service contains FORCE_REVIEW and MODEL_VERIFIED flags, model loading and integrity checks, while verification orchestration derives decisions from is_real and score fields. Verify end-to-end propagation; no fallback, heuristic, missing model, exception, or unverified model may produce VERIFIED.
2. **Legacy session service has unsafe defaults.** dz_service.py sets HMAC_SECRET to dev-secret, uses fakeredis when Redis is absent, and uses in-memory rate limiting without shared Redis. Development-only; never production.
3. **Primary app secrets have unsafe defaults.** src/core/config.py sets SECRET_KEY to change-me-in-production; production startup must reject missing or weak secrets.
4. **Compose credentials and exposure are development-only.** docker-compose.yml includes fixed PostgreSQL credentials (dz/dz), publishes database/cache ports, mounts source, and starts Uvicorn with --reload. Do not use as production deployment definition.
5. **PAD service/orchestrator contract mismatch (confirmed).** AntiSpoofingService returned antispoofing_score and is_live, while VerificationEngine read score and is_real. This discarded the actual PAD score and treated the missing legacy field as a spoof signal. The service also changed ACCEPT to FORCE_REVIEW without clearing the compatibility is_live flag. Corrected on this branch: expose state/model trust, only set is_live for trusted acceptance, consume the published score/decision, and route unapproved or unavailable PAD to MANUAL_REVIEW. Regression tests were added; CI execution remains pending.\n6. **Biometric decision path needs one policy authority.** VerificationEngine.verify() handles modality errors differently. PAD state and final policy must be centrally enforced and tested against every modality combination.

### High / P1 — resolve before pilot
7. **CORS defaults to wildcard.** CORS_ORIGINS = ["*"] is unsafe as a production default; use an explicit allowlist and reject wildcard when credentials are enabled.
8. **Authentication and authorization need end-to-end review.** Verify password policy, token issuer/audience, refresh-token rotation/revocation, role and tenant checks, object-level authorization, account lockout, MFA for privileged roles, and audit coverage for administrative actions.
9. **API routing can hide missing modules.** src/api/v1/router.py silently skips optional routers. Required identity/security endpoints must be explicitly declared and startup-validated.
10. **Image ingress needs stronger controls.** Enforce decoded dimensions, pixel count, format allowlist, content sniffing, decompression-bomb protection, per-tenant quotas, and short-lived encrypted temporary storage. Never trust MIME type or filename.
11. **Audit integrity is not audit confidentiality or non-repudiation.** Preserve append-only and hash-chain controls; add key management, external anchoring, clock synchronization, access separation, backup/restore tests, retention rules, and tamper-alert tests.
12. **Evaluation evidence is insufficient for public-sector use.** Face matching, PAD and OCR need separately versioned protocols, representative consented datasets, subgroup analysis, confidence intervals, attack coverage, independent replication, and documented thresholds. LFW-only results are not national population performance.
13. **Privacy and governance are incomplete.** Define lawful purpose, controller/processor roles, minimization, retention/deletion, subject access, breach response, DPIA, data residency, human review, appeal and oversight before processing real citizen data.

### Medium / P2 — engineering maturity
14. Pin and scan dependencies; produce an SBOM; enable secret and code scanning; define patch SLAs.
15. Add structured redacted logs, metrics, traces, alerting, SLOs, disaster recovery, and load testing.
16. Add API contract, migration, concurrency, backup-restore and reproducible CI tests.
17. Separate development, test, staging and production. Use non-root containers, read-only filesystems where possible, health checks, resource limits and network segmentation.

## Existing positive controls observed
- A server-side verification path is documented; the legacy client-score endpoint is disabled with HTTP 410.
- SECURITY.md documents nonce checks, state transitions, audit-before-acceptance and append-only audit goals.
- The anti-spoof service includes model SHA-256 verification against config/security.yaml.
- Tests exist for authentication, audit integrity, state transitions and anti-spoofing.
- The README transparently documents limitations rather than claiming PAD/OCR are production-ready.

## Required release gates
- **Gate A — Secure startup:** no weak/default secrets, wildcard CORS, fake Redis, default DB credentials or debug/reload mode in production.
- **Gate B — Decision safety:** only an independently validated PAD model may participate in acceptance; missing/unverified/error states fail closed to manual review or rejection.
- **Gate C — Verification quality:** independent face/PAD/OCR evaluation with subgroup and attack reporting; thresholds frozen and versioned.
- **Gate D — Platform security:** threat model, access-control tests, penetration test, incident response, key rotation and recovery evidence.
- **Gate E — Governance:** legal basis, privacy impact assessment, retention/deletion and human appeal procedures approved by responsible authority.

## Immediate implementation sequence
1. Keep automated acceptance disabled and preserve FORCE_REVIEW.
2. Add production configuration validation and remove unsafe runtime fallbacks.
3. Consolidate the biometric decision policy and add fail-closed regression tests.
4. Harden Docker/Compose and CI.
5. Build bilingual operator UI against authenticated, tenant-scoped APIs; prototype figures must remain labelled as demo data.
6. Run independent security and biometric evaluations before any pilot.\n\n## Branch implementation notes\n- Created the bilingual Arabic/French dashboard prototype at frontend/index.html (demo-only data, no backend connection).\n- Added the national platform architecture and this audit report.\n- Added PAD trust-state metadata and a fail-closed verification integration.\n- Added regression coverage in tests/test_pad_decision_contract.py and updated PAD service tests.\n- No production deployment or test suite execution is claimed by these commits.

## Audit limitations
This is a repository-level static review, not a complete audit. It does not establish that every listed issue is exploitable, nor certify compliance with Algerian law or any ISO standard. Verify findings against the full source, dependency lockfiles, deployment manifests and runtime configuration.
