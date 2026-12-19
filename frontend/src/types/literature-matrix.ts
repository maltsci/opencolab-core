export interface EvidenceQuote {
  quote: string;
  section_hint?: string | null;
  page_number?: number | null;
}

export interface StructuredField {
  summary?: string | null;
  status: 'extracted' | 'not_reported';
  items: string[];
  quotes: EvidenceQuote[];
}

export interface ExtractedTable {
  title?: string | null;
  headers: string[];
  rows: string[][];
  is_ablation: boolean;
}

export interface LiteratureMatrixRow {
  source_id: string;
  asset_id?: string | null;
  asset_revision_id?: string | null;
  title: string;
  year?: string | null;
  authors: string[];
  problem: StructuredField;
  core_method: StructuredField;
  assumptions: StructuredField;
  datasets: StructuredField;
  baselines: StructuredField;
  key_metrics: StructuredField;
  ablation_findings: StructuredField;
  compute_cost: StructuredField;
  limitations: StructuredField;
  tables_count: number;
  ablation_tables_count: number;
  tables: ExtractedTable[];
}

export interface LiteratureGapClue {
  kind: 'dataset_coverage' | 'missing_ablation' | 'missing_compute' | 'stated_limitation';
  summary: string;
  supporting_source_ids: string[];
  evidence_quotes: string[];
}

export interface LiteratureMatrixResponse {
  project_id: string;
  row_count: number;
  rows: LiteratureMatrixRow[];
  gap_clues: LiteratureGapClue[];
  omitted_source_ids: string[];
  markdown_table: string;
  csv_content: string;
}
