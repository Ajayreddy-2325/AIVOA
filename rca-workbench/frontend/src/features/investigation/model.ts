export type Provenance = {
  origin: 'ai' | 'ai_edited' | 'human';
  ai_value?: unknown;
  source_span?: string | null;
  quote_status?: 'verified' | 'fuzzy' | 'unverified';
  char_start?: number | null;
  char_end?: number | null;
  page?: number | null;
};

export type Analysis = Record<string, any>;

export type PatchPayload = {
  section: string;
  mode: 'merge' | 'replace';
  data: Record<string, unknown>;
  source_spans?: Record<string, Provenance>;
  seq?: number;
};

export function emptyAnalysis(): Analysis {
  return {
    source_deviation: {
      deviation_ref: null, title: null, product: null, batch_no: null, stage: null,
      equipment_id: null, occurred_at: null, reported_by: null, description: null, immediate_actions: [],
    },
    deviation_type: null,
    lab_investigation_outcome: null,
    classification: { suggested: null, rationale: null, final: null },
    impact: {
      other_batches: null, product_quality: null, validation_state: null, stability: null,
      regulatory_filing: null, market_status: null, batch_disposition_status: null,
    },
    problem_statement: null,
    evidence: [],
    chronology: [],
    why_chain: { cause_id: null, steps: [] },
    fishbone: { People: [], Machine: [], Method: [], Material: [], Measurement: [], Environment: [] },
    causes: [],
    rca_conclusion: { value: null, justification: '', interim_controls: '' },
    gaps: [],
    capa: [],
    warnings: [],
  };
}
