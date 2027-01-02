import { saveLocalHistory } from "./localHistory";

/**
 * Where the API lives.
 *
 * - `VITE_API_BASE_URL` always wins (an API on a different origin).
 * - Local development talks to uvicorn on :8000, as before.
 * - Everywhere else is same-origin: the production build is served by the
 *   FastAPI app itself, so `/api` is correct with no CORS involved. This is why
 *   the deployed bundle needs no build-time URL baked into it.
 */
const CONFIGURED_API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.trim();
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]", ""]);

const API_BASE_URL =
  CONFIGURED_API_BASE_URL ||
  (LOCAL_HOSTS.has(window.location.hostname)
    ? "http://localhost:8000/api"
    : "/api");

/**
 * Optional shared secret. The backend only enforces `X-API-Key` when
 * SOURCEWISE_API_KEY is set, so this stays empty in local development.
 */
const API_KEY: string | undefined = import.meta.env.VITE_SOURCEWISE_API_KEY;

const AUTH_HEADERS: Record<string, string> = API_KEY
  ? { "X-API-Key": API_KEY }
  : {};

const JSON_HEADERS: Record<string, string> = {
  "Content-Type": "application/json",
  ...AUTH_HEADERS,
};

export interface SupplierEvaluationResponse {
  profile: {
    supplier_id: string;
    supplier_name: string;
    country: string;
    region: string;
    industry: string;
    years_in_business: number;
    annual_revenue_usd: number;
    credit_rating: string;
    on_time_delivery_pct: number;
    defect_rate_pct: number;
    current_utilisation_pct: number;
    certifications: string[];
    regulatory_violations_last_3y: number;
    export_control_compliant: boolean;
    single_source_risk: boolean;
    geographic_risk_score: number;
    esg_score: number;
    scores: {
      delivery: number;
      quality: number;
      capacity: number;
      financial: number;
      compliance: number;
      composite: number;
    };
    labels: {
      delivery: string;
      quality: string;
      capacity: string;
      financial: string;
      compliance: string;
      overall: string;
    };
    reasons: {
      delivery: string;
      quality: string;
      capacity: string;
      financial: string;
      compliance: string;
    };
    benchmarks: {
      delivery: number;
      quality: number;
      capacity: number;
      financial: number;
      compliance: number;
    };
    risks: Record<
      string,
      { flag: boolean; severity: string; reason: string }
    >;
    flags: Record<string, boolean>;
    missing_fields: string[];
    recommendation: string;
    recommendation_reason: string;
    data_completeness_pct: number;
    confidence_level: string;
    primary_categories?: string[];
    catalogue_rating?: number;
  };
  scorecard: {
    supplier_id: string;
    supplier_name: string;
    category: string;
    dimension_scores: {
      delivery: number;
      quality: number;
      capacity: number;
      financial: number;
      compliance: number;
    };
    dimension_weights: {
      delivery: number;
      quality: number;
      capacity: number;
      financial: number;
      compliance: number;
    };
    weighted_scores: {
      delivery: number;
      quality: number;
      capacity: number;
      financial: number;
      compliance: number;
    };
    composite_score: number;
    overall_label: string;
    recommendation_tier: string;
    strengths: string[];
    weaknesses: string[];
  };
}

/**
 * Sends supplier data and user instructions to the backend for evaluation.
 * 
 * @param supplierData The raw supplier details
 * @param instructions Optional user guidance prompts
 * @returns The synthesized profile and weighted scorecard JSON
 */
