import { AnimatePresence } from "framer-motion";
import {
  Award,
  ChevronDown,
  Download,
  FileText,
  Inbox,
  Layout,
  ListTodo,
  PenLine,
  Upload,
} from "lucide-react";
import { useCallback, useState } from "react";
import { toast } from "sonner";

import { AnalysisButton } from "@/components/workflow/AnalysisButton";
import { AnalysisLoading } from "@/components/workflow/AnalysisLoading";
import { PromptBox } from "@/components/workflow/PromptBox";
import { AiSummary } from "@/components/workflow/AiSummary";
import { ResultSection } from "@/components/workflow/ResultSection";
import { ResultsContainer } from "@/components/workflow/ResultsContainer";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { StepCard } from "@/components/workflow/StepCard";
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import { Button } from "@/components/ui/button";
import {
  RECOMMENDATION_LOADING_MESSAGES,
  type ProcurementAnalysisPhase,
  type ProcurementScenarioSource,
} from "@/types/procurement-recommendation";
import {
  extractDocument,
  generateProcurementRecommendation,
} from "@/services/api";

export interface ProcurementRecommendationResponse {
  /** Written by the AI to explain the result. Null when there is none. */
  ai_summary?: string | null;
  metadata: {
    report_id: string;
    title: string;
    category: string;
    author: string;
    created_date: string;
    version: string;
  };
  recommendation: {
    recommended_winner_name: string;
    recommended_winner_id: string;
    award_type: string;
    primary_award_allocation_pct: number;
    secondary_award_allocation_pct: number;
    contract_value_usd: number;
    /** Null when there is no order total or target price to work it out from. */
    projected_savings_usd: number | null;
    executive_summary_text: string;
    approval_level_required: string;
    action_items: string[];
  };
  suppliers: any[];
  markdown_content: string;
}

const DEMO_RECOMMENDATION_PAYLOAD = {
  metadata: {
    report_id: "REP-2026-MICROCHIP",
    title: "Industrial Microcontroller Sourcing",
    category: "Direct Materials — Semiconductors",
    author: "SourceWise AI Procurement Analyst",
    created_date: "2026-07-07",
    version: "1.0",
  },
  suppliers: [
    {
      supplier_id: "SUP-001",
      supplier_name: "Apex Semiconductor Solutions",
      country: "Taiwan",
      years_in_business: 15,
      annual_revenue_usd: 50000000,
      credit_rating: "A",
      scorecard_score: 85.0,
      scorecard_label: "Excellent",
      rfq_unit_price: 15.50,
      rfq_total_cost: 1550000,
      rfq_lead_time_days: 14,
      rfq_compliance_tier: "Qualified",
      overall_risk_score: 25.0,
      overall_risk_rating: "Low",
      max_risk_severity: "Low",
      negotiation_target_price: 14.50,
      negotiation_walk_away: 16.00,
      net_leverage: "buyer_dominant",
      kraljic_quadrant: "Leverage",
      strengths: ["Strong technical capability", "Excellent delivery track record"],
      weaknesses: ["Slightly higher initial quoted price"],
    },
    {
      supplier_id: "SUP-002",
      supplier_name: "Vanguard Precision Components",
      country: "Germany",
      years_in_business: 20,
      annual_revenue_usd: 80000000,
      credit_rating: "AA",
      scorecard_score: 75.0,
      scorecard_label: "Acceptable",
      rfq_unit_price: 18.00,
      rfq_total_cost: 1800000,
      rfq_lead_time_days: 21,
      rfq_compliance_tier: "Qualified",
      overall_risk_score: 45.0,
      overall_risk_rating: "Medium",
      max_risk_severity: "Medium",
      negotiation_target_price: 16.00,
      negotiation_walk_away: 18.50,
      net_leverage: "balanced",
      kraljic_quadrant: "Strategic",
      strengths: ["Highest quality rating", "Financially stable"],
      weaknesses: ["Longer lead times", "Higher price"],
    },
    {
      supplier_id: "SUP-003",
      supplier_name: "Orient Eastern Electronics",
      country: "Vietnam",
      years_in_business: 8,
      annual_revenue_usd: 15000000,
      credit_rating: "BBB",
      scorecard_score: 65.0,
      scorecard_label: "Requires Improvement",
      rfq_unit_price: 12.00,
      rfq_total_cost: 1200000,
      rfq_lead_time_days: 30,
      rfq_compliance_tier: "Conditionally Qualified",
      overall_risk_score: 65.0,
      overall_risk_rating: "High",
      max_risk_severity: "High",
      negotiation_target_price: 11.50,
      negotiation_walk_away: 13.00,
      net_leverage: "supplier_dominant",
      kraljic_quadrant: "Bottleneck",
      strengths: ["Lowest unit price"],
      weaknesses: ["High geographical risk", "Poor compliance score"],
    }
  ],
};

