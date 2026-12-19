# 全链路科研助手与界面简化研发拆解计划

> **状态说明：** 基于 [docs/research-lifecycle-roadmap.zh-CN.md](../../research-lifecycle-roadmap.zh-CN.md) 拆解的可执行研发计划。英文主文档见 [2026-12-18-research-lifecycle-and-ui-plan.md](2026-12-18-research-lifecycle-and-ui-plan.md)。
> **推进策略：** 按可独立验收、可小步合入的垂直切片（PR Slice）推进。**先做 Phase 0（界面简化与工作区聚焦）**，把顶部导航、项目工作区宽度和 115KB 的巨型组件理顺，再往里落 Phase 1–3 的新能力，避免在已经偏复杂的界面上继续堆叠负担。

## 核心研发原则

1. **界面渐进披露（Progressive Disclosure）**：把科研人员每天高频使用的入口（`项目工作区`、`文献与资料库`、`科研助手`）放在一级视觉中心；把实验室运营与治理能力（`研究方向`、`人员`、`知识治理`、`资源维护`、`培训`）和`系统管理`收敛归组，同时**保留所有现有路由 URL 不变**，确保零断链。
2. **证据优先工程纪律**：绝不伪造指标、引文或实验记录；将 Stage 2/3/5 已验证的证据契约与服务端校对机制延续到 Stage 4 及后续视图。
3. **权限与隐私零回退**：所有新增接口、检索命中与血缘跳转必须按 PostgreSQL 当前权限重新校验；原始文件默认留在本地。
4. **严格双语与组件模块化**：所有新增 UI 文案提供 `en-US` / `zh-CN` i18n Key；借本次重构拆分大文件，避免组件继续膨胀。

---

## 阶段总览与里程碑门禁

| 阶段 | 优先级 | 主题 | 核心交付结果 | 验收门禁 |
|---|---|---|---|---|
| **Phase 0** | P0 | **界面简化与工作区聚焦** | 精简全局顶部导航、释放项目工作区全宽（配置与成员迁入抽屉）、拆分 `ProjectSuperagentTab` 为聚焦式阶段视图 | `npm run build` 通过、旧路由全部兼容、中英文 i18n 完整、1280px 笔记本与移动端布局验证通过 |
| **Phase 1** | P1 | **Stage 4 实验账本 + 实验结果自动回流论文** | 结构化 Experiment Ledger（计算 + 湿实验双轨）、异常提示、实验数据自动生成带出处表格回流 Stage 5 | Stage 4/5 集成测试通过、缺证实验审批返回 HTTP 409、移除硬编码 `8.2` 与伪造兜底数据 |
| **Phase 2** | P2 | **文献横向对比矩阵 + 批注直转假设/基线** | 论文表格/消融/局限性结构化抽取、多篇对比矩阵 UI、阅读批注一键沉淀为假设卡或基线对象 | 抽取契约测试、矩阵鉴权测试、高亮 -> 假设对象端到端链路验证通过 |
| **Phase 3** | P3 | **双向血缘可视化、立项画布与投稿生态** | 稿件 <-> 实验记录/文献原文点击双向跳转、联动实验室资源的 Stage 1 立项画布、标准 BibTeX/RIS 导入导出、结构化投稿自检清单 | 权限撤销脱敏血缘测试、BibTeX/RIS 往返测试、投稿清单契约测试全部通过 |

---

## Phase 0：界面简化与工作区聚焦（P0）

### 当前界面复杂度的根因诊断