export async function evaluateSupplier(
  supplierData: any,
  instructions?: string
): Promise<SupplierEvaluationResponse> {
  const response = await fetch(`${API_BASE_URL}/supplier-evaluation`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      supplier_data: supplierData,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  const data: SupplierEvaluationResponse = await response.json();
  saveLocalHistory({
    workflow: "supplier-evaluation",
    title:
      data.profile?.supplier_name || supplierData?.supplier_name || "Supplier evaluation",
    detail: `Composite ${data.scorecard?.composite_score ?? "n/a"}/100 · ${
      data.scorecard?.recommendation_tier ?? "unrated"
    }`,
    execution_path: (data as any)._meta?.execution_path,
    metrics: {
      composite_score: data.scorecard?.composite_score ?? 0,
      data_completeness_pct: data.profile?.data_completeness_pct ?? 0,
    },
  });
  return data;
}

/**
 * Sends RFQ requirements and quotes to the backend for comparison.
 */
export async function evaluateRfq(
  rfqData: any,
  quotes: any[],
  instructions?: string
): Promise<any> {
  const response = await fetch(`${API_BASE_URL}/rfq-analysis`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      rfq_data: rfqData,
      quotes,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  const data = await response.json();
  saveLocalHistory({
    workflow: "rfq-analysis",
    title: rfqData?.rfq_id || rfqData?.title || "RFQ analysis",
    detail: `${data.total_quotes_analyzed ?? quotes.length} quotes · best ${
      data.best_overall_supplier ?? "n/a"
    }`,
    execution_path: data._meta?.execution_path,
    metrics: { quote_count: data.total_quotes_analyzed ?? quotes.length },
  });
  return data;
}

/**
 * Sends a list of suppliers and instructions to the backend for risk assessment.
 */
export async function assessRisk(
  suppliers: any[],
  instructions?: string
): Promise<any> {
  const response = await fetch(`${API_BASE_URL}/risk-assessment`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      suppliers,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  const data = await response.json();
  saveLocalHistory({
    workflow: "risk-assessment",
    title: `${data.assessments?.length ?? suppliers.length} suppliers assessed`,
    detail: `Highest risk: ${data.highest_risk_supplier ?? "n/a"}`,
    execution_path: data._meta?.execution_path,
    metrics: { supplier_count: data.assessments?.length ?? suppliers.length },
  });
  return data;
}

export interface NegotiationStrategyResponse {
  supplier_id: string;
  supplier_name: string;
  leverage: {
    buyer_power_score: number;
    supplier_power_score: number;
    net_leverage: "buyer_dominant" | "balanced" | "supplier_dominant";
    kraljic_quadrant: "Leverage" | "Strategic" | "Non-Critical" | "Bottleneck";
    leverage_explanation: string;
  };
  batna: {
    batna_strength: "Strong" | "Moderate" | "Weak" | "None";
    batna_description: string;
    batna_value_usd: number;
  };
  objectives: {
    target_unit_price: number;
    stretch_target_price: number;
    walk_away_price: number;
    walk_away_basis?: string;
    quote_vs_walk_away?: "above_walk_away" | "at_or_below_walk_away";
    recommendation?: string;
    total_target_savings_usd: number;
    target_payment_terms_days: number;
    non_price_objectives: string[];
  };
  primary_tactics: string[];
  concession_plan: {
    give_item: string;
    get_item: string;
    concession_trigger: string;
    value_impact: string;
  }[];
  negotiation_priority_matrix: Record<string, string>;
  recommended_opening_move: string;
}

/**
 * Sends supplier data and user instructions to the backend to generate a negotiation strategy.
 */
export async function generateNegotiationStrategy(
  negotiationData: any,
  instructions?: string
): Promise<NegotiationStrategyResponse> {
  const response = await fetch(`${API_BASE_URL}/negotiation-strategy`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      negotiation_data: negotiationData,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  const data: NegotiationStrategyResponse = await response.json();
  saveLocalHistory({
    workflow: "negotiation-strategy",
    title: data.supplier_name || "Negotiation strategy",
    detail: `Target $${data.objectives?.target_unit_price ?? "n/a"} · walk-away $${
      data.objectives?.walk_away_price ?? "n/a"
    }`,
    execution_path: (data as any)._meta?.execution_path,
    metrics: {
      target_unit_price: data.objectives?.target_unit_price ?? 0,
      walk_away_price: data.objectives?.walk_away_price ?? 0,
    },
  });
  return data;
}

/**
 * Sends a list of suppliers and instructions to the backend for procurement recommendation.
 */
export async function generateProcurementRecommendation(
  metadata: any,
  suppliers: any[],
  instructions?: string
): Promise<any> {
  const response = await fetch(`${API_BASE_URL}/procurement-recommendation`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      metadata,
      suppliers,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  const data = await response.json();
  saveLocalHistory({
    workflow: "procurement-recommendation",
    title: data.recommendation?.recommended_winner_name || "Award recommendation",
    detail: `${data.recommendation?.award_type ?? "Recommendation"} · ${
      data.recommendation?.recommended_winner_name ?? "no winner"
    }`,
    execution_path: data._meta?.execution_path,
    metrics: {
      contract_value_usd: data.recommendation?.contract_value_usd ?? 0,
    },
  });
  return data;
}

export interface ChatResponse {
  response: string;
  agent_path: string[];
  execution_path?: string;
}

/**
 * Provenance record attached to every structured workflow response.
 *
 * `execution_path` states which engine produced the payload:
 *  - "adk": a specialist agent's tool produced it through ADK orchestration
 *  - "deterministic": the orchestrator finished without calling its tool
 *  - "deterministic_error": the orchestrator failed (e.g. quota) and the
 *    deterministic skill engine produced the payload
 */
export interface ToolCall {
  agent: string;
  tool: string;
  args: Record<string, unknown>;
}

export interface ExecutionMeta {
  execution_path: string;
  agent_path: string[];
  llm_attempts: number;
  llm_error: string | null;
  duration_ms: number;
  run_id?: string;
  /** Function calls actually made during the run, in order. */
  tool_calls?: ToolCall[];
  /** False when the model changed the submitted data and its result was discarded. */
  args_match?: boolean | null;
  /** ok, not_run, numbers_mismatch or error. */
  ai_summary_status?: string;
}

export interface ComparisonRanking {
  rank: number;
  supplier_id: string;
  supplier_name: string;
  composite_score: number;
  recommendation_tier: string;
}

export interface ComparisonScorecard {
  supplier_id: string;
  supplier_name: string;
  composite_score: number;
  overall_label: string;
  recommendation_tier: string;
  recommendation_reason: string;
  confidence_score: number;
  dimension_scores: Record<string, number>;
  strengths: string[];
  weaknesses: string[];
}

export interface SupplierComparisonResponse {
  category: string;
  scorecards: ComparisonScorecard[];
  rankings: ComparisonRanking[];
  comparison_matrix: Record<string, Record<string, number>>;
  tie_breaker_applied: boolean;
  tie_breaker_details: string;
  _meta?: ExecutionMeta;
}

/**
 * Sends multiple suppliers to the backend for weighted comparison and ranking.
 */
export async function compareSuppliers(
  suppliers: any[],
  category = "general_commodities",
  instructions?: string,
): Promise<SupplierComparisonResponse> {
  const response = await fetch(`${API_BASE_URL}/supplier-comparison`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({
      suppliers,
      category,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
}

export interface HistoryRun {
  run_id: string;
  workflow: string;
  created_at: string;
  execution_path: string;
  agent_path: string[];
  status: string;
  duration_ms: number | null;
}

/**
 * Lists recent workflow runs persisted by the backend.
 */
export async function listHistory(limit = 10): Promise<HistoryRun[]> {
  const response = await fetch(`${API_BASE_URL}/history?limit=${limit}`, {
    headers: AUTH_HEADERS,
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }
  const body = await response.json();
  return body.runs ?? [];
}

export interface DemoDatasetSummary {
  name: string;
  description: string;
  available: boolean;
  records: number;
  kind?: string;
}

export interface HealthResponse {
  status: string;
  model: string;
  cors_origins: string[];
  execution: {
    total_runs: number;
    by_execution_path: Record<string, number>;
  };
  datasets: string[];
}

/**
 * Reads live backend status: model, execution-path counters and datasets.
 */
export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    headers: AUTH_HEADERS,
  });
  if (!response.ok) {
    throw new Error(`API Error (${response.status})`);
  }
  return response.json();
}

/**
 * Lists the curated JSON datasets served by the backend from data/.
 */
export async function getDemoDatasets(): Promise<DemoDatasetSummary[]> {
  const response = await fetch(`${API_BASE_URL}/demo-datasets`, {
    headers: AUTH_HEADERS,
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }
  const body = await response.json();
  return body.datasets ?? [];
}

/**
 * Fetches one curated dataset by name.
 */
export async function getDemoDataset<T = any>(name: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}/demo-datasets/${name}`, {
    headers: AUTH_HEADERS,
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }
  const body = await response.json();
  return body.data as T;
}

export interface ExtractedDocument {
  filename: string;
  content_type: string | null;
  kind: string;
  parser: string;
  pages: number;
  text_chars: number;
  record_count: number;
  records: any[];
  metadata: Record<string, any>;
  warnings: string[];
  fields_seen: string[];
  bytes: number;
}

/**
 * Uploads a document (PDF text layer, CSV, JSON or text) and asks the backend
 * to extract procurement records from it.
 *
 * The backend does the parsing, not the browser: a PDF cannot be read with
 * FileReader.readAsText, so client-side parsing only ever worked for JSON.
 */
export async function extractDocument(
  file: File,
  kind: "supplier" | "suppliers" | "rfq" | "quotes" | "proposal",
): Promise<ExtractedDocument> {
  const form = new FormData();
  form.append("file", file);
  form.append("kind", kind);

  const response = await fetch(`${API_BASE_URL}/extract-document`, {
    method: "POST",
    headers: AUTH_HEADERS,
    body: form,
  });

  if (!response.ok) {
    let detail = `API Error (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }

  return response.json();
}

/**
 * Sends a free-text natural language prompt to the orchestrator via /api/chat.
 * The orchestrator decides which specialist agent(s) to invoke.
 */
export async function sendHomePrompt(
  prompt: string,
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ prompt }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
}