export function ProcurementRecommendationPage() {
  const [scenarioSource, setScenarioSource] =
    useState<ProcurementScenarioSource | null>(null);
  const [demoScenarioId, setDemoScenarioId] = useState("REP-2026-MICROCHIP");
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] =
    useState<ProcurementAnalysisPhase>("idle");

  const [evaluationResult, setEvaluationResult] = useState<ProcurementRecommendationResponse | null>(null);
  const [uploadedPayload, setUploadedPayload] = useState<any>(null);

  // Form states for manual configuration
  const [reportId, setReportId] = useState("REP-2026-MANUAL");
  const [reportTitle, setReportTitle] = useState(
    "Custom Sourcing Award Recommendation",
  );
  const [category, setCategory] = useState("Direct Materials");
  const [author, setAuthor] = useState("SourceWise AI Procurement Analyst");
  const [version, setVersion] = useState("1.0");

  // Manual mode used to borrow the demo supplier list, which meant a "manual"
  // report was silently built from sample data. These rows are the real input.
  type ManualSupplierRow = {
    key: string;
    supplier_name: string;
    country: string;
    scorecard_score: string;
    rfq_unit_price: string;
    overall_risk_score: string;
    negotiation_target_price: string;
  };

  const EMPTY_ROW = (suffix: string): ManualSupplierRow => ({
    key: `SUP-${suffix}`,
    supplier_name: "",
    country: "",
    scorecard_score: "",
    rfq_unit_price: "",
    overall_risk_score: "",
    negotiation_target_price: "",
  });

  const [manualRows, setManualRows] = useState<ManualSupplierRow[]>([
    EMPTY_ROW("A"),
    EMPTY_ROW("B"),
  ]);

  const updateManualRow = (
    key: string,
    field: keyof Omit<ManualSupplierRow, "key">,
    value: string,
  ) => {
    setManualRows((rows) =>
      rows.map((row) => (row.key === key ? { ...row, [field]: value } : row)),
    );
  };

  const handleJsonFileChange = useCallback(async (files: File[]) => {
    if (files.length === 0) return;
    const file = files[0];
    const isPdf =
      file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");

    if (isPdf) {
      try {
        const extracted = await extractDocument(file, "proposal");
        // A proposal document carries report metadata plus one row per supplier.
        setUploadedPayload({
          metadata: extracted.metadata,
          suppliers: extracted.records,
        });
        toast.success("Proposal PDF read by the backend", {
          description: `${extracted.record_count} supplier row(s)${
            extracted.warnings.length ? ` — ${extracted.warnings[0]}` : ""
          }`,
        });
      } catch (err) {
        toast.error("Could not read proposal PDF", {
          description: err instanceof Error ? err.message : String(err),
        });
      }
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const json = JSON.parse(e.target?.result as string);
        setUploadedPayload(json);
        toast.success("JSON Loaded Successfully", { description: file.name });
      } catch (err) {
        toast.error("Failed to parse JSON file", { description: String(err) });
      }
    };
    reader.readAsText(file);
  }, []);

  const handleSourceChange = (source: ProcurementScenarioSource) => {
    setScenarioSource(source);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

  const handleGenerate = useCallback(async () => {
    if (!scenarioSource) {
      toast.message("Select sourcing scenario source", {
        description: "Choose how you want to compile sourcing evaluations.",
      });
      return;
    }

    let payload: any = null;

    if (scenarioSource === "demo") {
      payload = DEMO_RECOMMENDATION_PAYLOAD;
    } else if (scenarioSource === "upload") {
      if (!uploadedPayload) {
        toast.error("File not uploaded", {
          description: "Please drop a file or browse for it before running analysis.",
        });
        return;
      }
      payload = uploadedPayload;
    } else if (scenarioSource === "manual") {
      const selected = manualRows.filter((row) => row.supplier_name.trim() !== "");
      if (selected.length === 0) {
        toast.error("No suppliers entered", {
          description: "Add at least one evaluated supplier before compiling the report.",
        });
        return;
      }

      const suppliers = selected.map((row) => ({
        supplier_id: row.key,
        supplier_name: row.supplier_name.trim(),
        country: row.country.trim() || "Unknown",
        scorecard_score:
          row.scorecard_score.trim() === "" ? NaN : Number(row.scorecard_score),
        rfq_unit_price: Number(row.rfq_unit_price) || 0,
        overall_risk_score: Number(row.overall_risk_score) || 0,
        negotiation_target_price: Number(row.negotiation_target_price) || 0,
      }));

      const invalid = suppliers.find(
        (row) =>
          !Number.isFinite(row.scorecard_score) ||
          row.scorecard_score < 0 ||
          row.scorecard_score > 100,
      );
      if (invalid) {
        toast.error("Scorecard score required", {
          description: `${invalid.supplier_name} needs a scorecard score between 0 and 100.`,
        });
        return;
      }

      payload = {
        metadata: {
          report_id: reportId,
          title: reportTitle,
          category: category,
          author: author,
          version: version,
          created_date: new Date().toISOString().split('T')[0],
        },
        suppliers,
      };
    }

    setAnalysisPhase("loading");

    try {
      const result = await generateProcurementRecommendation(
        payload.metadata,
        payload.suppliers,
        instructions
      );
      setEvaluationResult(result);
      setAnalysisPhase("revealed");
      toast.success("Recommendation generated successfully.");
    } catch (error: any) {
      console.error("Procurement Recommendation failed:", error);
      setAnalysisPhase("idle");
      toast.error("Generation Failed", {
        description: error.message || "An error occurred during backend analysis.",
      });
    }
  }, [scenarioSource, uploadedPayload, instructions, reportId, reportTitle, category, author, version, manualRows]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="Procurement Recommendation"
        subtitle="Synthesize findings across supplier evaluations, RFQ comparisons, and risk profiles into an executive award recommendation and printable report."
      />

      <section className="space-y-5">
        <SectionHeader
          step={1}
          title="Select Sourcing Data"
          description="Choose how to provide evaluations and RFQ results for synthesis."
        />

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StepCard
            title="Upload Sourcing Records"
            description="Import supplier evaluations or quote comparison JSON files."
            icon={Upload}
            selected={scenarioSource === "upload"}
            onSelect={() => handleSourceChange("upload")}
          >
            <UploadCard
              label="Drop sourcing files here"
              accept={{
                "application/json": [".json"],
                "application/pdf": [".pdf"],
              }}
              fileTypeLabel="sourcing files (JSON or PDF)"
              onFilesChange={handleJsonFileChange}
            />
          </StepCard>

          <StepCard
            title="Use Sourcing Demo"
            description="Synthesize results using pre-configured microcontroller evaluations."
            icon={Inbox}
            selected={scenarioSource === "demo"}
            onSelect={() => handleSourceChange("demo")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <label
                htmlFor="demo-scenario-select"
                className="mb-2 block text-sm font-medium text-foreground"
              >
                Select demo scenario
              </label>
              <div className="relative">
                <select
                  id="demo-scenario-select"
                  value={demoScenarioId}
                  onChange={(event) => setDemoScenarioId(event.target.value)}
                  className="w-full appearance-none rounded-xl border border-border bg-card px-4 py-3 pr-10 text-sm text-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                >
                  <option value="REP-2026-MICROCHIP">
                    Industrial Microcontroller Sourcing
                  </option>
                  <option value="REP-2026-LOGISTICS">
                    Global Distribution Sourcing
                  </option>
                </select>
                <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              </div>
              <p className="mt-3 text-xs text-muted-foreground">
                Synthesizes Apex Semiconductor, Vanguard, and Orient Eastern quotes.
              </p>
            </div>
          </StepCard>

          <StepCard
            title="Manual Report Config"
            description="Set report headers and categories manually before compiling."
            icon={PenLine}
            selected={scenarioSource === "manual"}
            onSelect={() => handleSourceChange("manual")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <Button
                variant="outline"
                className="w-full rounded-xl"
                onClick={() => setManualExpanded((curr) => !curr)}
              >
                {manualExpanded ? "Hide parameters" : "Expand parameters"}
              </Button>

              {manualExpanded && (
                <div className="mt-4 grid gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-muted-foreground">
                      Report Reference ID
                    </label>
                    <input
                      type="text"
                      value={reportId}
                      onChange={(e) => setReportId(e.target.value)}
                      className="w-full rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-muted-foreground">
                      Report Title
                    </label>
                    <input
                      type="text"
                      value={reportTitle}
                      onChange={(e) => setReportTitle(e.target.value)}
                      className="w-full rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-muted-foreground">
                      Category
                    </label>
                    <input
                      type="text"
                      value={category}
                      onChange={(e) => setCategory(e.target.value)}
                      className="w-full rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-muted-foreground">
                        Author
                      </label>
                      <input
                        type="text"
                        value={author}
                        onChange={(e) => setAuthor(e.target.value)}
                        className="w-full rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-muted-foreground">
                        Version
                      </label>
                      <input
                        type="text"
                        value={version}
                        onChange={(e) => setVersion(e.target.value)}
                        className="w-full rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                      />
                    </div>
                  </div>

                  <div className="space-y-3 border-t border-border pt-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-muted-foreground">
                        Evaluated suppliers
                      </span>
                      <button
                        type="button"
                        onClick={() => setManualRows((rows) => [...rows, EMPTY_ROW(String.fromCharCode(65 + rows.length))])}
                        className="text-[11px] font-semibold text-primary hover:underline"
                      >
                        + Add supplier
                      </button>
                    </div>

                    {manualRows.map((row) => (
                      <div
                        key={row.key}
                        className="space-y-2 rounded-lg border border-border bg-card p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-[10px] text-muted-foreground">{row.key}</span>
                          {manualRows.length > 1 && (
                            <button
                              type="button"
                              onClick={() =>
                                setManualRows((rows) => rows.filter((r) => r.key !== row.key))
                              }
                              className="text-[11px] text-destructive hover:underline"
                            >
                              Remove
                            </button>
                          )}
                        </div>
                        <input
                          type="text"
                          value={row.supplier_name}
                          onChange={(e) => updateManualRow(row.key, "supplier_name", e.target.value)}
                          placeholder="Supplier name"
                          className="w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                        />
                        <div className="grid grid-cols-2 gap-2">
                          <input
                            type="text"
                            value={row.country}
                            onChange={(e) => updateManualRow(row.key, "country", e.target.value)}
                            placeholder="Country"
                            className="w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                          />
                          <input
                            type="text"
                            value={row.scorecard_score}
                            onChange={(e) => updateManualRow(row.key, "scorecard_score", e.target.value)}
                            placeholder="Scorecard score (0-100)"
                            className="w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                          />
                          <input
                            type="text"
                            value={row.rfq_unit_price}
                            onChange={(e) => updateManualRow(row.key, "rfq_unit_price", e.target.value)}
                            placeholder="RFQ unit price"
                            className="w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                          />
                          <input
                            type="text"
                            value={row.overall_risk_score}
                            onChange={(e) => updateManualRow(row.key, "overall_risk_score", e.target.value)}
                            placeholder="Risk score (0-100)"
                            className="w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                          />
                          <input
                            type="text"
                            value={row.negotiation_target_price}
                            onChange={(e) => updateManualRow(row.key, "negotiation_target_price", e.target.value)}
                            placeholder="Negotiation target price"
                            className="col-span-2 w-full rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-foreground placeholder:text-muted-foreground"
                          />
                        </div>
                      </div>
                    ))}
                    <p className="text-[11px] leading-normal text-muted-foreground">
                      Only these entered figures reach the report. No sample data is mixed in.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </StepCard>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          step={2}
          title="Analysis Instructions"
          description="Optionally guide the synthesis with award preferences, budget constraints, or other objectives."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Emphasize risk mitigation and recommend split-award structure between dual vendors if appropriate."
          helperText="Instructions are optional. Leave blank for a standard award logic synthesis report."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={3}
          title="Generate Recommendation"
          description="Synthesize reports and award findings when sourcing data is configured."
        />
        <AnalysisButton
          label="Synthesize Recommendation"
          onClick={handleGenerate}
          isLoading={analysisPhase === "loading"}
        />
        <AnimatePresence>
          {analysisPhase === "loading" && (
            <AnalysisLoading
              key="rec-analysis-loading"
              messages={RECOMMENDATION_LOADING_MESSAGES}
            />
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {analysisPhase === "revealed" && evaluationResult && (
          <ResultsContainer
            key="rec-results"
            step={4}
            meta={(evaluationResult as { _meta?: any } | null)?._meta}
          >
            
            <AiSummary text={evaluationResult.ai_summary} />
            <ResultSection title="Executive Award Summary" icon={Award} index={0}>
              <div className="space-y-4 text-sm leading-relaxed">
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-muted/30 p-4 border border-border text-center">
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Primary Winner</span>
                    <span className="text-xl font-bold text-foreground text-primary">{evaluationResult.recommendation.recommended_winner_name}</span>
                    <span className="block text-xs font-medium text-muted-foreground mt-1">({evaluationResult.recommendation.primary_award_allocation_pct}% Allocation)</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Award Type</span>
                    <span className="text-xl font-bold text-foreground">{evaluationResult.recommendation.award_type}</span>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-muted/30 p-4 border border-border text-center">
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Total Contract Value</span>
                    <span className="text-xl font-bold text-foreground">${evaluationResult.recommendation.contract_value_usd.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Projected Savings</span>
                    <span className="text-xl font-bold text-green-500">{evaluationResult.recommendation.projected_savings_usd === null ? "Not available" : `$${evaluationResult.recommendation.projected_savings_usd.toLocaleString()}`}</span>
                  </div>
                </div>
                <p className="text-muted-foreground bg-primary/5 p-4 rounded-xl border border-primary/20 text-primary">
                  {evaluationResult.recommendation.executive_summary_text}
                </p>
                <div className="flex items-center gap-2 font-semibold">
                  <span>Approval Required:</span>
                  <span className="bg-secondary px-3 py-1 rounded-full text-xs border border-border text-secondary-foreground">{evaluationResult.recommendation.approval_level_required}</span>
                </div>
              </div>
            </ResultSection>

            <ResultSection title="Sourcing Context" icon={FileText} index={1}>
              <div className="space-y-2 text-sm text-muted-foreground">
                <p><strong className="text-foreground">Report ID:</strong> {evaluationResult.metadata.report_id}</p>
                <p><strong className="text-foreground">Title:</strong> {evaluationResult.metadata.title}</p>
                <p><strong className="text-foreground">Category:</strong> {evaluationResult.metadata.category}</p>
                <p><strong className="text-foreground">Author:</strong> {evaluationResult.metadata.author}</p>
                <p><strong className="text-foreground">Date:</strong> {evaluationResult.metadata.created_date}</p>
              </div>
            </ResultSection>

            <ResultSection title="Supplier Evaluation Matrix" icon={Layout} index={2}>
              <div className="overflow-x-auto rounded-xl border border-border bg-card">
                <table className="w-full text-left text-sm">
                  <thead className="bg-muted/50 text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">Supplier</th>
                      <th className="px-4 py-3 font-medium">Scorecard</th>
                      <th className="px-4 py-3 font-medium">RFQ Price</th>
                      <th className="px-4 py-3 font-medium">Risk Score</th>
                      <th className="px-4 py-3 font-medium">Decision</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {evaluationResult.suppliers.map((sup, idx) => (
                      <tr key={idx} className={sup.procurement_decision === "Award Winner" ? "bg-primary/5" : ""}>
                        <td className="px-4 py-3 font-medium text-foreground">{sup.supplier_name}</td>
                        <td className="px-4 py-3">{sup.scorecard_score.toFixed(1)}</td>
                        <td className="px-4 py-3">${sup.rfq_unit_price.toFixed(2)}</td>
                        <td className="px-4 py-3">{sup.overall_risk_score.toFixed(1)} ({sup.overall_risk_rating})</td>
                        <td className="px-4 py-3 font-semibold text-foreground">{sup.procurement_decision}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ResultSection>

            <ResultSection title="Implementation Roadmap" icon={ListTodo} index={3}>
              <ul className="space-y-2 text-sm">
                {evaluationResult.recommendation.action_items.map((item, idx) => (
                  <li key={idx} className="flex items-start gap-3 text-muted-foreground bg-muted/20 p-3 rounded-lg border border-border">
                    <span className="bg-primary/20 text-primary font-bold w-6 h-6 rounded-full flex items-center justify-center shrink-0">{idx + 1}</span>
                    <span className="mt-0.5">{item}</span>
                  </li>
                ))}
              </ul>
            </ResultSection>

            <ResultSection title="Markdown Report Content" icon={FileText} index={4}>
               <div className="rounded-xl border border-border bg-muted/10 p-4 font-mono text-[11px] whitespace-pre-wrap max-h-96 overflow-y-auto">
                 {evaluationResult.markdown_content}
               </div>
            </ResultSection>

            <ResultSection title="Downloads & Exports" icon={Download} index={5}>
              <div className="flex flex-wrap gap-4">
                <Button
                  variant="outline"
                  onClick={() => {
                    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(evaluationResult, null, 2));
                    const downloadAnchor = document.createElement('a');
                    downloadAnchor.setAttribute("href", dataStr);
                    downloadAnchor.setAttribute("download", `procurement_recommendation_${evaluationResult.metadata.report_id}.json`);
                    document.body.appendChild(downloadAnchor);
                    downloadAnchor.click();
                    downloadAnchor.remove();
                    toast.success("Downloaded report JSON.");
                  }}
                  className="rounded-xl"
                >
                  <Download className="mr-2 h-4 w-4" />
                  Download Data (JSON)
                </Button>
                <Button
                  variant="default"
                  onClick={() => {
                    const dataStr = "data:text/markdown;charset=utf-8," + encodeURIComponent(evaluationResult.markdown_content);
                    const downloadAnchor = document.createElement('a');
                    downloadAnchor.setAttribute("href", dataStr);
                    downloadAnchor.setAttribute("download", `procurement_report_${evaluationResult.metadata.report_id}.md`);
                    document.body.appendChild(downloadAnchor);
                    downloadAnchor.click();
                    downloadAnchor.remove();
                    toast.success("Downloaded Markdown Report.");
                  }}
                  className="rounded-xl"
                >
                  <Download className="mr-2 h-4 w-4" />
                  Download Report (MD)
                </Button>
              </div>
            </ResultSection>

          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
