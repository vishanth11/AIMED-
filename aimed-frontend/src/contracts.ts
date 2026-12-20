export interface Run {
  mobility?: number[][][];
  id: string;
  dataset: string;
  mode: string;
  units: string;
  condition: number[];
  noise: number;
  placement: string;
  axis: number[];
  time: number[];
  fields: number[][][][];
  observed: number[][];
  sensors: number[][];
  condition_units?: string[];
  equation?: string;
  design_id?: string;
  design_version?: number;
  experiment_id?: string;
  solver_adapter_id?: string;
  x_coords_um?: number[];
  y_coords_um?: number[];
  region_map?: number[][];
  model_a_vs_b_discrepancy?: Record<string, number>;
  solver?: { profile: string; runtime_s: number; diagnostics: Record<string, unknown>; boundary_residuals: Record<string, unknown> };
}
export interface Candidate {
  coefficientErrors: Record<string, number>;
  name: string;
  latex: string;
  curve: number[];
  recovered: string[];
  missing: string[];
  extra: string[];
  error: number;
}
export interface Discovery {
  trainingExample: {
    condition: number;
    bias: number;
    current: number[];
    readings: number[][];
    time: number[];
  };
  neural: number[];
  id: string;
  theta: number[];
  stress: number;
  planted: string;
  truth: number[];
  candidates: Candidate[];
}
export interface Validation {
  id: string;
  ids: number[];
  conditions: number[][];
  time: number[];
  truth: number[][][];
  baseline: number[][][];
  recovered: number[][][];
  residual: number[][][];
  baselineResidual: number[][][];
  errors: number[];
}
export interface Evidence {
  model: string;
  design: string;
  bic: number;
  heldout_nrmse: number;
}
export interface Intervention {
  id: string;
  time: number[];
  passive: number[];
  fits: number[][];
  acquired: number[];
  forecasts: number[][];
  condition: number[];
  response: number[];
  pairedFields: number[][][][][];
  evidence: Evidence[];
  profiles: { kind: string; interval: number[]; estimate: number }[];
  narrowing: number;
}
export interface Diagnostics {
  checks: { name: string; accepted_full: boolean }[];
  aging: {
    fraction: number;
    median_delay: number;
    detected: number;
    replicates: number;
  }[];
}
export interface DiscoveryResult {
  available: boolean;
  benchmark: string;
  run_id?: string;
  profile?: string;
  grid?: string;
  steps?: number;
  seed?: number;
  schedule?: string;
  best_schedule?: string;
  source_file: string;
  method?: string;
  noise_level?: number | null;
  noise_level_note?: string;
  planted_equation?: string;
  recovered_equation?: string;
  train_nrmse?: number;
  validation_metric?: number;
  validation_metric_name?: string;
  unavailable_reason?: string;
}
export interface ResearchEvidence {
  sources: Record<string, { label: string; run_id?: string; file: string; synthetic: boolean; available: boolean }>;
  phase1_validation: { noise_level: number; train_count: number; normalized_rmse: number }[];
  phase2: null | {
    confounding: { design: string; model: string; eta: number; contact_slope: number; bic: number; train_nrmse: number; heldout_nrmse: number }[];
    profiles: { observation: string; parameter: string; estimate: number; interval: number[]; noise_level: number }[];
    diagnostics: { passive_rank: number; active_rank: number; scope: string };
    constraint_checks: { name: string; accepted_full: boolean; nrmse: number; checks: Record<string, unknown> }[];
    regime: { threshold: number; null_false_alarm_rate: number; null_test_sequences: number; change_index: number; prechange_false_alarms: number; misses: number; replicates: number };
  };
  phase2_validation_unavailable_reason: string;
  aimed_validation: { label: string; normalized_rmse: number }[];
  aimed_level3?: { real_data_validated: boolean; status: string };
  aimed_reliability?: null | {
    run_id: string;
    metadata?: { profile?: string; nx?: number; ny?: number; steps?: number; seed?: number };
    structural?: { passive_rank: number; active_rank: number; num_params: number };
    ensemble?: { n_members?: number; term_frequencies?: Record<string, number> };
    uncertainty?: {
      trials?: number;
      n_ensemble?: number;
      coverage_by_level_quantile?: Record<string, Record<string, number>>;
      coverage_by_level_gaussian?: Record<string, Record<string, number>>;
      calibration_honesty_note?: string;
    };
    top_recommended_experiment?: { label?: string; kind?: string; d_opt_gain?: number };
    closed_loop?: { iteration: number; cond_number?: number; condition_number?: number; max_rel_se: number }[];
  };
}
