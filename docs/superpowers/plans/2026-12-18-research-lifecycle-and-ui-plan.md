# Research Lifecycle & UI Simplification R&D Plan

> **Status:** Active engineering breakdown derived from [docs/research-lifecycle-roadmap.md](../../research-lifecycle-roadmap.md).
> **Strategy:** Deliver in vertical, independently shippable PR slices. Start with **Phase 0 (UI Simplification & Workspace Refocus)** so that Phase 1–3 capabilities land on a clean, low-friction interface instead of compounding visual clutter.

## Guiding Principles

1. **Progressive disclosure in UI**: Keep daily researcher workflows front and center (`Projects`, `Library`, `Assistant`); group lab-level operations (`Research Directions`, `People`, `Knowledge Governance`, `Resource Maintenance`, `Training`) and `Admin` cleanly without breaking any existing route URLs.
2. **Evidence-first engineering**: Never fabricate metrics, citations, or empirical runs; extend the `BASELINE_EXECUTION_v1` / `RESEARCH_STAGE_EXECUTION_v1` server-side verification pattern to Stage 4 and all downstream views.
3. **Zero permission or privacy regression**: Every new API endpoint, retrieval hit, and provenance jump re-checks PostgreSQL authorization; raw files stay local unless explicitly configured.
4. **Strict i18n and modularity**: All user-facing strings use `en-US` and `zh-CN` keys; decompose monolithic UI files rather than growing them further.

---

## Phase Overview & Milestone Gates

| Phase | Priority | Theme | Primary Outcome | Exit Gate |
|---|---|---|---|---|
| **Phase 0** | P0 | **UI Simplification & Workspace Refocus** | Slim top navigation, full-width Project Workspace (Config moved to Drawer), modularized stage-focused Research Flow | `npm run build` green, all routes preserved, 100% i18n parity, responsive check at 1280px & mobile |
| **Phase 1** | P1 | **Stage 4 Experiment Ledger & Experiment-to-Manuscript Flow** | Structured Experiment Ledger (computational + wet-lab tracks), anomaly checks, automated provenance-linked table flow into Stage 5 Results | New Stage 4 & Stage 5 integration tests passing, HTTP 409 gate for unverified experiment claims, legacy Stage 4 fallback retired cleanly |
| **Phase 2** | P2 | **Literature Matrix & Annotation-to-Hypothesis Pipeline** | Structured paper extraction (tables/ablations/limitations), multi-paper Literature Matrix UI, one-click annotation promotion into Hypothesis / Baseline objects | Extraction contract tests, access-controlled matrix queries, end-to-end highlight -> hypothesis ticket flow verified |
| **Phase 3** | P3 | **Bidirectional Provenance UI, Proposal Canvas & Publication Ecosystem** | Clickable Manuscript <-> Experiment / Source jumps, Stage 1 Proposal Canvas linked to Lab Resources, verified BibTeX/RIS import-export, structured submission checklist | Provenance jump API + UI audit, BibTeX/RIS round-trip tests, submission checklist tests green |

---

## Phase 0: UI Simplification & Workspace Refocus (P0)

### Diagnosis of Current Complexity

- **Global Header (`frontend/src/App.tsx`)**: 9 top-level menu items (`Home`, `Assistant`, `People`, `Research`, `Library`, `Maintenance`, `Knowledge Governance`, `Training`, `Admin`) compete with notifications, language switcher, user menu, and logout in one horizontal bar.
- **Project Workspace (`frontend/src/pages/ProjectHome.tsx`)**: `ProjectConfigPanel` (320–420px wide, containing an 8-row instructions editor and member list) stays permanently pinned on the right across every tab, consuming ~35% of horizontal viewport width.
- **Monolithic Research Flow (`frontend/src/components/project/ProjectSuperagentTab.tsx`, ~115 KB)**: Stacks summary header, stage pipeline, attention queue, all tickets, deep-research cards, scorecards, policy panel, and 5+ modals vertically on one canvas.

