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
