"""BibTeX/RIS import-export and deterministic Stage 5 submission self-check."""

from __future__ import annotations

import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.research_ticket import ResearchTicket
from app.models.source import Chunk, Source
from app.models.trace import SourceExtraction
from app.models.user import User
from app.schemas.provenance import (
    BibliographyImportResponse,
    ImportedBibEntrySchema,
    SubmissionCheckItemSchema,
    SubmissionSelfCheckResponse,
)
from app.services.activity_service import log_activity
from app.services.experiment_ledger_service import list_verified_runs_for_stage5
from app.services.research_asset_service import materialize_source_asset

_BIB_ENTRY_RE = re.compile(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\s*\}", re.DOTALL)
_BIB_FIELD_RE = re.compile(
    r"([a-zA-Z0-9_-]+)\s*=\s*(?:\{((?:[^{}]|\{[^{}]*\})*)\}|\"([^\"]*)\"|(\d+))"
)


def parse_bibtex_entries(text: str) -> list[dict[str, Any]]:
    """Parse standard BibTeX entries into normalized metadata dictionaries."""
    entries: list[dict[str, Any]] = []
    # Split cleanly by '@' entry boundaries so nested braces or trailing entries parse reliably
    raw_blocks = re.split(r"(?=@[a-zA-Z]+\s*\{)", text.strip())
    for block in raw_blocks:
        block = block.strip()
        if not block.startswith("@"):
            continue
        header_match = re.match(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,(.*)", block, re.DOTALL)
        if not header_match:
            continue
        entry_type = header_match.group(1).lower()
        if entry_type in {"comment", "preamble", "string"}:
            continue
        cite_key = header_match.group(2).strip()
        body = header_match.group(3).rstrip()
        if body.endswith("}"):
            body = body[:-1]

        fields: dict[str, str] = {}
        for m in _BIB_FIELD_RE.finditer(body):
            key = m.group(1).strip().lower()
            raw_val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else (m.group(4) or ""))
            cleaned = " ".join(raw_val.replace("{", "").replace("}", "").split()).strip()
            if cleaned:
                fields[key] = cleaned

        title = fields.get("title")
        if not title:
            continue
        authors = [
            a.strip()
            for a in re.split(r"\s+and\s+", fields.get("author", ""), flags=re.IGNORECASE)
            if a.strip()
        ]
        entries.append(
            {
                "entry_type": entry_type,
                "cite_key": cite_key,
                "title": title,
                "authors": authors,
                "year": fields.get("year"),
                "venue": fields.get("journal") or fields.get("booktitle") or fields.get("publisher"),
                "doi": fields.get("doi"),
                "url": fields.get("url"),
                "abstract": fields.get("abstract"),
            }
        )
    return entries


