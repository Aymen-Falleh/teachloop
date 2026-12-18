Build Prompt: Real-Time Online RLHF Engine (Production-Ready)
Objective
Build a production-grade, full-stack web application for a Real-Time Online RLHF Engine — a system that streams user preference feedback, buffers it in a prioritized replay store, runs continuous Online DPO/GRPO optimization on LoRA adapters, and hot-swaps those adapters into a live inference server with zero downtime. Treat this as a real product, not a demo: correctness, security, and operability matter more than feature count.
Scope
Ship both:
Backend/infra services implementing the pipeline (ingestion → replay buffer → trainer → hot-swap → serving).
A modern web dashboard for operators to monitor the pipeline (streaming metrics, KL divergence, adapter versions, buffer health, rollback controls) and for reviewing/curating preference data.
1. Architecture Requirements
Event Ingestion: WebSocket gateway → Kafka topics (user_prompt, chosen_response, rejected_response). Use schema validation (Avro/Protobuf) on every message — never trust raw client input.
Replay Buffer: Redis-backed Prioritized Experience Replay. Design the eviction policy, priority update logic, and memory bounds explicitly (don't let it grow unbounded).
Trainer: Ray + PyTorch async workers computing Online DPO/GRPO loss against a frozen reference model, updating only LoRA adapter weights.
Safety Controls: Per-minibatch KL divergence monitor with automatic learning-rate decay when divergence exceeds threshold; importance-sampling correction for off-policy staleness. Make thresholds configurable, logged, and alertable.
Serving Layer: vLLM/SGLang with dynamic multi-LoRA hot-swap via gRPC/Redis pub-sub notification, without dropping active connections.
Dashboard: Real-time view into every stage above (see Section 3).
Ask me clarifying questions about scale (expected QPS, number of concurrent users, model size) before finalizing infra sizing — don't just assume defaults.
2. Security & Data Safety (non-negotiable)
Input validation everywhere: sanitize and schema-validate all WebSocket/Kafka payloads; reject malformed or oversized messages; rate-limit per client/session.
AuthN/AuthZ: all dashboard and internal APIs require authenticated sessions (OAuth2/OIDC or equivalent); role-based access control separating "viewer," "operator" (can pause training, rollback adapters), and "admin."
Secrets management: no hardcoded credentials; use a secrets manager (Vault, AWS Secrets Manager, etc.) for Kafka, Redis, S3, and model registry credentials.
Transport security: TLS everywhere (WebSocket over WSS, internal service mesh mTLS where feasible).
Data privacy: preference data may contain PII or sensitive user content — encrypt at rest (Redis/Kafka volumes, S3 adapter storage), define retention/deletion policies, and support redaction/anonymization of prompts before they hit the replay buffer or logs.
Reward hacking / model safety guardrails: enforce the KL-divergence circuit breaker as a hard stop, not just a soft signal — if divergence or reward variance exceeds a critical threshold, automatically pause training and alert, don't just slow the learning rate.
Adapter integrity: sign/checksum LoRA adapter artifacts before hot-swap; verify signature on load; keep a rollback path to the last known-good adapter with one click/command.
Audit logging: every training update, adapter swap, and manual operator action (pause/rollback/threshold change) must be logged immutably with actor, timestamp, and reason.
Dependency/supply chain: pin versions, run vulnerability scanning (e.g., pip-audit, npm audit, Trivy for containers) in CI.
Abuse resistance: protect against preference-data poisoning (e.g., coordinated bad actors submitting adversarial chosen/rejected pairs) — add anomaly detection or basic statistical outlier filtering before data enters the training buffer.
3. Web App / Dashboard Requirements
Modern stack: React (or Next.js) + TypeScript frontend, Tailwind for styling, a well-typed backend API (FastAPI/Node) — pick one and be consistent.
Real-time updates: use WebSockets or SSE for live metrics (throughput, buffer occupancy, KL divergence graph, current adapter version, training loss curve).
Design: clean, functional, information-dense but not cluttered — this is an ops dashboard, prioritize legibility, dark-mode friendly, responsive layout, clear status/alert states (green/amber/red) for system health.
Operator controls: pause/resume training, trigger rollback to previous adapter, adjust KL threshold, view/export audit log — all gated behind confirmation dialogs and RBAC.
Error/empty/loading states: handle disconnects, stale data, and partial failures gracefully in the UI — never show silent failures.
4. Engineering Practices
Modular, testable code with clear separation between ingestion, buffer, trainer, serving, and dashboard layers.
Unit tests for the DPO/GRPO loss computation, replay buffer priority logic, and KL guardrail; integration tests for the ingestion→buffer→train→swap flow.
CI/CD pipeline: lint, type-check, test, security scan, build, on every PR.
Structured logging (JSON) and metrics export (Prometheus-compatible) for every service.
Config via environment variables / config files, never hardcoded — provide a .env.example with no real secrets.
Document deployment assumptions (Docker Compose for local dev, notes on Kubernetes for production) and a runbook for common failure modes (Kafka lag, Redis OOM, KL breaker tripped, adapter load failure).
5. Deliverables
Full source code, organized by service (ingestion/, buffer/, trainer/, serving/, dashboard/).
README.md with architecture diagram, setup instructions, and security notes.
.env.example and infra-as-code (Docker Compose minimum) for local reproduction.
Test suite with coverage report.
A short THREAT_MODEL.md documenting the key risks addressed above and how.
Before writing code, propose the concrete tech stack choices and a component diagram, and confirm with me before proceeding.
