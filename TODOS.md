# TODOS

## Research Lifecycle Evolution

See [docs/research-lifecycle-roadmap.md](docs/research-lifecycle-roadmap.md) ([Chinese](docs/research-lifecycle-roadmap.zh-CN.md)) for the full architectural framing, and [docs/superpowers/plans/2026-12-18-research-lifecycle-and-ui-plan.md](docs/superpowers/plans/2026-12-18-research-lifecycle-and-ui-plan.md) ([Chinese](docs/superpowers/plans/2026-12-18-research-lifecycle-and-ui-plan.zh-CN.md)) for the detailed PR-slice R&D breakdown.

### Phase 0: Simplify UI navigation and refocus Project Workspace

**What:** Consolidate the 9-item horizontal top navigation (`frontend/src/App.tsx`) into 4 researcher-first spaces plus a grouped Lab Hub and role-gated Admin; move the permanently pinned `ProjectConfigPanel` sidebar in `ProjectHome.tsx` into a Settings & Members Drawer to reclaim full workspace width; and decompose the monolithic `ProjectSuperagentTab.tsx` into a focus-mode stage stepper, attention banner, ticket list, and tabbed detail/policy drawers.

**Why:** The current navigation bar and project layout impose high cognitive load and squeeze active research views. Simplifying the UI shell first ensures Phase 1–3 capabilities (Experiment Ledger, Literature Matrix, Provenance Graph) land in a clean workspace rather than compounding clutter.

**Context:** Preserve all existing route URLs, deep links (`?ticket=...&stage=...`), RBAC rules, and `en-US`/`zh-CN` i18n parity.

**Effort:** M
**Priority:** P0
**Depends on:** None (first delivery slice)

### Upgrade Stage 4 into an evidence-bearing Experiment Ledger

**What:** Refactor Stage 4 (`experiment_iteration`) into a structured Experiment Ledger supporting both computational/AI runs (code/commit, hyperparameters, dataset versions, metric curves, error attribution) and wet-lab/engineering protocols (reagent/equipment/batch parameters, raw measurements), with automated table and metric flow into Stage 5 Results.

**Why:** Stages 2, 3, and 5 already enforce strict evidence contracts, while Stage 4 remains on earlier dry-lab/wet-lab comparison logic. Closing this gap completes the high-value "Read -> Experiment -> Write Results" loop and eliminates manual number transcription.

**Context:** Build on `ResearchTicket`, `RESEARCH_STAGE_EXECUTION_v1`, and governed project assets while preserving `empirical_record` upload provenance and anomaly flags (overfitting, data leakage, batch effects, statistical significance).

**Effort:** L
**Priority:** P1
**Depends on:** Dedicated Phase 1 design spec and schema review

### Add Literature Matrix and annotation-to-hypothesis pipeline

**What:** Extend document parsing and extraction to structure equations, figures, experiment tables, and ablation studies; add a multi-paper horizontal Literature Comparison Matrix; and enable one-click promotion of highlights/annotations into Hypothesis Cards or Baseline Targets linked to project tickets.

**Why:** Today's Library and Preview surfaces focus on single-document reading and RAG Q&A, leaving cross-paper gap discovery and reading-to-experiment handoff manual.

**Context:** Reuse `SourceAnnotation`, `ResearchObject`, and `ResearchObjectRelation` with strict source-revision provenance and request-time access checks.

**Effort:** L
**Priority:** P2
**Depends on:** Multimodal table/ablation extraction contract

### Build bidirectional Provenance Graph UI, Proposal Canvas, and publication ecosystem

**What:** Expose clickable bidirectional provenance links in the UI (manuscript claims/tables <-> experiment ledger runs and source passages); add a Stage 1 Research Proposal Canvas grounded in `ResearchDirection` and lab resources; wire verified `bibliographic_metadata` to standard BibTeX/RIS import-export; and upgrade Stage 5 peer review into a structured submission self-check checklist.

**Why:** Backend provenance and claim-audit guardrails already exist, but surfacing them interactively and connecting standard reference formats turns trustworthiness into a visible daily workflow advantage.

**Context:** Respect existing circular-citation exclusion, PostgreSQL authorization re-checks, and `en-US`/`zh-CN` i18n coverage.

**Effort:** L
**Priority:** P3
**Depends on:** Phase 1 Experiment Ledger contracts and Phase 2 structured literature objects

## Adaptive Training

### Evaluate built-in offline model distribution

**What:** Evaluate whether OpenColab should package, download, verify, and manage a supported offline model instead of requiring administrators to deploy an OpenAI-compatible endpoint.

**Why:** A built-in path could reduce onboarding friction if the Training Foundation Pilot shows that administrator-managed model deployment materially blocks adoption.

**Context:** Adaptive Training v1 deliberately supports an administrator-deployed local or controlled-LAN OpenAI-compatible endpoint and does not distribute model weights. Revisit this only with Pilot evidence. The evaluation must cover model licensing, artifact provenance and checksum verification, image and download size, resumable downloads, CPU/GPU and memory detection, air-gapped installation media, model upgrades and rollback, hardware-specific performance profiles, and long-term support ownership. Benefits include a more predictable offline setup and a clearer supported baseline. Costs include substantial supply-chain, licensing, packaging, hardware-compatibility, storage, and operations scope. Start from the approved `OfflineModelHardwareProfile` contract and compare adoption/support data for administrator-managed endpoints before proposing implementation.

**Effort:** XL
**Priority:** P3
**Depends on:** Training Foundation Pilot completion and evidence that administrator-managed local model deployment is a material adoption blocker

### Evaluate tamper-evident audit for regulated training

**What:** Evaluate a legally defensible, administrator-resistant audit architecture for Training facts if OpenColab enters regulated, statutory, or externally certified training scenarios.

**Why:** The current append-only domain model protects normal application paths but does not detect or prevent direct database-administrator tampering and must not be represented as legal-grade evidence.

**Context:** The Training Foundation Pilot is an internal onboarding tool, not an examination, statutory certification, or compliance-record system. A future evaluation should begin only after a documented product or regulatory requirement exists. It must cover canonical event serialization, per-aggregate or global hash chains, digital signatures, trusted timestamps, key generation and rotation, hardware-backed key custody, separation of duties, independent/WORM storage, verification and export tooling, backup/restore continuity, redaction and privacy-retention conflicts, incident response, jurisdiction-specific evidentiary requirements, external security review, and operational ownership. Benefits include detectable tampering and stronger third-party assurance. Costs include significant cryptography, key-management, disaster-recovery, compliance, and long-term operations complexity.

**Effort:** XL
**Priority:** P4
**Depends on:** A documented regulated or external-certification use case, legal/compliance review, and an approved threat model

## Completed