- **全局导航过载（`frontend/src/App.tsx`）**：顶部深色导航栏平铺了 9 个一级菜单（`首页`、`助手`、`人员`、`研究方向`、`资料库`、`资源维护`、`知识治理`、`培训`、`管理`），再加上通知铃铛、语言切换、用户菜单、退出按钮，在常规笔记本屏幕下极易拥挤或折叠，新用户很难分清高频研究区和实验室治理区。
- **项目工作区宽度被长期挤压（`frontend/src/pages/ProjectHome.tsx`）**：`ProjectConfigPanel`（宽 320–420px，含 8 行项目指令输入框与成员管理卡片）在项目内所有 Tab 下都常驻右侧，吃掉约 35% 的横向有效工作区，但用户日常做研究时极少频繁修改项目配置。
- **核心工作区组件过重（`frontend/src/components/project/ProjectSuperagentTab.tsx`，约 115 KB）**：单文件纵向堆叠了概览头、五阶段流水线、待办提醒、全部工单、深度研究卡片、评审打分卡、自动化策略卡以及 5 个以上弹窗，视觉层级和信息密度过高。

### 任务拆解

#### P0-1：全局导航收敛（4 大核心空间 + 实验室中心）
- **涉及文件**：
  - `frontend/src/App.tsx`
  - `frontend/src/locales/en-US.json`、`frontend/src/locales/zh-CN.json`
- **改动要点**：
  - 将顶部 9 个平铺菜单收敛为面向科研日常的 4 个清晰入口 + 角色受控的管理入口：
    1. **项目（Projects）**（`/`）
    2. **资料库（Library）**（`/library`）
    3. **科研助手（Assistant）**（`/assistant`）
    4. **实验室中心（Lab Hub）**（下拉分组，聚合：`研究方向 /research`、`成员目录 /people`、`知识治理 /knowledge-governance` 并汇总待审角标、`资源维护 /maintenance`、`培训 /training`）
    5. **系统管理（Admin）**（保留现有角色可见逻辑）
  - 保留所有既有 `<Route>` 路径，确保已有收藏夹、通知跳转与深链接完全兼容。
  - 修正高亮逻辑：如 `/projects/:id` 高亮“项目”、`/resources/:id` 高亮“资料库”、`/training/*` 高亮“实验室中心”。
- **验收标准**：`cd frontend && npm run build` 通过；桌面端与移动端 Drawer 切换顺畅；待处理知识治理数量正确汇总展示在“实验室中心”角标上。

#### P0-2：项目工作区全宽释放与“设置与成员”抽屉化
- **涉及文件**：
  - `frontend/src/pages/ProjectHome.tsx`
  - `frontend/src/components/project/ProjectConfigPanel.tsx`
  - `frontend/src/locales/en-US.json`、`frontend/src/locales/zh-CN.json`
- **改动要点**：
  - 移除 `ProjectHome.tsx` 右侧常驻的 `ProjectConfigPanel` 栏，让主工作区获得 100% 横向空间。
  - 在 `PageContainer` 顶部操作区增加紧凑的**“项目设置与成员”**按钮（附带成员人数标记），点击后以右侧 `Drawer`（`width={480}`）承接原 `ProjectConfigPanel` 的完整配置与成员管理能力。
  - 在标题下方增加一行轻量项目摘要条（所属研究组、成员数、快捷打开助手/设置），兼顾信息可见与画面清爽。
  - 梳理项目内 Tab 命名与顺序，为 Phase 1（`实验账本`）与 Phase 2（`文献矩阵`）预留自然落位（`研究流程`、`计划与待办`、`会话`、`项目资料`、`动态`）。
- **验收标准**：`cd frontend && npm run build` 通过；管理员与只读成员在 Drawer 中查看/编辑项目信息与成员列表行为与原版一致。

#### P0-3：拆分 `ProjectSuperagentTab` 为聚焦式阶段工作台
- **涉及文件**：
  - 拆分 `frontend/src/components/project/ProjectSuperagentTab.tsx`
  - 新建模块化子组件目录 `frontend/src/components/project/superagent/`：
    - `StageStepperBar.tsx`（顶部紧凑五阶段进度条，点击任意阶段即切换聚焦视图）
    - `AttentionBanner.tsx`（顶部条件式高亮条，集中承接需要人工拍板/上传/审批的工单：`person / answer`、`person / wetlab`、`person / review`、`person / blocked`）
    - `TicketListCard.tsx`（轻量可扫读的工单卡片：状态、阶段标签、关键证据/指标摘要、唯一主操作按钮）
    - `TicketDetailDrawer.tsx`（滑出式详情抽屉，内部拆为 `交付物与证据`、`讨论串`、`执行日志与轨迹` 三个子标签，把冗长的 trace 与原始日志移出主画布）
    - `PolicyDrawer.tsx`（将自动化策略规则与技能包开关收敛到次级抽屉，由顶部“自动化策略”按钮触发）
