/* ──────────────────────────────────────────────
   SmartPick AI — Domain Types
   ────────────────────────────────────────────── */

// ── Smartphone ──────────────────────────────

export interface SmartphoneSpecs {
  price: number;
  battery_mah: number;
  camera_score: number;
  antutu_score: number;
  storage_gb: number;
  weight_g: number;
  charging_watts: number;
  screen_ratio: number;
}

export interface Smartphone {
  id: string;
  brand: string;
  model_name: string;
  image_url: string;
  supported_by_cv: boolean;
  tech_specs: Record<string, string>;
  default_score?: number;
  specs: SmartphoneSpecs;
  provenance: {
    source_label: string;
    source_url?: string;
    data_as_of?: string;
    catalog_version: string;
  };
}

export interface SmartphoneListResponse {
  smartphones: Smartphone[];
}

// ── Criteria ────────────────────────────────

export interface Criterion {
  id: string;
  name: string;
  direction: string;
  unit: string;
}

export interface CriteriaListResponse {
  criteria: Criterion[];
}

// ── Preferences ─────────────────────────────

export interface PreferencesRequest {
  price: number;
  battery: number;
  camera: number;
  antutu: number;
  storage: number;
  weight: number;
  charging: number;
  screen_ratio: number;
}

export interface PreferencesResponse {
  weights: Record<string, number>;
}

export interface PairwisePreferencesResponse {
  weights: Record<string, number>;
  lambda_max: number;
  consistency_index: number;
  consistency_ratio: number;
  is_consistent: boolean;
}

// ── Ranking ─────────────────────────────────

export interface RankingEntry {
  rank: number;
  id: string;
  model_name: string;
  brand: string;
  closeness_coefficient: number;
  score: number;
  s_plus: number;
  s_minus: number;
  weighted_normalized: Record<string, number>;
}

export interface TopMatch {
  rank: number;
  id: string;
  model_name: string;
  brand: string;
  closeness_coefficient: number;
  score: number;
}

export interface RankingResponse {
  method: string;
  ranking_id: string;
  top_match: TopMatch;
  rankings: RankingEntry[];
  weights_used: Record<string, number>;
  ideal_best: Record<string, number>;
  ideal_worst: Record<string, number>;
  criteria_directions: Record<string, string>;
  weighting_evidence: Record<string, unknown>;
  sensitivity: {
    perturbation_fraction: number;
    base_winner_id: string;
    base_score_margin: number;
    winner_stable: boolean;
    most_influential_criteria: string[];
    scenarios: Array<{
      criterion: string;
      winner_id: string;
      winner_changed: boolean;
      max_rank_movement: number;
      base_winner_rank: number;
      score_margin: number;
    }>;
  };
}

// ── Explain ─────────────────────────────────

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  model_used?: string;
}

export interface ExplainRequest {
  question: string;
  ranking_id: string;
  conversation_history?: ChatMessage[];
}

export interface ExplainResponse {
  answer: string;
  model_used: string;
  provider: string;
  fallback: boolean;
  latency_ms: number;
  evidence_available: string[];
}

export interface ChatRequest {
  question: string;
  ranking_id?: string;
  conversation_history?: ChatMessage[];
  model?: string;
}

export interface ChatResponse {
  answer: string;
  model_used: string;
  provider: string;
  fallback: boolean;
  latency_ms: number;
  evidence_available: string[];
}

// ── Detection ───────────────────────────────

export interface BBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Detection {
  class: string;
  confidence: number;
  bbox: BBox;
}

export interface DetectionResponse {
  detected_object: string;
  model_id: string;
  confidence_score: number;
  action: string;
  detections: Detection[];
  image_width: number;
  image_height: number;
  matched_phone_id?: string;
}