### Work Packages

#### P0-1: Global Navigation Consolidation (4 Primary Spaces + Lab Hub)
- **Target files**:
  - `frontend/src/App.tsx`
  - `frontend/src/locales/en-US.json`, `frontend/src/locales/zh-CN.json`
- **Changes**:
  - Consolidate the top horizontal menu from 9 flat entries into 4 clear researcher-first entries plus role-gated Admin:
    1. **Projects** (`/`)
    2. **Library** (`/library`)
    3. **Assistant** (`/assistant`)
    4. **Lab Hub** (dropdown submenu grouping `Research Directions` `/research`, `People` `/people`, `Knowledge Governance` `/knowledge-governance` with aggregated pending badge, `Resource Maintenance` `/maintenance`, and `Training` `/training`)
    5. **Admin** (existing dropdown, visible only to Admin/PI)
  - Keep all existing `<Route>` paths unchanged so deep links and bookmarks continue to work.
  - Ensure `selectedKeys` highlights the parent group accurately for nested routes (e.g., `/projects/:id` highlights `Projects`; `/resources/:id` highlights `Library`; `/training/*` highlights `Lab Hub`).
- **Verification**: `cd frontend && npm run build`; manual route-switching and mobile drawer check; verify pending governance badge rolls up onto `Lab Hub`.

#### P0-2: Project Workspace Full-Width Layout & Settings Drawer
- **Target files**:
  - `frontend/src/pages/ProjectHome.tsx`
  - `frontend/src/components/project/ProjectConfigPanel.tsx`
  - `frontend/src/locales/en-US.json`, `frontend/src/locales/zh-CN.json`
- **Changes**:
  - Remove the permanently pinned right-side `ProjectConfigPanel` column from `ProjectHome.tsx`, giving the main tab canvas 100% horizontal width.
  - Add a compact **"Settings & Members"** action button (showing `project.member_count` badge) in the `PageContainer` header that opens `ProjectConfigPanel` inside a clean `Drawer` (`width={480}`).
  - Add a compact 1-line project metadata strip under the title (research group tag, member count, quick "Open Assistant" & "Settings" actions) so essential context stays visible without wasting vertical/horizontal space.
  - Refine tab labels and structure to prepare cleanly for Phase 1 (`Experiments`) and Phase 2 (`Literature Matrix`) without overcrowding the tab bar (`Research Flow`, `Plans & Todos`, `Sessions`, `Materials`, `Activity`).
- **Verification**: `cd frontend && npm run build`; verify edit project config + member management work identically inside the Drawer for both `canManage=true` and read-only members.

#### P0-3: Modularize `ProjectSuperagentTab` into Focus-Mode Stage Workspace
- **Target files**:
  - `frontend/src/components/project/ProjectSuperagentTab.tsx` (decompose)
  - New sub-components under `frontend/src/components/project/superagent/`:
    - `StageStepperBar.tsx` (interactive 5-stage horizontal progress bar; clicking a stage filters/focuses that stage)
    - `AttentionBanner.tsx` (compact, high-signal strip for tickets requiring human action: `person / answer`, `person / wetlab`, `person / review`, `person / blocked`)
    - `TicketListCard.tsx` (clean scannable card showing status, stage badge, key metric/evidence badge, and single primary CTA)
    - `TicketDetailDrawer.tsx` (structured detail view with tabs: `Deliverable & Evidence`, `Thread`, `Execution Log & Trace` so technical traces stay out of the main canvas)
    - `PolicyDrawer.tsx` (move proactive policy & enabled skill-packs configuration into a secondary drawer triggered from a compact "Automation Policy" button)
- **Changes**:
  - Replace the vertical wall of cards with a **Focus Mode**: top compact 5-stage stepper + conditional Attention Banner + focused stage ticket list + slide-over detail drawer.
  - Keep secondary/diagnostic details (`agent_trace`, `execution_log_json`, raw JSON manifests, proactive rules) tucked inside dedicated tabs or drawers rather than expanded inline by default.
  - Preserve every existing API call, deep link (`?ticket=...&stage=...`), modal workflow (research question, wet-lab upload, next round, retry baseline/stage), and critic/peer-review badge.
