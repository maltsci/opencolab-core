export type ExperimentTrack = 'computational' | 'wetlab';
export type ExperimentStatus = 'planned' | 'running' | 'completed' | 'failed' | 'invalidated';

export interface ExperimentMetricEntry {
  metric_name: string;
  sample_id?: string | null;
  condition?: string | null;
  value?: number | string | null;
  unit?: string | null;
  predicted_value?: number | string | null;
  secondary_metric?: number | string | null;
  baseline_value?: number | string | null;
  delta_vs_baseline?: string | null;
  split?: string | null;
  is_primary?: boolean;
  is_control?: boolean;
  notes?: string | null;
}

export interface ExperimentAnomaly {
  code: string;
  severity: 'info' | 'warning' | 'high';
  message: string;
  metric_name?: string | null;
  sample_id?: string | null;
}

export interface ExperimentArtifact {
  asset_id: string;
  name: string;
  kind: string;
  sha256?: string | null;
}

export interface ExperimentRun {
  id: string;
  short_ref: string;
  project_id: string;
  ticket_id?: string | null;
  round_number: number;
  track: ExperimentTrack;
  title: string;
  status: ExperimentStatus;
  hypothesis_object_id?: string | null;
  protocol_object_id?: string | null;
  baseline_object_id?: string | null;
  parent_run_id?: string | null;
  config: Record<string, unknown>;
  metrics: ExperimentMetricEntry[];
  anomalies: ExperimentAnomaly[];
  artifacts: ExperimentArtifact[];
  provenance: Record<string, unknown>;
  notes?: string | null;
  failure_log?: string | null;
  created_by?: string | null;
  creator_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperimentComparisonRow {
  run_id: string;
  short_ref: string;
  round_number: number;
  track: ExperimentTrack;
  title: string;
  status: ExperimentStatus;
  sample_id?: string | null;
  condition?: string | null;
  metric_name: string;
  value?: number | string | null;
  unit?: string | null;
  baseline_value?: number | string | null;
  delta_vs_baseline?: string | null;
  provenance_tag: string;
  anomalies_count: number;
}

export interface ExperimentComparisonResponse {
  project_id: string;
  baseline_ref?: {
    baseline_object_id: string;
    short_ref: string;
    title: string;
    metric_name: string;
    value: number;
    unit?: string | null;
    execution_id?: string | null;
  } | null;
  run_count: number;
  rows: ExperimentComparisonRow[];
  markdown_table: string;
  latex_table: string;
  anomalies_summary: (ExperimentAnomaly & { run_id: string; short_ref: string })[];
}