- **改动要点**：
  - 将“所有阶段所有卡片一屏全铺”改为**聚焦模式（Focus Mode）**：顶部五阶段进度条 + 待处理提醒条 + 当前选中阶段的清晰列表 + 详情抽屉。
  - 完整保留现有全部 API 交互、深链接（`?ticket=...&stage=...`）、审批/重试/上传弹窗与评审角标。
- **验收标准**：`cd frontend && npm run build` 通过；Stage 1–5 切换、深链接定位、发起问题、审批、重试、查看 Trace 均无回归。

---

## Phase 1：Stage 4 实验账本与实验结果自动回流（P1）

### 目标

彻底升级 Stage 4（`experiment_iteration`），移除 `backend/app/services/superagent_service.py` 中遗留的硬编码基线（`8.2`）与合成兜底行（`Verified (Pass)`），建设真正带证据契约的**实验账本（Experiment Ledger）**，并打通到 Stage 5 论文结果章节的自动回流。

### 任务拆解

#### P1-1：Experiment Ledger 数据模型与数据库迁移
- **涉及文件**：
  - 新建模型：`backend/app/models/experiment_run.py`（并在 `backend/app/models/__init__.py` 注册）
  - 新增 Alembic 迁移脚本：`backend/alembic/versions/`
  - 新建 Schema：`backend/app/schemas/experiment_ledger.py`
- **模型核心字段**：
  - `ExperimentRun`（按 `project_id`、`ticket_id`、`protocol_object_id`、`parent_run_id`、`created_by` 建索引）：
    - `track`（`computational` | `wetlab`）、`round_number`、`status`（`planned` | `running` | `completed` | `failed` | `invalidated`）
    - 关联对象外键：`hypothesis_object_id`、`protocol_object_id`、`baseline_object_id`
    - `config_json`（计算侧：`repo_ref`、`commit_sha`、`script_path`、`hyperparameters`、`dataset_version`、`seed`；湿实验侧：`protocol_version`、`batch_id`、`reagents`、`equipment`、`conditions`）
    - `metrics_json`（结构化指标数组：`metric_name`、`value`、`unit`、`sample_id`、`split_or_condition`、`baseline_value`、`delta`、`is_primary`）
    - `anomalies_json`（自动异常标签：显著性提醒、过拟合风险、数据泄露风险、批次效应、缺对照组及依据）
    - `artifacts_json`（关联受控 `asset_id` 与 SHA-256：脚本、原始 CSV/JSON 观测、日志、图表）
    - `provenance_json`（`codex_execution` | `authenticated_upload`、`submitted_by`、`submitted_at`、`execution_id`、`input_manifest_hash`）
    - `failure_log`（报错日志与归因建议）
- **验收标准**：Alembic 正向升级与回滚均通过；模型约束与级联单元测试通过。

#### P1-2：双轨 Stage 4 证据执行服务与 API
- **涉及文件**：
  - 新建服务：`backend/app/services/experiment_ledger_service.py`
  - 重构：`backend/app/services/superagent_service.py`（移除硬编码 `8.2` 及伪造兜底行）
  - 扩展路由：`backend/app/api/superagent.py`
