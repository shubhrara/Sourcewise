const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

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
    risk_flags: string[];
    recommendation: string;
    recommendation_reason: string;
    data_completeness_pct: number;
    confidence_level: string;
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
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      supplier_data: supplierData,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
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
    headers: {
      "Content-Type": "application/json",
    },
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

  return response.json();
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
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      suppliers,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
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
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      negotiation_data: negotiationData,
      instructions: instructions || "",
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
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
    headers: {
      "Content-Type": "application/json",
    },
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

  return response.json();
}

export interface ChatResponse {
  response: string;
  agent_path: string[];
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
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ prompt }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API Error (${response.status}): ${errorText}`);
  }

  return response.json();
}