- **Verification**: `cd frontend && npm run build`; smoke test Stage 1–5 deep links, ticket creation, approval, retry, and drawer tabs; verify no regression in existing backend superagent tests.

---

## Phase 1: Stage 4 Experiment Ledger & Experiment-to-Manuscript Flow (P1)

### Goal

Upgrade Stage 4 (`experiment_iteration`) from legacy synthetic/hardcoded baseline comparisons (`8.2` defaults and automatic `Verified (Pass)` rows in `backend/app/services/superagent_service.py`) into a real, evidence-bearing **Experiment Ledger**, and wire its verified outputs directly into Stage 5 (`manuscript_writing`).

### Work Packages

#### P1-1: Experiment Ledger Domain Model & Migration
- **Target files**:
  - New model: `backend/app/models/experiment_run.py` (or `experiment_ledger.py`)
  - Register in `backend/app/models/__init__.py`
  - Alembic migration under `backend/alembic/versions/`
  - Schemas: `backend/app/schemas/experiment_ledger.py`
- **Data Model**:
  - `ExperimentRun` table (indexed on `project_id`, `ticket_id`, `protocol_object_id`, `parent_run_id`, `created_by`):
    - `id`, `project_id`, `ticket_id`, `round_number`, `track` (`computational` | `wetlab`)
    - `hypothesis_object_id` (FK -> `research_objects.id`, nullable), `protocol_object_id` (FK -> `research_objects.id`, nullable), `baseline_object_id` (FK -> `research_objects.id`, nullable)
    - `title`, `status` (`planned` | `running` | `completed` | `failed` | `invalidated`)
    - `config_json` (computational: `repo_ref`, `commit_sha`, `script_path`, `hyperparameters`, `dataset_version`, `seed`; wet-lab: `protocol_version`, `batch_id`, `reagents`, `equipment`, `conditions`)
    - `metrics_json` (structured array of `{metric_name, value, unit, sample_id, split_or_condition, baseline_value, delta, is_primary}`)
    - `anomalies_json` (automated flags: `statistical_warning`, `possible_overfitting`, `data_leakage_risk`, `batch_effect_risk`, `missing_control`, with evidence note)
    - `artifacts_json` (governed `asset_id` list: scripts, raw CSV/JSON observations, logs, generated plots + SHA-256 hashes)
    - `provenance_json` (`source_type`: `codex_execution` | `authenticated_upload`, `submitted_by`, `submitted_at`, `execution_id`, `input_manifest_hash`)
    - `failure_log` (text, optional error log + root-cause diagnosis)
- **Verification**: Reversible Alembic `upgrade head` / `downgrade -1`; unit tests for model constraints and cascade behavior.

#### P1-2: Evidence-Bearing Stage 4 Execution Service (Dual-Track)
- **Target files**:
  - New service: `backend/app/services/experiment_ledger_service.py`
  - Update: `backend/app/services/superagent_service.py` (replace hardcoded `8.2` / synthetic fallback paths)
  - Update: `backend/app/api/superagent.py` (add ledger endpoints + `retry-experiment`)
