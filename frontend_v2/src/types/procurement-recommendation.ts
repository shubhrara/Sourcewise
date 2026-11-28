export type ProcurementScenarioSource = "demo" | "upload" | "manual";

export const RECOMMENDATION_LOADING_MESSAGES = [
  "Gathering supplier capabilities and scorecards...",
  "Analyzing RFQ commercial and compliance reviews...",
  "Synthesizing supplier risk assessment reports...",
  "Running award recommendation heuristics...",
  "Structuring executive summary and roadmap...",
];

export const RECOMMENDATION_LOADING_DURATION_MS = 5400;

export type ProcurementAnalysisPhase = "idle" | "loading" | "revealed";
