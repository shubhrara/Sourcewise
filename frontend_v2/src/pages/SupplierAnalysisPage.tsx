import { AnimatePresence } from "framer-motion";
import {
  AlertTriangle,
  BarChart3,
  Building2,
  CheckCircle2,
  ChevronDown,
  Download,
  FileJson,
  FileSpreadsheet,
  FileText,
  Inbox,
  PenLine,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { useCallback, useState } from "react";
import { toast } from "sonner";

import { AnalysisButton } from "@/components/workflow/AnalysisButton";
import { AnalysisLoading } from "@/components/workflow/AnalysisLoading";
import { PromptBox } from "@/components/workflow/PromptBox";
import { ResultSection } from "@/components/workflow/ResultSection";
import { ResultsContainer } from "@/components/workflow/ResultsContainer";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { StepCard } from "@/components/workflow/StepCard";
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  DEMO_SUPPLIERS,
  type SupplierDataSource,
} from "@/types/supplier-evaluation";
import {
  evaluateSupplier,
  extractDocument,
  type SupplierEvaluationResponse,
} from "@/services/api";

const RESULT_ICONS = {
  "executive-summary": FileText,
  "supplier-profile": Building2,
  "capability-scorecard": BarChart3,
  strengths: ThumbsUp,
  weaknesses: ThumbsDown,
  "risk-flags": AlertTriangle,
  recommendation: CheckCircle2,
  downloads: Download,
} as const;

const DEMO_SUPPLIER_PAYLOADS: Record<string, any> = {
  techsemi: {
    supplier_id: "SUP-001",
    supplier_name: "TechSemi Solutions",
    country: "United States",
    region: "North America",
    industry: "Semiconductor manufacturing",
    years_in_business: 18,
    annual_revenue_usd: 450000000.0,
    credit_rating: "A+",
    on_time_delivery_pct: 96.5,
    defect_rate_pct: 0.4,
    current_utilisation_pct: 78.0,
    certifications: ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949"],
    regulatory_violations_last_3y: 0,
    export_control_compliant: true,
    single_source_risk: false,
    geographic_risk_score: 3.5,
    esg_score: 88.0,
    scores: {
      quality: 95.0,
      delivery: 92.0,
      capacity: 85.0,
      financial: 90.0,
      compliance: 95.0,
    },
  },
  globalchip: {
    supplier_id: "SUP-002",
    supplier_name: "GlobalChip Industries",
    country: "Taiwan",
    region: "East Asia",
    industry: "Integrated circuit fabrication",
    years_in_business: 25,
    annual_revenue_usd: 180000000.0,
    credit_rating: "AA",
    on_time_delivery_pct: 94.0,
    defect_rate_pct: 0.8,
    current_utilisation_pct: 82.0,
    certifications: ["ISO 9001", "ISO 14001", "ISO 45001"],
    regulatory_violations_last_3y: 0,
    export_control_compliant: true,
    single_source_risk: false,
    geographic_risk_score: 1.5,
    esg_score: 92.0,
    scores: {
      quality: 92.0,
      delivery: 90.0,
      capacity: 80.0,
      financial: 88.0,
      compliance: 92.0,
    },
  },
  "pacific-logistics": {
    supplier_id: "SUP-003",
    supplier_name: "Pacific Logistics Co.",
    country: "Singapore",
    region: "Southeast Asia",
    industry: "Electronics supply chain",
    years_in_business: 12,
    annual_revenue_usd: 85000000.0,
    credit_rating: "BBB+",
    on_time_delivery_pct: 88.0,
    defect_rate_pct: 2.2,
    current_utilisation_pct: 91.0,
    certifications: ["ISO 9001"],
    regulatory_violations_last_3y: 1,
    export_control_compliant: true,
    single_source_risk: false,
    geographic_risk_score: 2.0,
    esg_score: 74.0,
    scores: {
      quality: 78.0,
      delivery: 82.0,
      capacity: 72.0,
      financial: 75.0,
      compliance: 80.0,
    },
  },
  eurocomponents: {
    supplier_id: "SUP-004",
    supplier_name: "EuroComponents GmbH",
    country: "Germany",
    region: "Europe",
    industry: "Industrial components",
    years_in_business: 4,
    annual_revenue_usd: 12000000.0,
    credit_rating: "B",
    on_time_delivery_pct: 81.0,
    defect_rate_pct: 4.1,
    current_utilisation_pct: 96.0,
    certifications: ["ISO 9001"],
    regulatory_violations_last_3y: 2,
    export_control_compliant: true,
    single_source_risk: true,
    geographic_risk_score: 6.0,
    esg_score: 58.0,
    scores: {
      quality: 62.0,
      delivery: 68.0,
      capacity: 55.0,
      financial: 48.0,
      compliance: 60.0,
    },
  },
};

