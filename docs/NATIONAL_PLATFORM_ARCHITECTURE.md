# DZ BIOMETRIC — National Platform Architecture
**Name:** DZ BIOMETRIC – المنصة الجزائرية للتحقق البيومتري  
**UI languages:** Arabic + French  
**Development strategy:** isolated feature branch; no direct changes to main.

## Product boundaries
The platform is an identity-verification service, not a national identity registry. It must not become a centralized citizen biometric repository by default. Prefer purpose-limited 1:1 verification, tenant separation, data minimization and short retention. Any broader 1:N identification capability requires separate legal authority, necessity/proportionality assessment, independent oversight and explicit approval.

## Target modules
- Identity workflow and case management
- Document capture and OCR with human correction
- 1:1 face comparison
- Presentation-attack detection (PAD) and liveness
- Unified decision policy and manual-review queue
- Organization/tenant administration and RBAC
- Append-only security/audit event pipeline
- Reporting, monitoring and operational health
- Integration gateway with scoped API credentials

## Trust boundaries
1. Browser/mobile client is untrusted. Never accept client-supplied biometric scores or decisions.
2. API gateway authenticates the operator and applies tenant, role, rate and upload limits.
3. Verification workers process encrypted, short-lived inputs in isolated jobs.
4. Decision service consumes signed model/version metadata and server-computed scores only.
5. Audit service records decision and evidence metadata before a final decision is released.
6. Key-management service stores secrets and encryption keys outside source control.
7. Human reviewers receive only minimum necessary evidence and all actions are audited.

## Decision contract
- VERIFIED: only when all required modalities are available, model artifacts are approved and integrity-verified, thresholds are validated for the deployment population, and policy checks pass.
- MANUAL_REVIEW: any uncertain score, unsupported document, low-quality capture, unvalidated model, model fallback, or non-critical modality outage.
- REJECTED: only for explicit policy failure or validated high-confidence fraud signal; never because of an internal exception alone.
- SYSTEM_ERROR: internal operational failure; no identity conclusion is implied.
No heuristic or missing model may emit VERIFIED.

## Bilingual UI
- Arabic default with RTL layout and accessible Arabic typography.
- French toggle with LTR layout.
- Locale-aware dates/numbers and translated validation/error messages.
- Keyboard navigation, visible focus, semantic labels and WCAG 2.2 AA target.
- Clear separation between demo data, test environment and real verification results.

## Platform deployment
- API: FastAPI behind TLS-terminating gateway/WAF.
- Data: PostgreSQL with encryption, tenant isolation and least-privilege roles.
- Cache/queue: Redis over TLS; no in-memory production fallback.
- Secrets: managed secret store; rotation and audit.
- Observability: redacted structured logs, metrics, traces and alerting.
- Delivery: signed container images, SBOM, dependency scanning, code scanning and staged releases.

## Delivery phases
### Phase 0 — Audit and safe baseline
Complete repository review, threat model, secret/config checks, dependency inventory and CI baseline.
### Phase 1 — Security foundation
Fail-closed settings, decision contract, upload validation, RBAC/tenant controls, audit reliability.
### Phase 2 — Bilingual operator interface
Dashboard, verification case intake, review queue, user/organization management and audit viewer.
### Phase 3 — Biometric quality
Separate face/PAD/OCR evaluation pipelines and independent validation.
### Phase 4 — Controlled pilot
Staging penetration test, privacy/legal approval, operator training, incident drills and monitored limited pilot.
### Phase 5 — Scale
Multi-region resilience, integration governance, independent certification and continuous assurance.

## Non-goals until approval
- No production citizen biometric enrollment.
- No bulk face search or 1:N watchlist matching.
- No automated adverse decision based only on an experimental model.
- No real citizen data in demo screens, test fixtures or analytics.
