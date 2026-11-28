export const RISK_LOADING_MESSAGES = [
  "Evaluating supplier risk profile...",
  "Assessing risk dimensions...",
  "Preparing mitigation summary...",
];

export const RISK_LOADING_DURATION_MS = 5400;

export type RiskAnalysisPhase = "idle" | "loading" | "revealed";