- **Behavior**:
  - **Computational track (`EXPERIMENT_EXECUTION_v1`)**: Mirrors `BASELINE_EXECUTION_v1` — exports authorized baseline/protocol/data manifest into `tickets/{ticket_id}/experiment/{execution_id}/`, invokes Codex runtime to run the real experiment/evaluation script, validates unmodified inputs, checks script execution event, ingests `outputs/observations.json` + logs + charts as governed assets, and creates an `ExperimentRun` record. Failed runs record `failure_log` and diagnostic hints without faking success.
  - **Wet-lab / Engineering track**: Replaces synthetic CSV fallback in `_parse_wetlab_measurements` — strictly validates uploaded CSV/JSON or structured form rows against the active protocol's required columns/controls, records `authenticated_upload` provenance, rejects empty/synthetic fallbacks with explicit `422` validation errors, and persists an `ExperimentRun`.
  - **Cross-run analysis & anomaly checks**: Compares metrics against the **actual approved Stage 2 baseline value** (never hardcoded `8.2`) and prior `ExperimentRun` rounds; flags missing controls, extreme train/val gaps, batch variance anomalies, or small-sample warnings.
  - **Approval gate**: `approve_ticket_deliverable` returns HTTP `409` if a Stage 4 ticket has no completed, evidence-backed `ExperimentRun`.
- **API Endpoints**:
  - `GET /api/v1/projects/{project_id}/experiments` (filter by track, status, hypothesis, round)
  - `POST /api/v1/projects/{project_id}/tickets/{ticket_id}/experiments` (create/log wet-lab or computational run)
  - `GET /api/v1/projects/{project_id}/experiments/compare?run_ids=...` (structured cross-run comparison matrix)
  - `POST /api/v1/projects/{project_id}/tickets/{ticket_id}/retry-experiment`
- **Verification**: `pytest tests/test_experiment_ledger.py tests/test_research_superagent.py tests/test_research_stage_execution.py` covering both tracks, failure attribution, anomaly flags, HTTP 409 gating, and authorization boundaries.

#### P1-3: Automatic Experiment-to-Manuscript Results Flow (Stage 4 -> Stage 5)
- **Target files**:
  - `backend/app/services/research_stage_execution.py`
  - `backend/app/services/manuscript_export_service.py`
- **Changes**:
  - Admit approved `ExperimentRun` records directly into Stage 5's `evidence.json` catalog as first-class `empirical_record` entries (carrying `run_id`, `round_number`, `config_summary`, exact `metrics_json`, and `artifact_asset_ids`).
  - Add server-side **Grounded Table Builder**: generates reproducible Markdown and LaTeX comparison tables directly from selected `ExperimentRun` + Stage 2 `baseline_result` records, attaching provenance tags (`[EXP:run_id]` / `[BL:obj_id]`) to every row/cell so Stage 5 Results drafting never manually transcribes numbers.
  - Enforce claim-audit rule: any numeric claim in Results referencing an experiment must match a value in the admitted `ExperimentRun` metrics; unverified claims are explicitly flagged `[UNVERIFIED]`.
- **Verification**: Tests confirming real `ExperimentRun` metrics flow into Stage 5 draft + LaTeX/Markdown tables and pass numeric claim audit, while altered/fabricated numbers are rejected.

#### P1-4: Experiment Ledger Frontend Surface
- **Target files**:
  - New tab/component: `frontend/src/components/project/ProjectExperimentsTab.tsx`
  - New sub-components: `ExperimentRunDrawer.tsx`, `ExperimentComparisonTable.tsx`, `WetlabUploadModal.tsx` (replacing inline modal in `ProjectSuperagentTab`)
  - Update: `frontend/src/pages/ProjectHome.tsx`, `frontend/src/locales/{en-US,zh-CN}.json`
- **Changes**:
  - Add clean **Experiments** view in Project Workspace: filterable table of runs (Round, Track, Hypothesis/Protocol link, Primary Metric vs. Baseline Delta, Anomaly tags, Status).
  - Multi-select runs to open side-by-side **Comparison Table** with one-click **"Copy as LaTeX / Markdown Table"** (with provenance metadata).
  - Structured Run Detail Drawer showing config/hyperparameters (or protocol/batch/reagents), raw observation artifact links, failure diagnostics, and linked Stage 4/5 tickets.
- **Verification**: `cd frontend && npm run build`; end-to-end UI flow from logging a wet-lab/computational run -> comparing rounds -> verifying numbers appear in Stage 5 deliverable.

---

## Phase 2: Literature Matrix & Annotation-to-Hypothesis Pipeline (P2)