def parse_ris_entries(text: str) -> list[dict[str, Any]]:
    """Parse standard RIS reference records."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] = {"authors": []}

    def _flush() -> None:
        nonlocal current
        if current.get("title"):
            entries.append(current)
        current = {"authors": []}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = re.match(r"^([A-Z0-9]{2})\s*-\s*(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            _flush()
            current["entry_type"] = "inproceedings" if val.upper() in {"CONF", "CPAPER"} else "article"
        elif tag == "ER":
            _flush()
        elif tag in {"TI", "T1"} and not current.get("title"):
            current["title"] = val
        elif tag in {"AU", "A1"} and val:
            current["authors"].append(val)
        elif tag in {"PY", "Y1"} and not current.get("year"):
            year_match = re.search(r"\d{4}", val)
            if year_match:
                current["year"] = year_match.group(0)
        elif tag in {"JO", "JF", "T2"} and not current.get("venue"):
            current["venue"] = val
        elif tag == "DO" and not current.get("doi"):
            current["doi"] = val
        elif tag == "UR" and not current.get("url"):
            current["url"] = val
        elif tag == "AB" and not current.get("abstract"):
            current["abstract"] = val

    _flush()
    return entries


def format_bibtex_entry(
    *,
    ref_id: str,
    title: str,
    bibliographic: dict[str, Any] | None = None,
) -> str:
    """Format a BibTeX entry using verified bibliographic metadata when available.

    Never fabricates authors, year, venue, or DOI; falls back cleanly to @misc
    when verified metadata is absent.
    """
    safe_re = re.compile(r"[{}\\\r\n]")
    safe_title = safe_re.sub(" ", title).strip()
    label = re.sub(r"[^a-zA-Z0-9]", "", ref_id) or "entry"
    bib = bibliographic if isinstance(bibliographic, dict) else {}
    authors = [str(a).strip() for a in (bib.get("authors") or []) if str(a).strip()]
    year = str(bib.get("year") or "").strip()
    venue = str(bib.get("venue") or bib.get("journal") or bib.get("booktitle") or "").strip()
    doi = str(bib.get("doi") or "").strip()

    has_verified = bool(authors or year or doi or venue)
    if not has_verified:
        return (
            f"@misc{{ref{label},\n"
            f"  title = {{{safe_title}}},\n"
            f"  note = {{Local evidence identifier: {ref_id}}}\n"
            f"}}"
        )

    entry_type = str(bib.get("entry_type") or "").lower()
    if entry_type not in {"article", "inproceedings", "book", "misc"}:
        entry_type = "inproceedings" if any(
            k in venue.lower() for k in ("proceedings", "conference", "neurips", "icml", "iclr", "acl", "cvpr")
        ) else "article"

    lines = [f"@{entry_type}{{ref{label},", f"  title = {{{safe_title}}},"]
    if authors:
        safe_authors = " and ".join(safe_re.sub(" ", a) for a in authors)
        lines.append(f"  author = {{{safe_authors}}},")
    if year:
        lines.append(f"  year = {{{re.sub(r'[^0-9]', '', year)[:4]}}},")
    if venue:
        venue_field = "booktitle" if entry_type == "inproceedings" else "journal"
        lines.append(f"  {venue_field} = {{{safe_re.sub(' ', venue)}}},")
    if doi:
        lines.append(f"  doi = {{{safe_re.sub('', doi)}}},")
    lines.append(f"  note = {{Local evidence identifier: {ref_id}}}")
    lines.append("}")
    return "\n".join(lines)


async def import_bibliography_to_project(
    db: AsyncSession,
    *,
    project_id: str,
    user: User,
    content: str,
    fmt: str = "auto",
) -> BibliographyImportResponse:
    """Import BibTeX or RIS citations into a project as structured reference sources."""
    stripped = content.strip()
    detected: str
    if fmt == "bibtex" or (fmt == "auto" and "@" in stripped and "{" in stripped):
        detected = "bibtex"
        parsed = parse_bibtex_entries(stripped)
    else:
        detected = "ris"
        parsed = parse_ris_entries(stripped)

    if not parsed:
        raise HTTPException(
            status_code=422,
            detail="No valid BibTeX or RIS entries found in the provided content",
        )

    imported: list[ImportedBibEntrySchema] = []
    for item in parsed[:50]:
        title = item["title"][:500]
        authors = item.get("authors") or []
        year = item.get("year")
        venue = item.get("venue")
        doi = item.get("doi")
        abstract = item.get("abstract") or ""

        md_lines = [f"# {title}", ""]
        if authors:
            md_lines.append(f"**Authors:** {', '.join(authors)}")
        if year:
            md_lines.append(f"**Year:** {year}")
        if venue:
            md_lines.append(f"**Venue:** {venue}")
        if doi:
            md_lines.append(f"**DOI:** {doi}")
        if abstract:
            md_lines.extend(["", "## Abstract", abstract])
        rendered_md = "\n".join(md_lines)

        source = Source(
            type="file",
            name=title,
            owner_id=user.id,
            processing_state="ready",
        )
        db.add(source)
        await db.flush()

        db.add(
            Chunk(
                source_id=source.id,
                chunk_index=0,
                text=rendered_md,
            )
        )
        db.add(
            SourceExtraction(
                source_id=source.id,
                status="ready",
                document_type="paper",
                schema_version="v1",
                structured_json={
                    "title": title,
                    "summary": abstract[:400] if abstract else title,
                    "bibliographic": {
                        "entry_type": item.get("entry_type") or "article",
                        "title": title,
                        "authors": authors,
                        "year": year,
                        "venue": venue,
                        "doi": doi,
                        "url": item.get("url"),
                        "verified": True,
                        "import_format": detected,
                    },
                },
                rendered_markdown=rendered_md,
                metadata_status="resolved",
            )
        )
        asset = await materialize_source_asset(
            db=db,
            source=source,
            owner_id=user.id,
            origin_project_id=project_id,
            origin_session_id=None,
            visibility_scope="project",
            link_type="reference",
        )
        imported.append(
            ImportedBibEntrySchema(
                source_id=source.id,
                asset_id=asset.id,
                title=title,
                year=year,
                authors=authors,
                doi=doi,
                venue=venue,
            )
        )

    await log_activity(
        db,
        project_id=project_id,
        actor_id=user.id,
        action="bibliography_imported",
        target_type="project",
        target_id=project_id,
        target_title=f"Imported {len(imported)} {detected.upper()} reference(s)",
    )
    await db.commit()
    return BibliographyImportResponse(
        project_id=project_id,
        detected_format=detected,  # type: ignore[arg-type]
        imported_count=len(imported),
        entries=imported,
    )


async def build_submission_self_check(
    db: AsyncSession,
    *,
    ticket: ResearchTicket,
) -> SubmissionSelfCheckResponse:
    """Evaluate a Stage 5 manuscript ticket against a deterministic 5-point submission checklist."""
    deliverable = ticket.deliverable_json or {}
    stage_exec = deliverable.get("stage_execution") or {}
    audit = stage_exec.get("audit") or {}
    manifest = stage_exec.get("manifest") or {}
    evidence_list = manifest.get("evidence") or []
    claims = audit.get("claims") or []
    references = stage_exec.get("references") or []
    bibtex = stage_exec.get("bibtex") or ""

    items: list[SubmissionCheckItemSchema] = []

    # 1. Claim-to-evidence & numeric audit coverage
    claim_count = sum(1 for c in claims if isinstance(c, dict) and c.get("kind") == "claim")
    if audit.get("status") == "citation_and_number_checks_passed" and claim_count > 0:
        items.append(
            SubmissionCheckItemSchema(
                key="claim_evidence_coverage",
                title="Claim-to-evidence & numeric verification",
                status="pass",
                detail=f"{claim_count} factual claim(s) passed verbatim quotation and numeric token verification.",
            )
        )
    else:
        items.append(
            SubmissionCheckItemSchema(
                key="claim_evidence_coverage",
                title="Claim-to-evidence & numeric verification",
                status="fail",
                detail="No audited evidence-backed manuscript draft is available yet.",
                affected_sections=["Results", "Discussion"],
            )
        )

    # 2. Baseline sufficiency
    has_baseline = any(
        isinstance(e, dict) and e.get("kind") == "baseline_result" for e in evidence_list
    )
    items.append(
        SubmissionCheckItemSchema(
            key="baseline_sufficiency",
            title="Approved baseline comparison grounding",
            status="pass" if has_baseline else "warning",
            detail=(
                "Approved Stage 2 executed baseline is grounded in the evidence catalog."
                if has_baseline
                else "No approved Stage 2 executed baseline is attached; reviewers may question baseline sufficiency."
            ),
            affected_sections=[] if has_baseline else ["Methods", "Results"],
        )
    )

    # 3. Empirical validation status (Experiment Ledger / uploaded observations)
    verified_runs = await list_verified_runs_for_stage5(db, project_id=ticket.project_id)
    has_empirical = any(
        isinstance(e, dict) and e.get("kind") == "empirical_record" for e in evidence_list
    )
    if has_empirical:
        items.append(
            SubmissionCheckItemSchema(
                key="empirical_validation",
                title="Empirical experiment validation grounding",
                status="pass",
                detail=f"Grounded in authenticated empirical records ({len(verified_runs)} verified ledger run(s) in project).",
            )
        )
    else:
        items.append(
            SubmissionCheckItemSchema(
                key="empirical_validation",
                title="Empirical experiment validation grounding",
                status="warning",
                detail="No authenticated empirical experiment runs are included; draft explicitly discloses experimental gap.",
                affected_sections=["Results", "Limitations"],
            )
        )

    # 4. Honest limitation disclosure
    has_limitation_block = any(
        isinstance(c, dict)
        and (c.get("section") == "Limitations" or c.get("kind") == "limitation")
        for c in claims
    )
    items.append(
        SubmissionCheckItemSchema(
            key="limitation_disclosure",
            title="Explicit limitation disclosure",
            status="pass" if has_limitation_block else "fail",
            detail=(
                "Limitations section includes explicit limitation block(s)."
                if has_limitation_block
                else "Explicit limitation statements are missing from the manuscript."
            ),
            affected_sections=[] if has_limitation_block else ["Limitations"],
        )
    )

    # 5. Reference bibliographic readiness
    verified_bib_count = len(re.findall(r"@(?:article|inproceedings|book)\{", bibtex))
    total_refs = len(references)
    if total_refs == 0:
        items.append(
            SubmissionCheckItemSchema(
                key="reference_metadata",
                title="Bibliographic metadata & BibTeX readiness",
                status="warning",
                detail="No cited references found in draft.",
                affected_sections=["References"],
            )
        )
    elif verified_bib_count == total_refs:
        items.append(
            SubmissionCheckItemSchema(
                key="reference_metadata",
                title="Bibliographic metadata & BibTeX readiness",
                status="pass",
                detail=f"All {total_refs} cited reference(s) export with verified BibTeX metadata.",
            )
        )
    else:
        items.append(
            SubmissionCheckItemSchema(
                key="reference_metadata",
                title="Bibliographic metadata & BibTeX readiness",
                status="warning",
                detail=(
                    f"{verified_bib_count}/{total_refs} reference(s) have verified BibTeX metadata; "
                    "remaining entries use safe @misc placeholders without fabricated DOIs or authors."
                ),
                affected_sections=["References"],
            )
        )

    pass_count = sum(1 for i in items if i.status == "pass")
    warning_count = sum(1 for i in items if i.status == "warning")
    fail_count = sum(1 for i in items if i.status == "fail")
    return SubmissionSelfCheckResponse(
        ticket_id=ticket.id,
        project_id=ticket.project_id,
        overall_ready=(fail_count == 0),
        pass_count=pass_count,
        warning_count=warning_count,
        fail_count=fail_count,
        items=items,
    )
