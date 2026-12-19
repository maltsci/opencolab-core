export type ProvenanceEntityType = 'source' | 'research_object' | 'experiment_run' | 'ticket';

export interface ProvenanceNode {
  entity_type: ProvenanceEntityType;
  entity_id: string;
  title: string;
  relation: string;
  subtitle?: string | null;
  asset_id?: string | null;
  quote?: string | null;
  jump_url?: string | null;
  redacted: boolean;
  metadata?: Record<string, unknown>;
}

export interface ProvenanceResponse {
  project_id: string;
  entity_type: ProvenanceEntityType;
  entity_id: string;
  title: string;
  upstream: ProvenanceNode[];
  downstream: ProvenanceNode[];
}

export interface ProposalCanvasContext {
  project_id: string;
  research_directions: {
    id: string;
    name: string;
    summary?: string | null;
    status?: string | null;
  }[];
  lab_resources: {
    asset_id: string;
    title: string;
    asset_type: string;
    description?: string | null;
  }[];
  promoted_cards: {
    id: string;
    type: string;
    title: string;
    content?: string | null;
    provenance?: Record<string, unknown> | null;
  }[];
}

export interface SubmissionCheckItem {
  key: string;
  title: string;
  status: 'pass' | 'warning' | 'fail';
  detail: string;
  affected_sections: string[];
}

export interface SubmissionSelfCheckResponse {
  ticket_id: string;
  project_id: string;
  overall_ready: boolean;
  pass_count: number;
  warning_count: number;
  fail_count: number;
  items: SubmissionCheckItem[];
}