type AnalysisPhase = "idle" | "loading" | "revealed";

// Supplier records list these as arrays. CSV cells and hand-written JSON often
// carry them as one delimited string ("ISO 9001; ISO 14001"), which the results
// view cannot render, so normalise them before they reach the API.
const SUPPLIER_LIST_FIELDS = ["certifications", "primary_categories", "capabilities", "certifications_held"];

function toStringList(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value.map((item) => String(item).trim()).filter(Boolean);
  }
  if (typeof value === "string") {
    return value
      .split(/[;,|]/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return [];
}

function normaliseSupplierPayload(payload: any): any {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return payload;
  }
  const normalised = { ...payload };
  for (const field of SUPPLIER_LIST_FIELDS) {
    if (field in normalised) {
      normalised[field] = toStringList(normalised[field]);
    }
  }
  return normalised;
}

export function SupplierAnalysisPage() {
  const [dataSource, setDataSource] = useState<SupplierDataSource | null>(
    null,
  );
  const [demoSupplierId, setDemoSupplierId] = useState(DEMO_SUPPLIERS[0].id);
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<AnalysisPhase>("idle");

  // API result states
  const [evaluationResult, setEvaluationResult] = useState<SupplierEvaluationResponse | null>(null);
  const [uploadedPayload, setUploadedPayload] = useState<any>(null);

  // Manual Form States
  const [manualName, setManualName] = useState("PrecisionTech Inc.");
  const [manualCountry, setManualCountry] = useState("United States");
  const [manualIndustry, setManualIndustry] = useState("Semiconductor manufacturing");
  const [manualRevenue, setManualRevenue] = useState("50000000");
  const [manualCertifications, setManualCertifications] = useState("ISO 9001, ISO 14001");
  const [manualCapabilities, setManualCapabilities] = useState("Precision machining");
  const [manualOnTime, setManualOnTime] = useState("92.5");
  const [manualDefectRate, setManualDefectRate] = useState("1.2");
  const [manualUtilisation, setManualUtilisation] = useState("80");
  const [manualCreditRating, setManualCreditRating] = useState("A");

  const handleJsonFileChange = useCallback(async (files: File[]) => {
    if (files.length === 0) return;
    const file = files[0];
    const isPdf =
      file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");

    // A PDF has no readable text in the browser, so it is parsed by the
    // backend; JSON is still handled client-side to avoid a pointless round trip.
    if (isPdf) {
      try {
        const extracted = await extractDocument(file, "supplier");
        setUploadedPayload(normaliseSupplierPayload(extracted.records[0]));
        toast.success("PDF read by the backend", {
          description: `${extracted.parser}, ${extracted.pages} page(s), ${extracted.text_chars} characters${
            extracted.warnings.length ? ` — ${extracted.warnings[0]}` : ""
          }`,
        });
      } catch (err) {
        toast.error("Could not read PDF", {
          description: err instanceof Error ? err.message : String(err),
        });
      }
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const json = JSON.parse(e.target?.result as string);
        setUploadedPayload(normaliseSupplierPayload(json));
        toast.success("JSON Loaded Successfully", { description: file.name });
      } catch (err) {
        toast.error("Failed to parse JSON file", { description: String(err) });
      }
    };
    reader.readAsText(file);
  }, []);

  // CSV is parsed by the backend, exactly like a PDF. A naive split(",") here
  // silently shifted every column after a quoted cell ("ISO 9001, ISO 14001")
  // and only ever read the first data row, which produced a confident-looking
  // score from corrupted fields. The backend uses csv.DictReader, so quoting and
  // all rows are handled properly.
  const handleCsvFileChange = useCallback(async (files: File[]) => {
    if (files.length === 0) return;
    const file = files[0];
    try {
      const extracted = await extractDocument(file, "suppliers");
      if (extracted.records.length > 1) {
        toast.message(`CSV contains ${extracted.records.length} suppliers`, {
          description:
            "Supplier Evaluation scores one supplier per run — using the first row. Use Supplier Comparison for a set.",
        });
      }
      setUploadedPayload(normaliseSupplierPayload(extracted.records[0]));
      toast.success("CSV Loaded Successfully", {
        description: `${file.name} · ${extracted.record_count} row(s) parsed by the backend`,
      });
    } catch (err) {
      toast.error("Failed to parse CSV file", {
        description: err instanceof Error ? err.message : String(err),
      });
    }
  }, []);

  const handleAnalyze = useCallback(async () => {
    if (!dataSource) {
      toast.message("Select a data source", {
        description: "Choose how you want to provide supplier information.",
      });
      return;
    }

    let payload: any = null;

    if (dataSource === "demo") {
      payload = DEMO_SUPPLIER_PAYLOADS[demoSupplierId];
    } else if (dataSource === "json" || dataSource === "csv") {
      if (!uploadedPayload) {
        toast.error("File not uploaded", {
          description: "Please drop a file or browse for it before running analysis.",
        });
        return;
      }
      payload = uploadedPayload;
    } else if (dataSource === "manual") {
      // Only user-entered values are sent. Dimension scores are deliberately
      // omitted so that the backend derives them from the real metrics via
      // run_combined_supplier_evaluation instead of trusting client-side
      // guesses.
      payload = {
        supplier_id: "SUP-MANUAL",
        supplier_name: manualName,
        country: manualCountry,
        industry: manualIndustry,
        years_in_business: 10,
        annual_revenue_usd: parseFloat(manualRevenue) || 0,
        credit_rating: manualCreditRating,
        on_time_delivery_pct: parseFloat(manualOnTime) || 0,
        defect_rate_pct: parseFloat(manualDefectRate) || 0,
        current_utilisation_pct: parseFloat(manualUtilisation) || 0,
        certifications: manualCertifications
          .split(",")
          .map((c) => c.trim())
          .filter(Boolean),
        primary_categories: manualCapabilities
          .split(",")
          .map((c) => c.trim())
          .filter(Boolean),
        regulatory_violations_last_3y: 0,
        export_control_compliant: true,
        single_source_risk: false,
        geographic_risk_score: 2.5,
        esg_score: 80.0,
      };
    }

    setAnalysisPhase("loading");

    try {
      logger_info("Sending supplier data to backend for evaluation...");
      const result = await evaluateSupplier(payload, instructions);
      setEvaluationResult(result);
      setAnalysisPhase("revealed");
      toast.success("Evaluation completed successfully.");
    } catch (error: any) {
      logger_error("Supplier evaluation failed:", error);
      setAnalysisPhase("idle");
      toast.error("Evaluation Failed", {
        description: error.message || "An error occurred during backend analysis.",
      });
    }
  }, [
    dataSource,
    demoSupplierId,
    uploadedPayload,
    instructions,
    manualName,
    manualCountry,
    manualIndustry,
    manualRevenue,
    manualCertifications,
    manualCapabilities,
    manualOnTime,
    manualDefectRate,
    manualUtilisation,
    manualCreditRating,
  ]);

  const handleDataSourceChange = (source: SupplierDataSource) => {
    setDataSource(source);
    setUploadedPayload(null);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

  function logger_info(msg: string) {
    console.info(`[SourceWise-Client] ${msg}`);
  }
  function logger_error(msg: string, err: any) {
    console.error(`[SourceWise-Client] ${msg}`, err);
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="Supplier Evaluation"
        subtitle="Evaluate supplier capabilities, performance, and sourcing suitability using SourceWise AI."
      />

      <section className="space-y-5">
        <SectionHeader
          step={1}
          title="Supplier Data"
          description="Choose how to provide supplier information for evaluation."
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <StepCard
            title="Upload Supplier JSON"
            description="Import a structured supplier profile file."
            icon={FileJson}
            selected={dataSource === "json"}
            onSelect={() => handleDataSourceChange("json")}
          >
            <UploadCard
              label="Drop supplier JSON here"
              accept={{
                "application/json": [".json"],
                "application/pdf": [".pdf"],
              }}
              fileTypeLabel="JSON or PDF"
              onFilesChange={handleJsonFileChange}
            />
          </StepCard>

          <StepCard
            title="Upload CSV"
            description="Import supplier records from a spreadsheet export."
            icon={FileSpreadsheet}
            selected={dataSource === "csv"}
            onSelect={() => handleDataSourceChange("csv")}
          >
            <UploadCard
              label="Drop supplier CSV here"
              accept={{ "text/csv": [".csv"] }}
              fileTypeLabel="CSV"
              onFilesChange={handleCsvFileChange}
            />
          </StepCard>

          <StepCard
            title="Use Demo Dataset"
            description="Explore the workflow with a sample semiconductor supplier."
            icon={Inbox}
            selected={dataSource === "demo"}
            onSelect={() => handleDataSourceChange("demo")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <label
                htmlFor="demo-supplier"
                className="mb-2 block text-sm font-medium text-foreground"
              >
                Select demo supplier
              </label>
              <div className="relative">
                <select
                  id="demo-supplier"
                  value={demoSupplierId}
                  onChange={(event) => setDemoSupplierId(event.target.value)}
                  className="w-full appearance-none rounded-xl border border-border bg-card px-4 py-3 pr-10 text-sm text-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                >
                  {DEMO_SUPPLIERS.map((supplier) => (
                    <option key={supplier.id} value={supplier.id}>
                      {supplier.name} — {supplier.region}
                    </option>
                  ))}
                </select>
                <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              </div>
              {DEMO_SUPPLIERS.filter((s) => s.id === demoSupplierId).map(
                (supplier) => (
                  <p
                    key={supplier.id}
                    className="mt-3 text-xs text-muted-foreground"
                  >
                    {supplier.industry}
                  </p>
                ),
              )}
            </div>
          </StepCard>

          <StepCard
            title="Manual Entry"
            description="Enter supplier details directly in a simple form."
            icon={PenLine}
            selected={dataSource === "manual"}
            onSelect={() => handleDataSourceChange("manual")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <Button
                variant="outline"
                className="w-full rounded-xl"
                onClick={() => setManualExpanded((current) => !current)}
              >
                {manualExpanded ? "Hide form" : "Expand entry form"}
              </Button>

              {manualExpanded && (
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Company Name
                    </label>
                    <input
                      type="text"
                      value={manualName}
                      onChange={(e) => setManualName(e.target.value)}
                      placeholder="Enter company name"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Country
                    </label>
                    <input
                      type="text"
                      value={manualCountry}
                      onChange={(e) => setManualCountry(e.target.value)}
                      placeholder="Enter country"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Industry
                    </label>
                    <input
                      type="text"
                      value={manualIndustry}
                      onChange={(e) => setManualIndustry(e.target.value)}
                      placeholder="Enter industry"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Annual Revenue
                    </label>
                    <input
                      type="text"
                      value={manualRevenue}
                      onChange={(e) => setManualRevenue(e.target.value)}
                      placeholder="Enter revenue"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Certifications
                    </label>
                    <input
                      type="text"
                      value={manualCertifications}
                      onChange={(e) => setManualCertifications(e.target.value)}
                      placeholder="e.g. ISO 9001, ISO 14001"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Key Capabilities
                    </label>
                    <input
                      type="text"
                      value={manualCapabilities}
                      onChange={(e) => setManualCapabilities(e.target.value)}
                      placeholder="e.g. Precision molding"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      On-time Delivery (%)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      value={manualOnTime}
                      onChange={(e) => setManualOnTime(e.target.value)}
                      placeholder="e.g. 92.5"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Defect Rate (%)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      value={manualDefectRate}
                      onChange={(e) => setManualDefectRate(e.target.value)}
                      placeholder="e.g. 1.2"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Capacity Utilisation (%)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      value={manualUtilisation}
                      onChange={(e) => setManualUtilisation(e.target.value)}
                      placeholder="e.g. 80"
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                      Credit Rating
                    </label>
                    <select
                      value={manualCreditRating}
                      onChange={(e) => setManualCreditRating(e.target.value)}
                      className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus:border-primary/40 focus:outline-none"
                    >
                      {["AAA", "AA", "A+", "A", "BBB", "BB", "B", "NR"].map((rating) => (
                        <option key={rating} value={rating}>
                          {rating}
                        </option>
                      ))}
                    </select>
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
          description="Optionally guide the evaluation with specific priorities or focus areas."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Focus on delivery reliability and manufacturing capability."
          helperText="Instructions are optional. Leave blank for a standard capability and performance evaluation."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={3}
          title="Analyze"
          description="Run the supplier evaluation when your data source is ready."
        />
        <AnalysisButton
          onClick={handleAnalyze}
          isLoading={analysisPhase === "loading"}
        />
        <AnimatePresence>
          {analysisPhase === "loading" && (
            <AnalysisLoading key="analysis-loading" />
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {analysisPhase === "revealed" && evaluationResult && (
          <ResultsContainer
            key="results"
            meta={(evaluationResult as { _meta?: any })?._meta}
          >
            <ResultSection
              title="Executive Summary"
              icon={RESULT_ICONS["executive-summary"]}
              index={0}
            >
              <div className="space-y-4 text-sm leading-relaxed">
                {/* The result previously never stated which supplier it had
                    scored: the name was only used in the download filename. */}
                <div className="flex flex-wrap items-baseline gap-2 border-b border-border pb-3">
                  <h3 className="text-base font-bold text-foreground">
                    {evaluationResult.profile.supplier_name}
                  </h3>
                  <span className="rounded-full bg-muted px-2 py-0.5 font-mono text-[10px] text-muted-foreground">
                    {evaluationResult.profile.supplier_id}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-foreground">Sourcing Status:</span>
                  <span
                    className={cn(
                      "rounded-full px-2.5 py-0.5 text-xs font-semibold shadow-sm",
                      evaluationResult.profile.recommendation.includes("Tier 1") ||
                        evaluationResult.profile.recommendation.includes("Preferred")
                        ? "bg-green-500/10 text-green-600 dark:text-green-400"
                        : evaluationResult.profile.recommendation.includes("Conditional")
                        ? "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                        : "bg-red-500/10 text-red-600 dark:text-red-400"
                    )}
                  >
                    {evaluationResult.profile.recommendation}
                  </span>
                </div>
                <p className="text-muted-foreground">
                  {evaluationResult.profile.recommendation_reason}
                </p>
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-muted/30 p-3.5 border border-border">
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Composite Score
                    </span>
                    <span className="text-xl font-bold text-foreground">
                      {evaluationResult.profile.scores.composite.toFixed(1)} / 100
                    </span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Confidence Level
                    </span>
                    <span className="text-xl font-bold text-foreground">
                      {evaluationResult.profile.confidence_level}
                    </span>
                  </div>
                </div>
              </div>
            </ResultSection>

            <ResultSection
              title="Supplier Profile"
              icon={RESULT_ICONS["supplier-profile"]}
              index={1}
            >
              <div className="grid grid-cols-2 gap-x-4 gap-y-3.5 text-xs">
                <div>
                  <span className="block text-muted-foreground">Country / Region</span>
                  <span className="font-medium text-foreground">
                    {evaluationResult.profile.country} ({evaluationResult.profile.region})
                  </span>
                </div>
                <div>
                  <span className="block text-muted-foreground">Industry</span>
                  <span className="font-medium text-foreground">
                    {evaluationResult.profile.industry}
                  </span>
                </div>
                <div>
                  <span className="block text-muted-foreground">Annual Revenue</span>
                  <span className="font-medium text-foreground">
                    ${(evaluationResult.profile.annual_revenue_usd / 1000000).toFixed(1)}M USD
                  </span>
                </div>
                <div>
                  <span className="block text-muted-foreground">Credit Rating</span>
                  <span className="font-medium text-foreground">
                    {evaluationResult.profile.credit_rating}
                  </span>
                </div>
                <div>
                  <span className="block text-muted-foreground">Years in Business</span>
                  <span className="font-medium text-foreground">
                    {evaluationResult.profile.years_in_business} years
                  </span>
                </div>
                <div>
                  <span className="block text-muted-foreground">Capacity Utilisation</span>
                  <span className="font-medium text-foreground">
                    {evaluationResult.profile.current_utilisation_pct}%
                  </span>
                </div>
                <div className="col-span-2">
                  <span className="block text-muted-foreground">Certifications</span>
                  <span className="font-medium text-foreground flex flex-wrap gap-1 mt-1">
                    {evaluationResult.profile.certifications.map((c) => (
                      <span
                        key={c}
                        className="bg-secondary text-secondary-foreground rounded px-1.5 py-0.5 text-[10px] border border-border"
                      >
                        {c}
                      </span>
                    ))}
                  </span>
                </div>
              </div>
            </ResultSection>

            <ResultSection
              title="Capability Scorecard"
              icon={RESULT_ICONS["capability-scorecard"]}
              index={2}
            >
              <div className="space-y-3.5 text-xs">
                {Object.entries(evaluationResult.profile.scores)
                  .filter(([key]) => key !== "composite")
                  .map(([key, val]) => {
                    const label =
                      evaluationResult.profile.labels[
                        key as keyof typeof evaluationResult.profile.labels
                      ];
                    const reason =
                      evaluationResult.profile.reasons[
                        key as keyof typeof evaluationResult.profile.reasons
                      ];
                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex justify-between font-medium">
                          <span className="capitalize text-foreground">{key}</span>
                          <span className="text-muted-foreground">
                            {val.toFixed(1)} —{" "}
                            <span className="text-primary font-semibold">{label}</span>
                          </span>
                        </div>
                        <div className="h-2 w-full rounded-full bg-muted overflow-hidden border border-border">
                          <div
                            className="h-full bg-primary rounded-full"
                            style={{ width: `${val}%` }}
                          />
                        </div>
                        <p className="text-[10px] text-muted-foreground leading-normal mt-0.5">
                          {reason}
                        </p>
                      </div>
                    );
                  })}
              </div>
            </ResultSection>

            <ResultSection
              title="Strengths"
              icon={RESULT_ICONS.strengths}
              index={3}
            >
              <ul className="space-y-2 text-xs">
                {evaluationResult.scorecard.strengths.map((str, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-muted-foreground">
                    <span className="text-green-500 font-bold mt-0.5">✓</span>
                    <span className="text-foreground">{str}</span>
                  </li>
                ))}
              </ul>
            </ResultSection>

            {evaluationResult.scorecard.weaknesses.length > 0 && (
              <ResultSection
                title="Weaknesses"
                icon={RESULT_ICONS.weaknesses}
                index={4}
              >
                <ul className="space-y-2 text-xs">
                  {evaluationResult.scorecard.weaknesses.map((weak, idx) => (
                    <li key={idx} className="flex items-start gap-2 text-muted-foreground">
                      <span className="text-red-500 font-bold mt-0.5">✗</span>
                      <span className="text-foreground">{weak}</span>
                    </li>
                  ))}
                </ul>
              </ResultSection>
            )}

            <ResultSection
              title="Risk Flags"
              icon={RESULT_ICONS["risk-flags"]}
              index={5}
            >
              <div className="space-y-3.5 text-xs">
                {(() => {
                  // The backend returns a `risks` map of
                  // { flag, severity, reason } keyed by risk signal.
                  const activeRisks = Object.entries(
                    evaluationResult.profile.risks ?? {},
                  ).filter(([, risk]) => risk.flag);

                  if (activeRisks.length === 0) {
                    return (
                      <div className="flex gap-2 items-center bg-green-500/5 text-green-700 dark:text-green-400 p-3 rounded-xl border border-green-500/10 font-medium">
                        <span>✓</span>
                        <span>No significant supplier risk flags detected.</span>
                      </div>
                    );
                  }

                  return (
                    <div className="space-y-2">
                      {activeRisks.map(([signal, risk]) => (
                        <div
                          key={signal}
                          className="flex gap-2 items-start bg-red-500/5 text-red-700 dark:text-red-400 p-2.5 rounded-xl border border-red-500/10"
                        >
                          <span className="font-bold mt-0.5">⚠</span>
                          <span>
                            <span className="font-semibold capitalize">
                              {signal.replace(/_/g, " ")}
                              {risk.severity && risk.severity !== "None"
                                ? ` — ${risk.severity}`
                                : ""}
                            </span>
                            <span className="block text-muted-foreground mt-0.5">
                              {risk.reason}
                            </span>
                          </span>
                        </div>
                      ))}
                    </div>
                  );
                })()}

                {(evaluationResult.profile.missing_fields?.length ?? 0) > 0 && (
                  <p className="text-[11px] text-muted-foreground">
                    <span className="font-semibold text-foreground">
                      Not supplied:
                    </span>{" "}
                    {evaluationResult.profile.missing_fields.join(", ")} —
                    data completeness{" "}
                    {evaluationResult.profile.data_completeness_pct?.toFixed(1)}%.
                  </p>
                )}
              </div>
            </ResultSection>

            <ResultSection
              title="Recommendation"
              icon={RESULT_ICONS.recommendation}
              index={6}
            >
              <div className="space-y-3 text-xs">
                <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 text-center">
                  <span className="block text-[10px] font-semibold text-primary uppercase tracking-wider">
                    Suggested Tier
                  </span>
                  <span className="text-xl font-bold text-foreground mt-1 block">
                    {evaluationResult.profile.recommendation}
                  </span>
                </div>
                <p className="text-muted-foreground leading-relaxed">
                  {evaluationResult.profile.recommendation_reason}
                </p>
              </div>
            </ResultSection>

            <ResultSection
              title="Downloads"
              icon={RESULT_ICONS.downloads}
              index={7}
            >
              <div className="flex flex-col gap-2">
                <Button
                  variant="outline"
                  onClick={() => {
                    const dataStr =
                      "data:text/json;charset=utf-8," +
                      encodeURIComponent(JSON.stringify(evaluationResult, null, 2));
                    const downloadAnchor = document.createElement("a");
                    downloadAnchor.setAttribute("href", dataStr);
                    downloadAnchor.setAttribute(
                      "download",
                      `${evaluationResult.profile.supplier_name}_evaluation_report.json`
                    );
                    document.body.appendChild(downloadAnchor);
                    downloadAnchor.click();
                    downloadAnchor.remove();
                    toast.success("Structured JSON downloaded successfully.");
                  }}
                  className="w-full text-xs py-2 rounded-xl flex items-center justify-center gap-2"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Structured JSON
                </Button>
              </div>
            </ResultSection>
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
