"""Structured paper extraction and multi-paper Literature Matrix service.

Parses authorized project sources (Markdown/extracted text + chunks) into
strictly provenance-anchored structured fields (never fabricating missing
values) and synthesizes horizontal comparison matrices and gap clues.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.governance import Capability
from app.models.asset_revision import AssetRevision
from app.models.research_asset import ProjectAssetLink, ResearchAsset
from app.models.source import Chunk, Source
from app.models.trace import SourceExtraction
from app.models.user import User
from app.schemas.literature_matrix import (
    EvidenceQuoteSchema,
    ExtractedTableSchema,
    LiteratureGapClueSchema,
    LiteratureMatrixResponse,
    LiteratureMatrixRowSchema,
    StructuredFieldSchema,
)
from app.services.access_policy_service import AccessContext, authorize_asset

_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")
_METRIC_RE = re.compile(
    r"\b(?:accuracy|acc|f1(?:-score)?|roc-auc|auroc|auc|precision|recall|bleu|rouge(?:-[12l])?|"
    r"rmse|mae|mse|perplexity|ppl|mic|ic50|latency|throughput|map|ndcg|psnr|ssim|iou)\b"
    r"[^.\n;]{0,60}?\d+(?:\.\d+)?%?",
    re.IGNORECASE,
)
_DATASET_PATTERNS = re.compile(
    r"\b(?:ImageNet|CIFAR-?(?:10|100)|MNIST|COCO|SQuAD|GLUE|SuperGLUE|MMLU|GSM8K|HumanEval|"
    r"OGB-?[A-Za-z0-9_-]+|PubMedQA|BioASQ|MIMIC-?(?:III|IV)|TCGA|PDB|UniProt|ChEMBL|QM9|ZINC|"
    r"WikiText-?\d*|C4|OpenWebText|MATH|ARC|HellaSwag|WMT\d*|LibriSpeech|Kinetics|ScanNet)\b",
    re.IGNORECASE,
)
_DATASET_CONTEXT_RE = re.compile(
    r"\b(?:dataset|benchmark|corpus|cohort)\s+(?:named\s+|called\s+)?([A-Z][A-Za-z0-9_-]{2,30})",
)
_BASELINE_CONTEXT_RE = re.compile(
    r"\b(?:compared\s+(?:against|with|to)|outperforms?|baseline[s]?\s*(?:include|are|:)?|versus|vs\.?)\s+([A-Za-z0-9_.-]+(?:\s+[A-Za-z0-9_.-]+){0,3})",
    re.IGNORECASE,
)
_COMPUTE_RE = re.compile(
    r"\b(?:\d+\s*(?:x\s*)?(?:A100|H100|V100|RTX\s*\d+|GPU[s]?|TPU[s]?)|"
    r"\d+(?:\.\d+)?\s*(?:B|M|K)\s*param(?:eter)?s?|"
    r"\d+(?:\.\d+)?\s*(?:GFLOPs|TFLOPs|FLOPs|GB\s*(?:VRAM|RAM|memory))|"
    r"training\s+time[^.\n;]{0,40}\d+\s*(?:h|hr|hrs|hours|min|mins|days))\b",
    re.IGNORECASE,
)


def _split_sentences_with_sections(text: str) -> list[tuple[str, str | None]]:
    """Split text into (sentence, section_heading) pairs preserving exact substrings."""
    results: list[tuple[str, str | None]] = []
    current_section: str | None = None
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            current_section = stripped.lstrip("#").strip() or current_section
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            continue
        if _TABLE_SEP_RE.match(stripped):
            continue
        for part in re.split(r"(?<=[.!?。！？])\s+", stripped):
            clean = part.strip()
            if len(clean) >= 12:
                results.append((clean, current_section))
    return results


def parse_markdown_tables(text: str) -> list[ExtractedTableSchema]:
    """Extract Markdown tables and flag ablation tables deterministically."""
    lines = text.splitlines()
    tables: list[ExtractedTableSchema] = []
    i = 0
    while i < len(lines) - 1:
        line = lines[i].strip()
        next_line = lines[i + 1].strip()
        if "|" in line and _TABLE_SEP_RE.match(next_line):
            headers = [cell.strip() for cell in line.strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines):
                row_line = lines[j].strip()
                if not row_line or "|" not in row_line:
                    break
                cells = [cell.strip() for cell in row_line.strip("|").split("|")]
                rows.append(cells)
                j += 1
            prev_title = None
            for back in range(1, 4):
                if i - back >= 0:
                    candidate = lines[i - back].strip()
                    if candidate and not candidate.startswith("|"):
                        prev_title = candidate.lstrip("#").strip()[:160]
                        break
            table_blob = " ".join(
                [prev_title or "", " ".join(headers), " ".join(" ".join(r) for r in rows)]
            ).lower()
            is_ablation = any(
                kw in table_blob for kw in ("ablation", "w/o", "without ", "component removal")
            )
            tables.append(
                ExtractedTableSchema(
                    title=prev_title,
                    headers=headers,
                    rows=rows[:20],
                    is_ablation=is_ablation,
                )
            )
            i = j
            continue
        i += 1
    return tables


def _make_field(
    *,
    items: list[str],
    quotes: list[EvidenceQuoteSchema],
    summary: str | None = None,
) -> StructuredFieldSchema:
    dedup_items: list[str] = []
    seen: set[str] = set()
    for item in items:
        norm = " ".join(item.split()).strip()
        if norm and norm.lower() not in seen:
            seen.add(norm.lower())
            dedup_items.append(norm)
    dedup_quotes: list[EvidenceQuoteSchema] = []
    seen_q: set[str] = set()
    for q in quotes:
        key = q.quote.strip()
        if key and key not in seen_q:
            seen_q.add(key)
            dedup_quotes.append(q)
    effective_summary = summary or ("; ".join(dedup_items[:4]) if dedup_items else None)
    if effective_summary:
        return StructuredFieldSchema(
            summary=effective_summary[:500],
            status="extracted",
            items=dedup_items[:10],
            quotes=dedup_quotes[:5],
        )
    return StructuredFieldSchema(summary=None, status="not_reported", items=[], quotes=[])


def _match_sentences(
    sentences: list[tuple[str, str | None]],
    *,
    section_keywords: tuple[str, ...] = (),
    text_keywords: tuple[str, ...] = (),
    limit: int = 3,
) -> tuple[list[str], list[EvidenceQuoteSchema]]:
    matched_items: list[str] = []
    matched_quotes: list[EvidenceQuoteSchema] = []
    for sent, sec in sentences:
        sec_low = (sec or "").lower()
        sent_low = sent.lower()
        in_section = any(k in sec_low for k in section_keywords) if section_keywords else False
        in_text = any(k in sent_low for k in text_keywords) if text_keywords else False
        if in_section or in_text:
            matched_items.append(sent[:260])
            matched_quotes.append(EvidenceQuoteSchema(quote=sent[:400], section_hint=sec))
            if len(matched_items) >= limit:
                break
    return matched_items, matched_quotes


def extract_paper_structured_card(
    *,
    source_id: str,
    title: str,
    text: str,
    asset_id: str | None = None,
    asset_revision_id: str | None = None,
    bibliographic: dict[str, Any] | None = None,
) -> LiteratureMatrixRowSchema:
    """Deterministically extract a provenance-anchored structured paper card.

    Missing dimensions are explicitly marked status='not_reported' rather than invented.
    """
    sentences = _split_sentences_with_sections(text)
    tables = parse_markdown_tables(text)
    ablation_tables = [tb for tb in tables if tb.is_ablation]

    # 1. Problem
    prob_items, prob_quotes = _match_sentences(
        sentences,
        section_keywords=("abstract", "introduction", "problem", "motivation", "background"),
        text_keywords=("challenge", "problem", "limitation of existing", "we address", "bottleneck", "gap"),
        limit=2,
    )
    if not prob_items and sentences:
        first_s, first_sec = sentences[0]
        prob_items = [first_s[:260]]
        prob_quotes = [EvidenceQuoteSchema(quote=first_s[:400], section_hint=first_sec)]

    # 2. Core Method
    method_items, method_quotes = _match_sentences(
        sentences,
        section_keywords=("method", "approach", "architecture", "framework", "model"),
        text_keywords=("we propose", "we introduce", "our method", "architecture", "algorithm", "pipeline"),
        limit=2,
    )

    # 3. Assumptions
    assump_items, assump_quotes = _match_sentences(
        sentences,
        section_keywords=("assumption", "setup", "preliminar"),
        text_keywords=("assume", "assuming", "assumption", "under the condition", "requires that", "prerequisite"),
        limit=2,
    )

    # 4. Datasets
    dataset_names: list[str] = []
    dataset_quotes: list[EvidenceQuoteSchema] = []
    for sent, sec in sentences:
        found = _DATASET_PATTERNS.findall(sent) + _DATASET_CONTEXT_RE.findall(sent)
        if found:
            dataset_names.extend(found)
            dataset_quotes.append(EvidenceQuoteSchema(quote=sent[:400], section_hint=sec))
    for tb in tables:
        for hdr in tb.headers:
            dataset_names.extend(_DATASET_PATTERNS.findall(hdr))
        for row in tb.rows:
            for cell in row:
                dataset_names.extend(_DATASET_PATTERNS.findall(cell))

    # 5. Baselines
    baseline_names: list[str] = []
    baseline_quotes: list[EvidenceQuoteSchema] = []
    for sent, sec in sentences:
        found = _BASELINE_CONTEXT_RE.findall(sent)
        if found:
            for candidate in found:
                cleaned = candidate.strip(" ,.;:()")
                if len(cleaned) >= 2:
                    baseline_names.append(cleaned)
            baseline_quotes.append(EvidenceQuoteSchema(quote=sent[:400], section_hint=sec))
    for tb in tables:
        if not tb.is_ablation and tb.headers and any(
            kw in tb.headers[0].lower() for kw in ("model", "method", "baseline", "system", "approach")
        ):
            for row in tb.rows[:6]:
                if row and row[0].strip():
                    baseline_names.append(row[0].strip())

    # 6. Key Metrics
    metric_items: list[str] = []
    metric_quotes: list[EvidenceQuoteSchema] = []
    for sent, sec in sentences:
        matches = _METRIC_RE.findall(sent)
        if matches:
            metric_items.extend(m.strip() for m in matches[:3])
            metric_quotes.append(EvidenceQuoteSchema(quote=sent[:400], section_hint=sec))
            if len(metric_items) >= 6:
                break
    for tb in tables:
        if tb.rows and len(tb.headers) >= 2:
            for row in tb.rows[:3]:
                if len(row) >= 2 and any(re.search(r"\d", c) for c in row[1:]):
                    summary_row = f"{row[0]}: " + ", ".join(
                        f"{tb.headers[idx]}={row[idx]}"
                        for idx in range(1, min(len(tb.headers), len(row)))
                        if row[idx].strip()
                    )
                    metric_items.append(summary_row)
                    metric_quotes.append(
                        EvidenceQuoteSchema(quote=" | ".join(row), section_hint=tb.title or "Table")
                    )

    # 7. Ablation Findings
    abl_items, abl_quotes = _match_sentences(
        sentences,
        section_keywords=("ablation",),
        text_keywords=("ablation", "without ", "w/o ", "removing ", "drops by", "degrades"),
        limit=3,
    )
    for tb in ablation_tables:
        for row in tb.rows[:4]:
            if row:
                row_text = " | ".join(c for c in row if c)
                abl_items.append(row_text)
                abl_quotes.append(
                    EvidenceQuoteSchema(quote=row_text, section_hint=tb.title or "Ablation Table")
                )

    # 8. Compute / Resource Cost
    compute_items: list[str] = []
    compute_quotes: list[EvidenceQuoteSchema] = []
    for sent, sec in sentences:
        found = _COMPUTE_RE.findall(sent)
        if found:
            compute_items.extend(found)
            compute_quotes.append(EvidenceQuoteSchema(quote=sent[:400], section_hint=sec))

    # 9. Limitations
    lim_items, lim_quotes = _match_sentences(
        sentences,
        section_keywords=("limitation", "threat", "discussion", "future work"),
        text_keywords=("limitation", "limited to", "future work", "fails when", "does not handle", "struggles with", "drawback"),
        limit=3,
    )

    bib = bibliographic or {}
    raw_year = bib.get("year") or bib.get("published_year")
    authors = bib.get("authors") if isinstance(bib.get("authors"), list) else []

    return LiteratureMatrixRowSchema(
        source_id=source_id,
        asset_id=asset_id,
        asset_revision_id=asset_revision_id,
        title=title,
        year=str(raw_year) if raw_year else None,
        authors=[str(a) for a in authors[:6]],
        problem=_make_field(items=prob_items, quotes=prob_quotes),
        core_method=_make_field(items=method_items, quotes=method_quotes),
        assumptions=_make_field(items=assump_items, quotes=assump_quotes),
        datasets=_make_field(items=dataset_names, quotes=dataset_quotes),
        baselines=_make_field(items=baseline_names, quotes=baseline_quotes),
        key_metrics=_make_field(items=metric_items, quotes=metric_quotes),
        ablation_findings=_make_field(items=abl_items, quotes=abl_quotes),
        compute_cost=_make_field(items=compute_items, quotes=compute_quotes),
        limitations=_make_field(items=lim_items, quotes=lim_quotes),
        tables_count=len(tables),
        ablation_tables_count=len(ablation_tables),
        tables=tables[:10],
    )


def _derive_gap_clues(rows: list[LiteratureMatrixRowSchema]) -> list[LiteratureGapClueSchema]:
    clues: list[LiteratureGapClueSchema] = []
    if not rows:
        return clues

    # 1. Cross-paper dataset coverage gaps
    if len(rows) >= 2:
        dataset_to_papers: dict[str, list[LiteratureMatrixRowSchema]] = {}
        for row in rows:
            for ds in row.datasets.items:
                dataset_to_papers.setdefault(ds.lower(), []).append(row)
        for ds_low, present_rows in dataset_to_papers.items():
            missing_rows = [r for r in rows if r not in present_rows]
            if missing_rows:
                ds_display = next(
                    (d for d in present_rows[0].datasets.items if d.lower() == ds_low),
                    ds_low,
                )
                present_titles = ", ".join(r.title[:40] for r in present_rows[:2])
                missing_titles = ", ".join(r.title[:40] for r in missing_rows[:2])
                clues.append(
                    LiteratureGapClueSchema(
                        kind="dataset_coverage",
                        summary=(
                            f"Dataset '{ds_display}' is evaluated in {present_titles}, "
                            f"but not reported in {missing_titles}."
                        ),
                        supporting_source_ids=[r.source_id for r in present_rows],
                        evidence_quotes=[
                            q.quote for r in present_rows[:2] for q in r.datasets.quotes[:1]
                        ],
                    )
                )
                if len(clues) >= 4:
                    break

    # 2. Missing ablation evidence
    no_ablation = [r for r in rows if r.ablation_findings.status == "not_reported"]
    if no_ablation:
        clues.append(
            LiteratureGapClueSchema(
                kind="missing_ablation",
                summary=(
                    f"{len(no_ablation)} of {len(rows)} compared paper(s) do not report "
                    f"explicit ablation studies ({', '.join(r.title[:35] for r in no_ablation[:3])})."
                ),
                supporting_source_ids=[r.source_id for r in no_ablation],
                evidence_quotes=[],
            )
        )

    # 3. Missing compute/resource disclosure
    no_compute = [r for r in rows if r.compute_cost.status == "not_reported"]
    if no_compute:
        clues.append(
            LiteratureGapClueSchema(
                kind="missing_compute",
                summary=(
                    f"{len(no_compute)} of {len(rows)} compared paper(s) do not report "
                    "compute/parameter/runtime cost."
                ),
                supporting_source_ids=[r.source_id for r in no_compute],
                evidence_quotes=[],
            )
        )

    # 4. Author-stated limitations
    with_limits = [r for r in rows if r.limitations.status == "extracted"]
    for r in with_limits[:3]:
        clues.append(
            LiteratureGapClueSchema(
                kind="stated_limitation",
                summary=f"[{r.title[:45]}] Stated limitation: {r.limitations.summary}",
                supporting_source_ids=[r.source_id],
                evidence_quotes=[q.quote for q in r.limitations.quotes[:1]],
            )
        )

    return clues


def _esc_md(val: str | None) -> str:
    if not val:
        return "Not reported"
    return val.replace("|", "\\|").replace("\n", " ").strip()[:200]


def _render_matrix_exports(rows: list[LiteratureMatrixRowSchema]) -> tuple[str, str]:
    headers = [
        "Paper",
        "Problem",
        "Core Method",
        "Datasets",
        "Baselines",
        "Key Metrics",
        "Ablations",
        "Compute Cost",
        "Limitations",
    ]
    if not rows:
        return "_No authorized papers available for comparison._", ""

    md_lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf)
    writer.writerow(["source_id", *headers])

    for row in rows:
        vals = [
            row.title,
            row.problem.summary or "Not reported",
            row.core_method.summary or "Not reported",
            row.datasets.summary or "Not reported",
            row.baselines.summary or "Not reported",
            row.key_metrics.summary or "Not reported",
            row.ablation_findings.summary or "Not reported",
            row.compute_cost.summary or "Not reported",
            row.limitations.summary or "Not reported",
        ]
        md_lines.append("| " + " | ".join(_esc_md(v) for v in vals) + " |")
        writer.writerow([row.source_id, *vals])

    return "\n".join(md_lines), csv_buf.getvalue()


async def _load_source_text_and_bib(
    db: AsyncSession,
    source_id: str,
) -> tuple[str, dict[str, Any]]:
    extraction = await db.scalar(
        select(SourceExtraction).where(SourceExtraction.source_id == source_id)
    )
    bib: dict[str, Any] = {}
    if extraction is not None:
        sjson = extraction.structured_json or {}
        if isinstance(sjson, dict) and isinstance(sjson.get("bibliographic"), dict):
            bib = sjson["bibliographic"]
        if extraction.rendered_markdown and extraction.rendered_markdown.strip():
            return extraction.rendered_markdown, bib

    chunks = (
        await db.execute(
            select(Chunk.text)
            .where(Chunk.source_id == source_id)
            .order_by(Chunk.chunk_index.asc())
        )
    ).scalars().all()
    return "\n\n".join(c for c in chunks if c), bib


async def build_project_literature_matrix(
    db: AsyncSession,
    *,
    project_id: str,
    user: User,
    source_ids: list[str] | None = None,
) -> LiteratureMatrixResponse:
    """Build a permission-checked multi-paper Literature Comparison Matrix for a project."""
    stmt = (
        select(ResearchAsset, Source, ProjectAssetLink.link_type)
        .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
        .join(Source, Source.id == ResearchAsset.source_id)
        .where(
            ProjectAssetLink.project_id == project_id,
            ResearchAsset.deleted_at.is_(None),
            ResearchAsset.publication_status == "active",
            ResearchAsset.source_id.is_not(None),
        )
        .order_by(ResearchAsset.created_at.desc())
    )
    if source_ids:
        stmt = stmt.where(Source.id.in_(source_ids))

    pairs = (await db.execute(stmt)).all()
    found_source_ids = {source.id for _, source, _ in pairs}
    requested = list(dict.fromkeys(source_ids or []))
    omitted_source_ids: list[str] = [sid for sid in requested if sid not in found_source_ids]

    rows: list[LiteratureMatrixRowSchema] = []
    for asset, source, link_type in pairs:
        # Exclude generated output artifacts (e.g., manuscript drafts) from literature corpus
        if link_type == "output":
            omitted_source_ids.append(source.id)
            continue
        revision = (
            await db.get(AssetRevision, asset.current_revision_id)
            if asset.current_revision_id
            else None
        )
        decision = await authorize_asset(
            db,
            user=user,
            asset=asset,
            revision=revision,
            capability=Capability.CONTENT_PREVIEW,
            context=AccessContext(
                project_id=project_id,
                actor_type="human",
                purpose="Build project literature comparison matrix",
            ),
        )
        if not decision.allowed:
            omitted_source_ids.append(source.id)
            continue

        text, bib = await _load_source_text_and_bib(db, source.id)
        if not text.strip():
            omitted_source_ids.append(source.id)
            continue

        rows.append(
            extract_paper_structured_card(
                source_id=source.id,
                title=asset.title or source.name,
                text=text,
                asset_id=asset.id,
                asset_revision_id=asset.current_revision_id,
                bibliographic=bib,
            )
        )

    if requested and not rows:
        raise HTTPException(
            status_code=403,
            detail="No requested sources are authorized or ready for literature matrix comparison",
        )

    gap_clues = _derive_gap_clues(rows)
    markdown_table, csv_content = _render_matrix_exports(rows)
    return LiteratureMatrixResponse(
        project_id=project_id,
        row_count=len(rows),
        rows=rows,
        gap_clues=gap_clues,
        omitted_source_ids=list(dict.fromkeys(omitted_source_ids)),
        markdown_table=markdown_table,
        csv_content=csv_content,
    )
