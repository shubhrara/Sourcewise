export type NegotiationSupplierSource = "upload" | "demo" | "manual";

export const NEGOTIATION_LOADING_MESSAGES = [
  "Analyzing supplier position...",
  "Developing negotiation objectives...",
  "Preparing strategy summary...",
];

export const NEGOTIATION_LOADING_DURATION_MS = 5400;

export type NegotiationAnalysisPhase = "idle" | "loading" | "revealed";
