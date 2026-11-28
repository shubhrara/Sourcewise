export const RFQ_LOADING_MESSAGES = [
  "Parsing RFQ requirements...",
  "Evaluating supplier quotes...",
  "Preparing comparison summary...",
];

export const RFQ_LOADING_DURATION_MS = 5400;

export type RfqAnalysisPhase = "idle" | "loading" | "revealed";
