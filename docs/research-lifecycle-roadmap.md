# Full-Lifecycle Research Assistant Evolution Roadmap

> **Status:** Future product and architecture evolution plan (not implemented behavior). For currently implemented capabilities, consult the [Module guide](modules.md), [Baseline execution](baseline-execution.md), and [Research stage execution](research-stage-execution.md).

## 1. Core Thesis: Provenance-First Research Graph

Building an assistant across the full research lifecycle (**Topic Framing -> Literature Reading -> Experimentation -> Manuscript Writing**) is not about bundling four disconnected tools. The core differentiator is preserving **cross-stage provenance** and **context memory** across a spiral, iterative research loop:

- Literature discovered during topic framing flows directly into structured deep reading.
- Hypotheses, methods, baselines, and limitations extracted during reading map directly into experiment plans and ledger records.
- Verified experiment outputs, metrics, and figures flow back into manuscript drafting and pre-submission review with clickable origin links.

To anchor this loop, future evolution centers on three first-class domain pillars built on top of OpenColab's existing PostgreSQL + Qdrant + governed-asset foundation:

1. **Evidence & Claims**: Every claim, metric, method, and limitation is bound to an authorized source revision and exact location (page/paragraph/table), supporting traceability and counter-evidence retrieval.
2. **Experiment Ledger**: Structured tracking of hypotheses, controlled variables, protocols, code/config/hyperparameters, dataset versions, batch/reagent/equipment metadata, run status, raw observations, and anomaly logs.
3. **Manuscript & Citations Graph**: Every sentence, table cell, and numeric value in a draft traces back to its originating experiment record or literature evidence, eliminating fabricated numbers and manual cross-checking.

## 2. Current Baseline vs. Target State

OpenColab Core already implements a strong trust and orchestration foundation:

- **Five-stage ticket orchestration**: `ResearchTicket` (`backend/app/models/research_ticket.py`) models `problem_framing`, `baseline_reproduction`, `innovation_feasibility`, `experiment_iteration`, and `manuscript_writing` with explicit human-in-the-loop states (`person / answer`, `person / wetlab`, `person / review`, `person / blocked`).
- **Evidence-backed execution contracts**: Stage 2 (`BASELINE_EXECUTION_v1` in `backend/app/services/baseline_execution.py`) and Stages 3/5 (`RESEARCH_STAGE_EXECUTION_v1` in `backend/app/services/research_stage_execution.py`) enforce distinct evidence types (`literature`, `baseline_result`, `protocol`, `empirical_record`), server-side quotation and numeric-token verification, circular-citation exclusion, and HTTP 409 approval gates.
- **Local-first privacy and asset governance**: On-premises ingestion, versioned assets, access policies (`backend/app/services/access_policy_service.py`), and offline sandbox boundaries.

Five structural gaps remain to complete the full-lifecycle vision:

| Area | Current state | Target evolution |
|---|---|---|
| **Cross-stage provenance graph** | `ResearchObject` and `ResearchObjectRelation` exist, while much execution evidence lives in `deliverable_json` and sandbox `outputs/result.json`. | Promote Evidence & Claims, Experiment Ledger runs, and Manuscript Claims into a unified queryable provenance graph with bidirectional UI navigation. |
| **Structured literature absorption** | `Library.tsx` / `ResourcePreview.tsx` support ingestion, RAG Q&A, and `SourceAnnotation`, without cross-paper comparison matrices. | Add multimodal structured extraction (equations, architecture figures, experiment/ablation tables), horizontal **Literature Matrices**, and one-click promotion of annotations into hypothesis/baseline cards. |
| **Stage 4 Experiment Ledger** | Stage 2, 3, and 5 use strict evidence contracts, whereas Stage 4 (`experiment_iteration` in `superagent_service.py`) still relies on earlier dry-lab/wet-lab comparison logic. | Upgrade Stage 4 into an evidence-bearing **Experiment Ledger** covering both computational/AI runs and wet-lab/engineering protocols, with cross-run analysis and anomaly attribution. |
| **Topic framing & lab context** | `ResearchDirection` and the lab resource catalog (datasets, repositories, GPUs) exist separately from Stage 1 ticket framing. | Introduce a structured **Research Proposal Canvas** in Stage 1 and ground feasibility assessments in the lab's actual compute, datasets, and prior research directions. |
| **Manuscript ecosystem & review** | Stage 5 performs claim audits and advisory peer review, but BibTeX export emits local `@misc` entries and table/figure sync is limited. | Connect verified `bibliographic_metadata` to standard BibTeX/RIS import-export, generate provenance-linked LaTeX/Markdown tables from the Experiment Ledger, and upgrade peer review into a structured submission checklist. |

## 3. Stage-by-Stage Capability Blueprint

### 3.1 Topic Framing: From Ad-Hoc Search to Grounded Gap Discovery

- **Domain landscape & evolution view**: From rough keywords or directions, map recent 3-5 year sub-directions, seminal works, dominant methodological routes, and active controversies using authorized project and lab knowledge.
- **Gap & feasibility assessment**: Contrast saturated high-attention areas against under-explored pain points; evaluate entry difficulty and differentiation against the lab's actual compute, equipment, datasets, and timeline (integrating `ResearchDirection` and resource catalog records).
- **Research Proposal Canvas**: Converge scattered ideas into a structured canvas capturing core scientific question, testable hypotheses, expected contributions, key risks, and fallback plans (Plan B), serving directly as the entry artifact for downstream experimentation.

### 3.2 Literature Reading: From PDF Hoarding to Structured Comparison