### Goal

Upgrade literature reading from single-PDF storage + RAG Q&A into structured multi-paper synthesis and direct reading-to-experiment handoff.

### Work Packages

#### P2-1: Structured Paper Extraction Schema (Tables, Ablations, Claims)
- **Target files**:
  - `backend/app/services/extraction_service.py`
  - `backend/app/schemas/extraction.py`
  - `backend/app/models/source.py` (or dedicated `source_structured_card` JSON/table)
- **Changes**:
  - Define `PaperStructuredCard` schema: `problem`, `core_method`, `assumptions`, `datasets`, `baselines`, `metrics` (structured rows with value/unit/table_ref), `ablation_findings`, `compute_or_resource_cost`, `limitations`, each backed by `page_number` + verbatim `quote` verified against parsed source text.
  - Extend `extraction_service.py` to parse Markdown tables produced by `marker`/PPS and extract structured ablation/result rows without fabricating missing fields (`null` / `"not_reported"`).
  - Re-authorize every source revision before extraction or display.
- **Verification**: Unit tests on PDF/Markdown table extraction, verbatim quote validation, and missing-field abstention.

#### P2-2: Multi-Paper Literature Matrix API & Frontend View
- **Target files**:
  - Backend: `backend/app/api/sources.py` (or `backend/app/api/literature_matrix.py`), `backend/app/services/literature_matrix_service.py`
  - Frontend: `frontend/src/components/library/LiteratureMatrixModal.tsx` or `ProjectLiteratureMatrix.tsx` (accessible from Project `Materials` tab and `Library.tsx`)
  - Locales: `en-US.json`, `zh-CN.json`
- **Changes**:
  - API `POST /api/v1/projects/{project_id}/literature-matrix` accepts selected authorized `source_ids` and returns a normalized comparison matrix (rows = papers, columns = Problem / Method / Datasets / Baselines / Key Metrics / Ablations / Compute / Limitations) plus AI-assisted **Gap Clues** (strictly citing cell provenance, e.g., "Validated on Dataset A, absent on Dataset B").
  - Frontend matrix table with column toggles, cell click -> source passage preview drawer, and export to CSV/Markdown.
- **Verification**: Authorization tests (unauthorized sources rejected), matrix rendering & CSV/Markdown export tests.

#### P2-3: One-Click Annotation-to-Hypothesis / Baseline Promotion
- **Target files**:
  - Backend: `backend/app/api/sources.py` (annotation endpoints), `backend/app/services/research_object_service.py` (or `research_objects.py` router)
  - Frontend: `frontend/src/components/library/PdfTextAnnotationReader.tsx`, `frontend/src/pages/ResourcePreview.tsx`
- **Changes**:
  - Add endpoint `POST /api/v1/sources/{source_id}/annotations/{annotation_id}/promote` allowing a user to promote a highlight/annotation directly into a project-scoped `ResearchObject` (`hypothesis`, `baseline_scheme`, or `experiment_idea`) while automatically recording a `ResearchObjectRelation` + exact `source_id` / `revision_id` / `page` / `quote` provenance.
  - Add a compact floating action menu on highlights in `PdfTextAnnotationReader.tsx`: **"Promote to Hypothesis Card"** / **"Save as Baseline Reference"** (picking target project).
- **Verification**: Backend provenance & permission tests; frontend build and promotion workflow check.

---

## Phase 3: Bidirectional Provenance UI, Proposal Canvas & Publication Ecosystem (P3)

### Goal

Turn OpenColab's backend trustworthiness into a visible, clickable everyday workflow across all stages, and connect seamlessly to standard academic publishing tools.

### Work Packages

#### P3-1: Unified Provenance Graph API & Clickable UI Jumps
- **Target files**:
  - Backend: `backend/app/api/research_objects.py` (or `backend/app/api/provenance.py`), `backend/app/services/provenance_service.py`
  - Frontend: `frontend/src/components/project/ProvenanceDrawer.tsx`, updates in Stage 5 manuscript viewer and `ResourcePreview.tsx`