- **关键能力**：
  - **计算/AI 轨（`EXPERIMENT_EXECUTION_v1`）**：沿用 `BASELINE_EXECUTION_v1` 契约，向 `tickets/{ticket_id}/experiment/{execution_id}/` 导出受权基线、方案与数据清单，通过 Codex 沙箱执行真实脚本，校验输入未篡改与脚本执行事件，将 `outputs/observations.json`、日志和图表归档为受控资产并落库 `ExperimentRun`；失败时保留报错日志与排查提示，不伪造成功。
  - **湿实验/工程轨**：严格校验上传 CSV/JSON 或表单数据是否符合 Protocol 必填列与对照组要求，记录 `authenticated_upload` 溯源；缺数据直接返回 `422`，彻底移除合成样本兜底。
  - **跨轮次对比与异常归因**：对比对象严格取自已审批的 Stage 2 真实基线值与上一轮 `ExperimentRun`，自动检测缺对照组、极端过拟合/指标跳变或批次异常。
  - **审批门禁**：无有效完成态 `ExperimentRun` 的 Stage 4 工单审批返回 HTTP `409`。
- **新增接口**：
  - `GET /api/v1/projects/{project_id}/experiments`
  - `POST /api/v1/projects/{project_id}/tickets/{ticket_id}/experiments`
  - `GET /api/v1/projects/{project_id}/experiments/compare?run_ids=...`
  - `POST /api/v1/projects/{project_id}/tickets/{ticket_id}/retry-experiment`
- **验收标准**：`pytest tests/test_experiment_ledger.py tests/test_research_superagent.py tests/test_research_stage_execution.py` 覆盖双轨执行、报错归因、异常告警、409 门禁与越权隔离。

#### P1-3：实验账本自动回流 Stage 5 论文结果章节
- **涉及文件**：
  - `backend/app/services/research_stage_execution.py`
  - `backend/app/services/manuscript_export_service.py`
- **关键能力**：
  - 将已审批的 `ExperimentRun` 直接作为一等 `empirical_record` 注入 Stage 5 `evidence.json`。
  - 服务端内置**可溯源对比表生成器（Grounded Table Builder）**：直接从选定 `ExperimentRun` 与 Stage 2 基线生成规范 Markdown / LaTeX 对比表，单元格携带 `[EXP:run_id]` / `[BL:obj_id]` 溯源锚点，杜绝手工抄表。
  - 强化数值核验：Results 章节中所有实验数字必须命中已准入 `ExperimentRun` 指标，未经验证的数值显式标注 `[UNVERIFIED]`。
- **验收标准**：端到端测试验证真实实验数据自动流入稿件与表格且通过核验，篡改数字会被拦截。

#### P1-4：实验账本前端视图
- **涉及文件**：
  - 新建：`frontend/src/components/project/ProjectExperimentsTab.tsx`、`ExperimentRunDrawer.tsx`、`ExperimentComparisonTable.tsx`、`WetlabUploadModal.tsx`
  - 更新：`frontend/src/pages/ProjectHome.tsx`、`frontend/src/locales/{en-US,zh-CN}.json`
- **关键能力**：
  - 项目内新增清晰独立的**实验账本**视图：按轮次/轨道/假设筛选，展示主指标与基线差值、异常提示标签、运行状态。
  - 支持勾选多组实验生成横向对比表，并一键复制带出处的 **LaTeX / Markdown 表格**。
  - 详情抽屉清晰展示超参或试剂/设备批次、原始观测文件链接、报错排查信息与关联工单。
- **验收标准**：`cd frontend && npm run build` 通过；完成“记录实验 -> 多轮对比 -> 导出表格 / 进入 Stage 5”全流程验证。

---

## Phase 2：文献横向对比矩阵与批注直转假设（P2）

### 目标

把读论文从“单篇 PDF 存储 + 问答”升级为“多篇结构化吸收、横向找 Gap、批注直通实验”。

### 任务拆解

#### P2-1：论文多模态结构化抽取契约（表格/消融/局限性）
- **涉及文件**：`backend/app/services/extraction_service.py`、`backend/app/schemas/extraction.py`、`backend/app/models/source.py`
- **关键能力**：定义 `PaperStructuredCard`（问题、核心方法、关键假设、数据集、基线、结构化指标表、消融发现、算力/资源成本、局限性），每条必须附带页码与原文引文校对；缺失信息明确输出 `not_reported` 而不脑补。