- **Multimodal deep parsing**: Extend text extraction to preserve formulas, architecture diagrams, experiment tables, and ablation studies; normalize papers into a structured schema (`problem`, `method`, `assumptions`, `datasets`, `metrics`, `limitations`).
- **Literature Matrix (cross-paper comparison)**: Side-by-side matrix comparing multiple papers across datasets, baselines, evaluation metrics, compute cost, strengths, and limitations to surface concrete gaps (for example, methods validated on Dataset A but untested in Scenario B).
- **Provenance-anchored Q&A and note promotion**: Every answer links to exact source locations; user highlights and annotations convert in one action into a Hypothesis Card, Baseline Target, or Experiment Idea linked back to the Proposal Canvas.

### 3.3 Experimentation: From Ad-Hoc Scripts and Logs to an Auditable Ledger

- **Hypothesis-bound experiment design**: Decompose Stage 1/3 hypotheses into controlled variables, comparison baselines, primary/secondary metrics, and ablation checklists.
- **Dual-track execution and automated recording**:
  - **Computational / AI / Data Science track**: Integrate code repositories/commits, training scripts or notebooks, hyperparameters, dataset versions, metric curves, and failure logs; assist with root-cause error diagnosis and next-step tuning suggestions.
  - **Wet-lab / Engineering track**: Upgrade `wetlab_upload` into structured Protocols with reagent/equipment/batch parameters, raw measurements, and cross-batch comparison tables.
- **Result analysis and anomaly attribution**: Aggregate multi-run outcomes into comparison tables and trend summaries; flag statistical significance issues, potential overfitting, data leakage, or batch effects, and recommend follow-up experiments.

### 3.4 Manuscript Writing: From Manual Reconciliation to Grounded Drafting

- **Argumentation-aligned outlining**: Generate section outlines tailored to target venue norms, mapping each section's claims to required literature citations and experiment records.
- **Grounded drafting**: Pull verified numbers directly from the Experiment Ledger and verified citations from Evidence & Claims. Any unverified figure or missing citation is explicitly marked as pending/missing evidence rather than extrapolated.
- **Tables, formatting, and submission self-check**: Generate publication-ready comparison tables (LaTeX/Markdown/Word), standard formatted references (BibTeX/RIS), and a structured reviewer checklist inspecting logical gaps, baseline sufficiency, honest limitation disclosure, and text-table-figure consistency.

## 4. Non-Negotiable Guardrails

1. **Strict provenance and explicit abstention**: Every literature summary and numeric claim must jump back to its exact source passage or experiment record. When evidence is missing, the system must state that explicitly instead of filling gaps.
2. **Data privacy and IP protection**: Unpublished ideas, raw experimental data, core code, and manuscripts under review remain strictly isolated under existing project/asset access controls and air-gapped deployment options; private research data is never used to train external models.
3. **Human-in-the-Loop boundaries**: AI automates retrieval, synthesis, structured archiving, formatting, and grounded first drafts; researchers retain authority over scientific judgment, hypothesis selection, anomaly attribution, and final claims.

## 5. Phased Delivery Strategy (MVP-First)

Rather than building all disciplines and modalities simultaneously, delivery should focus on narrow, high-value vertical loops with open import/export interfaces:

| Phase | Priority | Focus | Core deliverable & user value |
|---|---|---|---|
| **Phase 0** | P0 | **UI simplification & workspace refocus** | Consolidate the 9-item top bar into 4 researcher spaces + Lab Hub, move `ProjectConfigPanel` into a Settings & Members Drawer for full-width workspaces, and decompose `ProjectSuperagentTab` into a focus-mode stage workspace. |
| **Phase 1** | P1 | **Stage 4 Experiment Ledger + Experiment-to-Manuscript flow** | Replace legacy Stage 4 comparison logic with an evidence-bearing Experiment Ledger (computational + wet-lab tracks) and automated table/metric flow into Stage 5 Results. Closes the "Read -> Experiment -> Write Results" loop and eliminates manual number transcription. |
| **Phase 2** | P2 | **Literature Matrix + Annotation-to-Hypothesis pipeline** | Add structured paper extraction (including tables/ablations), multi-paper Literature Matrix UI, and one-click promotion of highlights/annotations into Hypothesis Cards and Baseline targets. |
| **Phase 3** | P3 | **Unified Provenance Graph UI, Proposal Canvas & Publication Ecosystem** | Expose clickable bidirectional provenance across UI views (manuscript claim <-> experiment run / source passage), launch Stage 1 Proposal Canvas linked with lab resources, wire verified `bibliographic_metadata` to standard BibTeX/RIS import-export, and upgrade Stage 5 peer review into a structured submission checklist. |

For the concrete PR-by-PR engineering breakdown, see [2026-12-18-research-lifecycle-and-ui-plan.md](superpowers/plans/2026-12-18-research-lifecycle-and-ui-plan.md).

### Open Ecosystem Interfaces

- Support standard bibliographic interchange formats (**BibTeX**, **RIS**, **PDF** with verified metadata) to lower migration friction from existing reference managers.
- Keep execution extensibility modular via versioned `SKILL.md` skill packs so domain-specific parsers, experiment runners, and venue formatters can evolve independently of the core platform.

## 6. Cross-Phase Invariants

- Raw files and unauthorized content must never leave the local trust boundary without explicit user/admin configuration.
- Retrieval hits and provenance links must re-check current PostgreSQL access policies before display or model use.
- Generated artifacts (including prior manuscript drafts) remain excluded from primary empirical/literature corpora to prevent circular citation.
- All user-facing UI additions must provide `en-US` and `zh-CN` i18n keys with no hardcoded strings.
- Each phase requires its own focused design spec, migration plan (if schema changes), and regression test suite before implementation.