- **Changes**:
  - Provide `GET /api/v1/projects/{project_id}/provenance/{entity_type}/{entity_id}` returning upstream origins (source passages, baseline objects, protocol objects, experiment runs) and downstream dependents (hypotheses, experiments, manuscript blocks), filtered by current PostgreSQL permissions.
  - Render inline provenance chips (`[LIT-1]`, `[BL-2]`, `[EXP-R2]`) inside Stage 5 manuscript blocks and tables: clicking opens `ProvenanceDrawer` showing the exact source quote/page or Experiment Run metrics/script, with one-click deep-link jump.
  - Show reverse links ("Cited by 2 hypotheses, 1 manuscript section") inside `ResourcePreview.tsx` and `ExperimentRunDrawer.tsx`.
- **Verification**: Permission-revocation provenance tests (revoked source shows redacted placeholder, never leaks content); UI jump smoke tests.

#### P3-2: Stage 1 Research Proposal Canvas Linked to Lab Resources
- **Target files**:
  - Backend: `backend/app/schemas/superagent.py`, `backend/app/services/superagent_service.py`, integration with `research_direction_service.py` and `resource_catalog_service.py`
  - Frontend: `frontend/src/components/project/superagent/ProposalCanvasCard.tsx`
- **Changes**:
  - Upgrade Stage 1 `ResearchQuestionCreateRequest` and UI modal into a structured **Research Proposal Canvas**: Core Scientific Question, Testable Hypotheses, Expected Contributions, Feasibility Check (auto-pulling accessible lab datasets, code repos, GPUs, and related `ResearchDirection` entries), Risks, and Plan B.
  - Allow promoted Literature Matrix gaps and Annotation Hypothesis Cards (from Phase 2) to pre-populate the canvas.
- **Verification**: API tests verifying lab-resource feasibility context respects access policies; frontend canvas creation & edit tests.

#### P3-3: Verified BibTeX/RIS Ecosystem & Structured Submission Self-Check
- **Target files**:
  - Backend: `backend/app/services/bibliographic_metadata_service.py`, `backend/app/services/manuscript_export_service.py`, `backend/app/services/research_stage_execution.py`
  - Frontend: `frontend/src/pages/Library.tsx`, `frontend/src/components/project/ResearchScorecards.tsx`
- **Changes**:
  - **BibTeX / RIS Import & Export**: Support bulk BibTeX/RIS import into Library (creating bibliographic entries ready for PDF attachment) and upgrade Stage 5 BibTeX export to emit verified `@article` / `@inproceedings` entries whenever `bibliographic_metadata` is verified, falling back strictly to `@misc` for unverified local sources (never fabricating authors/DOIs).
  - **Submission Self-Check Checklist**: Upgrade `_run_stage5_peer_review` from free-form advisory text into a structured checklist evaluating: (1) Claim-to-evidence coverage, (2) Baseline sufficiency, (3) Text-vs-Table-vs-Figure numeric consistency, (4) Honest limitation disclosure, and (5) Venue formatting readiness, each item linking directly to affected manuscript blocks.
- **Verification**: BibTeX/RIS parser and export round-trip tests; no-fabrication test when metadata is incomplete; structured checklist contract tests.

---

## Execution Rhythm & Verification Standard

Every PR slice (`P0-1` through `P3-3`) follows the same discipline:

1. **Small, reviewable PRs**: One work package per branch/PR (`feat/ui-nav-consolidation`, `feat/stage4-experiment-ledger`, etc.).
2. **Backend tests**: Run targeted `pytest` suites using `backend/.venv/bin/python` with explicit SQLite engine disposal when needed.
3. **Frontend verification**: Run `cd frontend && npm run build` and check both `en-US` and `zh-CN` locales.
4. **Pre-commit**: Run `pre-commit run` before committing; use Conventional Commits.