#### P2-2：多篇文献横向对比矩阵（Literature Matrix）API 与视图
- **涉及文件**：`backend/app/services/literature_matrix_service.py`、`backend/app/api/sources.py`、`frontend/src/components/library/LiteratureMatrixModal.tsx`（或项目内矩阵视图）
- **关键能力**：勾选多篇受权论文一键生成横向对比表，输出带单元格出处的 Gap 线索（如“方法 X 在 A 数据集有效但缺 B 场景验证”），支持点击单元格查看原文以及导出 CSV/Markdown。

#### P2-3：阅读批注一键转假设卡 / 基线目标
- **涉及文件**：`backend/app/api/sources.py`、`frontend/src/components/library/PdfTextAnnotationReader.tsx`、`frontend/src/pages/ResourcePreview.tsx`
- **关键能力**：新增 `POST /api/v1/sources/{source_id}/annotations/{annotation_id}/promote`，阅读器内高亮批注悬浮菜单支持一键转为项目内的 `hypothesis` / `baseline_scheme` / `experiment_idea` 对象，并自动写入来源版本、页码与原文引文血缘。

---

## Phase 3：双向血缘可视化、立项画布与投稿生态（P3）

### 目标

把后端严密的溯源校验转化为前端肉眼可见的“点击直达原文/实验”体验，并补齐选题起点与论文投稿最后一公里。

### 任务拆解

#### P3-1：统一血缘图谱接口与前端双向跳转
- **涉及文件**：`backend/app/services/provenance_service.py`、`backend/app/api/research_objects.py`、`frontend/src/components/project/ProvenanceDrawer.tsx`
- **关键能力**：提供 `GET /api/v1/projects/{project_id}/provenance/{entity_type}/{entity_id}` 查询上下游血缘（受当前权限过滤）；在 Stage 5 稿件内渲染可点击溯源标签（`[LIT-1]`、`[BL-2]`、`[EXP-R2]`），点击直接展开原文或实验指标，同时在文献预览与实验抽屉中展示“被哪些假设/论文段落引用”。

#### P3-2：联动实验室资源的 Stage 1 立项画布（Proposal Canvas）
- **涉及文件**：`backend/app/schemas/superagent.py`、`backend/app/services/superagent_service.py`、`frontend/src/components/project/superagent/ProposalCanvasCard.tsx`
- **关键能力**：升级 Stage 1 研究问题表单为结构化立项画布（核心科学问题、可验证假设、预期贡献、基于实验室已登记数据集/仓库/GPU 与 `ResearchDirection` 的可行性评估、风险与 Plan B），支持直接引入 Phase 2 沉淀的 Gap 与假设卡。

#### P3-3：标准 BibTeX/RIS 生态与结构化投稿自检清单
- **涉及文件**：`backend/app/services/bibliographic_metadata_service.py`、`backend/app/services/manuscript_export_service.py`、`backend/app/services/research_stage_execution.py`、`frontend/src/components/project/ResearchScorecards.tsx`
- **关键能力**：支持 BibTeX/RIS 批量导入资料库；Stage 5 导出优先使用已核验 `bibliographic_metadata` 生成标准 `@article`/`@inproceedings` 条目（未核验仍严格退回 `@misc`，绝不编造作者/DOI）；将审稿辅助升级为逐项核验清单（证据覆盖度、基线充分性、图表与正文数值一致性、局限性披露、排版就绪度）。

---

## 执行节奏与质量标准

每个切片（`P0-1` 至 `P3-3`）均按统一工程规范交付：
1. **独立小 PR**：每次只落地一个工作包，便于评审与回滚。
2. **后端回归验证**：使用 `backend/.venv/bin/python` 运行对应 `pytest` 测试集。
3. **前端构建与双语检查**：运行 `cd frontend && npm run build`，同步检查 `en-US` 与 `zh-CN` 展示效果。
4. **提交前检查**：运行 `pre-commit run`，遵循 Conventional Commits 规范。
