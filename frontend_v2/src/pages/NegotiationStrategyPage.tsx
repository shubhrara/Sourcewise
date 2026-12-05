import { AnimatePresence } from "framer-motion";
import {
  ChevronDown,
  Download,
  FileText,
  Flag,
  Handshake,
  Inbox,
  ListChecks,
  MessageSquare,
  PenLine,
  Scale,
  Target,
  Upload,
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

  NEGOTIATION_LOADING_MESSAGES,
  type NegotiationAnalysisPhase,
  type NegotiationSupplierSource,
} from "@/types/negotiation-strategy";
import { DEMO_SUPPLIERS } from "@/types/supplier-evaluation";
import { generateNegotiationStrategy, type NegotiationStrategyResponse } from "@/services/api";

const DEMO_NEGOTIATION_PAYLOADS: Record<string, any> = {
  "SUP-001": {
    supplier_id: "SUP-001",
    supplier_name: "Apex Semiconductor Solutions",
    quoted_unit_price: 15.50,
    benchmark_unit_price: 14.20,
    annual_volume: 100000,
    supplier_score: 85.0,
    quality_score: 88.0,
    delivery_score: 92.0,
    market_structure: "oligopoly",
    switching_cost_level: "high",
    has_alternative_supplier: true,
    alternative_unit_price: 15.10,
    current_payment_terms_days: 30,
    target_payment_terms_days: 60,
  },
  "SUP-002": {
    supplier_id: "SUP-002",
    supplier_name: "Vanguard Precision Components",
    quoted_unit_price: 22.00,
    benchmark_unit_price: 20.00,
    annual_volume: 50000,
    supplier_score: 72.0,
    quality_score: 75.0,
    delivery_score: 70.0,
    market_structure: "competitive",
    switching_cost_level: "medium",
    has_alternative_supplier: true,
    alternative_unit_price: 21.00,
    current_payment_terms_days: 30,
    target_payment_terms_days: 90,
  },
};



export function NegotiationStrategyPage() {
  const [supplierSource, setSupplierSource] =
    useState<NegotiationSupplierSource | null>(null);
  const [demoSupplierId, setDemoSupplierId] = useState(DEMO_SUPPLIERS[0].id);
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<NegotiationAnalysisPhase>("idle");

  const [evaluationResult, setEvaluationResult] = useState<NegotiationStrategyResponse | null>(null);
  const [uploadedPayload, setUploadedPayload] = useState<any>(null);

  const [manualName, setManualName] = useState("");
  const [manualQuotedPrice, setManualQuotedPrice] = useState("");
  const [manualBenchmark, setManualBenchmark] = useState("");
  const [manualVolume, setManualVolume] = useState("");
  const [manualSupplierScore, setManualSupplierScore] = useState("");
  const [manualQualityScore, setManualQualityScore] = useState("");
  const [manualDeliveryScore, setManualDeliveryScore] = useState("");
  const [manualMarketStructure, setManualMarketStructure] = useState("competitive");
  const [manualSwitchingCost, setManualSwitchingCost] = useState("medium");
  const [manualHasAlternative, setManualHasAlternative] = useState(true);
  const [manualAlternativePrice, setManualAlternativePrice] = useState("");
  const [manualCurrentTerms, setManualCurrentTerms] = useState("30");
  const [manualTargetTerms, setManualTargetTerms] = useState("60");

  const handleJsonFileChange = useCallback((files: File[]) => {
    if (files.length === 0) return;
    const file = files[0];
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

  const handleDataSourceChange = (source: NegotiationSupplierSource) => {
    setSupplierSource(source);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

  const handleGenerate = useCallback(async () => {
    if (!supplierSource) {
      toast.message("Select a supplier", {
        description: "Choose how you want to provide supplier information.",
      });
      return;
    }

    let payload: any = null;

    if (supplierSource === "demo") {
      payload = DEMO_NEGOTIATION_PAYLOADS[demoSupplierId] || DEMO_NEGOTIATION_PAYLOADS["SUP-001"];
    } else if (supplierSource === "upload") {
      if (!uploadedPayload) {
        toast.error("File not uploaded", {
          description: "Please drop a file or browse for it before running analysis.",
        });
        return;
      }
      payload = uploadedPayload;
    } else if (supplierSource === "manual") {
      // Every figure below comes from the form. Nothing is defaulted or derived
      // silently, because a target price computed from an invented benchmark
      // would look exactly like a real recommendation.
      const quoted = Number(manualQuotedPrice);
      const benchmark = Number(manualBenchmark);
      const volume = Number(manualVolume);
      const scores = [
        Number(manualSupplierScore),
        Number(manualQualityScore),
        Number(manualDeliveryScore),
      ];

      if (!manualName.trim()) {
        toast.error("Company name required", {
          description: "Enter the supplier name for this negotiation.",
        });
        return;
      }
      if (!Number.isFinite(quoted) || quoted <= 0) {
        toast.error("Quoted unit price required", {
          description: "Enter the unit price the supplier actually quoted.",
        });
        return;
      }
      if (!Number.isFinite(benchmark) || benchmark <= 0) {
        toast.error("Benchmark price required", {
          description: "Enter the market benchmark used to judge the quote.",
        });
        return;
      }
      if (!Number.isFinite(volume) || volume <= 0) {
        toast.error("Annual volume required", {
          description: "Enter the annual volume in units.",
        });
        return;
      }
      if (scores.some((value) => !Number.isFinite(value) || value < 0 || value > 100)) {
        toast.error("Supplier scores required", {
          description: "Supplier, quality and delivery scores must be between 0 and 100.",
        });
        return;
      }

      const alternativePrice = Number(manualAlternativePrice);
      if (manualHasAlternative && (!Number.isFinite(alternativePrice) || alternativePrice <= 0)) {
        toast.error("Alternative price required", {
          description: "Enter the alternative supplier's unit price, or clear the alternative option.",
        });
        return;
      }

      payload = {
        supplier_id: "SUP-MANUAL",
        supplier_name: manualName.trim(),
        quoted_unit_price: quoted,
        benchmark_unit_price: benchmark,
        annual_volume: volume,
        total_contract_value: quoted * volume,
        supplier_score: scores[0],
        quality_score: scores[1],
        delivery_score: scores[2],
        market_structure: manualMarketStructure,
        switching_cost_level: manualSwitchingCost,
        has_alternative_supplier: manualHasAlternative,
        alternative_unit_price: manualHasAlternative ? alternativePrice : 0,
        current_payment_terms_days: Number(manualCurrentTerms) || 0,
        target_payment_terms_days: Number(manualTargetTerms) || 0,
      };
    }

    setAnalysisPhase("loading");

    try {
      const result = await generateNegotiationStrategy(payload, instructions);
      setEvaluationResult(result);
      setAnalysisPhase("revealed");
      toast.success("Strategy generated successfully.");
    } catch (error: any) {
      console.error("Negotiation strategy failed:", error);
      setAnalysisPhase("idle");
      toast.error("Generation Failed", {
        description: error.message || "An error occurred during backend analysis.",
      });
    }
  }, [
    supplierSource,
    demoSupplierId,
    uploadedPayload,
    instructions,
    manualName,
    manualQuotedPrice,
    manualBenchmark,
    manualVolume,
    manualSupplierScore,
    manualQualityScore,
    manualDeliveryScore,
    manualMarketStructure,
    manualSwitchingCost,
    manualHasAlternative,
    manualAlternativePrice,
    manualCurrentTerms,
    manualTargetTerms,
  ]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="Negotiation Advisor"
        subtitle="Develop leverage insights, pricing objectives, and structured concession strategies for supplier negotiations using SourceWise AI."
      />

      <section className="space-y-5">
        <SectionHeader
          step={1}
          title="Select Supplier"
          description="Choose how to provide supplier information for strategy development."
        />

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StepCard
            title="Upload Supplier Data"
            description="Import a supplier profile or commercial data file."
            icon={Upload}
            selected={supplierSource === "upload"}
            onSelect={() => handleDataSourceChange("upload")}
          >
            <UploadCard
              label="Drop supplier data here"
              accept={{
                "application/json": [".json"],
              }}
              fileTypeLabel="supplier data"
              onFilesChange={handleJsonFileChange}
            />
          </StepCard>

          <StepCard
            title="Use Demo Dataset"
            description="Explore the workflow with a sample semiconductor supplier."
            icon={Inbox}
            selected={supplierSource === "demo"}
            onSelect={() => handleDataSourceChange("demo")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4">
              <label
                htmlFor="negotiation-demo-supplier"
                className="mb-2 block text-sm font-medium text-foreground"
              >
                Select demo supplier
              </label>
              <div className="relative">
                <select
                  id="negotiation-demo-supplier"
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
            description="Enter supplier and commercial details directly."
            icon={PenLine}
            selected={supplierSource === "manual"}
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
                <div className="mt-4 grid gap-3">
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Company Name</label>
                    <input type="text" value={manualName} onChange={(e) => setManualName(e.target.value)} placeholder="Acme Corp" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Quoted Unit Price</label>
                    <input type="text" value={manualQuotedPrice} onChange={(e) => setManualQuotedPrice(e.target.value)} placeholder="10.50" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Market Benchmark Unit Price</label>
                    <input type="text" value={manualBenchmark} onChange={(e) => setManualBenchmark(e.target.value)} placeholder="9.80" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Annual Volume (units)</label>
                    <input type="text" value={manualVolume} onChange={(e) => setManualVolume(e.target.value)} placeholder="10000" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Supplier Score</label>
                      <input type="text" value={manualSupplierScore} onChange={(e) => setManualSupplierScore(e.target.value)} placeholder="75" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Quality</label>
                      <input type="text" value={manualQualityScore} onChange={(e) => setManualQualityScore(e.target.value)} placeholder="80" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Delivery</label>
                      <input type="text" value={manualDeliveryScore} onChange={(e) => setManualDeliveryScore(e.target.value)} placeholder="80" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Market Structure</label>
                      <select value={manualMarketStructure} onChange={(e) => setManualMarketStructure(e.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm">
                        <option value="competitive">Competitive</option>
                        <option value="oligopoly">Oligopoly</option>
                        <option value="monopoly">Monopoly</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Switching Cost</label>
                      <select value={manualSwitchingCost} onChange={(e) => setManualSwitchingCost(e.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm">
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                      </select>
                    </div>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-muted-foreground">
                    <input type="checkbox" checked={manualHasAlternative} onChange={(e) => setManualHasAlternative(e.target.checked)} className="h-4 w-4 rounded border-border text-primary" />
                    A qualified alternative supplier exists
                  </label>
                  {manualHasAlternative && (
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Alternative Supplier Unit Price</label>
                      <input type="text" value={manualAlternativePrice} onChange={(e) => setManualAlternativePrice(e.target.value)} placeholder="10.00" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
                  )}
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Current Terms (days)</label>
                      <input type="text" value={manualCurrentTerms} onChange={(e) => setManualCurrentTerms(e.target.value)} placeholder="30" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">Target Terms (days)</label>
                      <input type="text" value={manualTargetTerms} onChange={(e) => setManualTargetTerms(e.target.value)} placeholder="60" className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" />
                    </div>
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
          description="Optionally guide the strategy with specific negotiation priorities or constraints."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Prioritize payment terms improvement while maintaining current unit pricing."
          helperText="Instructions are optional. Leave blank for a standard negotiation strategy evaluation."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={3}
          title="Generate Strategy"
          description="Create a negotiation strategy when your supplier selection is ready."
        />
        <AnalysisButton
          label="Generate Strategy"
          onClick={handleGenerate}
          isLoading={analysisPhase === "loading"}
        />
        <AnimatePresence>
          {analysisPhase === "loading" && (
            <AnalysisLoading
              key="negotiation-analysis-loading"
              messages={NEGOTIATION_LOADING_MESSAGES}
            />
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {analysisPhase === "revealed" && evaluationResult && (
          <ResultsContainer
            key="negotiation-results"
            step={4}
            meta={(evaluationResult as { _meta?: any } | null)?._meta}
          >
            
            <ResultSection title="Executive Summary" icon={FileText} index={0}>
              <div className="space-y-4 text-sm leading-relaxed">
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-muted/30 p-3.5 border border-border">
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Leverage</span>
                    <span className="text-xl font-bold text-foreground capitalize">{evaluationResult.leverage.net_leverage.replace('_', ' ')}</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Kraljic Quadrant</span>
                    <span className="text-xl font-bold text-foreground">{evaluationResult.leverage.kraljic_quadrant}</span>
                  </div>
                </div>
                <p className="text-muted-foreground">{evaluationResult.leverage.leverage_explanation}</p>
              </div>
            </ResultSection>

            <ResultSection title="Negotiation Objectives" icon={Target} index={1}>
              <ul className="space-y-2 text-xs">
                {evaluationResult.objectives.non_price_objectives.map((obj, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-muted-foreground">
                    <span className="text-primary font-bold mt-0.5">•</span>
                    <span className="text-foreground">{obj}</span>
                  </li>
                ))}
              </ul>
            </ResultSection>

            <ResultSection title="Target Price" icon={Flag} index={2}>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div className="rounded-xl border border-primary/20 bg-primary/5 p-4">
                  <span className="block text-[10px] font-semibold text-primary uppercase tracking-wider">Target Price</span>
                  <span className="text-xl font-bold text-foreground mt-1 block">${evaluationResult.objectives.target_unit_price}</span>
                </div>
                <div className="rounded-xl border border-border bg-muted/20 p-4">
                  <span className="block text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">Stretch Target</span>
                  <span className="text-xl font-bold text-foreground mt-1 block">${evaluationResult.objectives.stretch_target_price}</span>
                </div>
                <div className="rounded-xl border border-border bg-muted/20 p-4">
                  <span className="block text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">Walk Away Price</span>
                  <span className="text-xl font-bold text-foreground mt-1 block">${evaluationResult.objectives.walk_away_price}</span>
                </div>
              </div>
              {evaluationResult.objectives.recommendation && (
                <div
                  className={cn(
                    "mt-3 rounded-xl border p-3 text-xs leading-relaxed",
                    evaluationResult.objectives.quote_vs_walk_away === "above_walk_away"
                      ? "border-red-500/30 bg-red-500/5 text-red-600 dark:text-red-400"
                      : "border-border bg-muted/20 text-muted-foreground",
                  )}
                >
                  <span className="mb-1 block font-semibold">
                    {evaluationResult.objectives.quote_vs_walk_away === "above_walk_away"
                      ? "Quote exceeds the buyer's walk-away price"
                      : "Quote is within the walk-away price"}
                  </span>
                  <p>{evaluationResult.objectives.recommendation}</p>
                  {evaluationResult.objectives.walk_away_basis && (
                    <p className="mt-1 opacity-80">
                      Walk-away basis: {evaluationResult.objectives.walk_away_basis}.
                    </p>
                  )}
                </div>
              )}
            </ResultSection>

            <ResultSection title="BATNA" icon={Scale} index={3}>
              <div className="space-y-3 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-foreground">Strength:</span>
                  <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-semibold text-secondary-foreground border border-border">
                    {evaluationResult.batna.batna_strength}
                  </span>
                </div>
                <p className="text-muted-foreground">{evaluationResult.batna.batna_description}</p>
              </div>
            </ResultSection>

            <ResultSection title="Concession Strategy" icon={Handshake} index={4}>
              <div className="space-y-4">
                {evaluationResult.concession_plan.map((plan, idx) => (
                  <div key={idx} className="rounded-xl border border-border bg-card p-4 space-y-2 text-xs">
                    <div className="flex justify-between font-semibold">
                      <span className="text-red-500">Give: {plan.give_item}</span>
                      <span className="text-green-500">Get: {plan.get_item}</span>
                    </div>
                    <p className="text-muted-foreground">Trigger: {plan.concession_trigger}</p>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection title="Talking Points" icon={MessageSquare} index={5}>
              <ul className="space-y-2 text-xs">
                {evaluationResult.primary_tactics.map((tactic, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-muted-foreground">
                    <span className="text-primary font-bold mt-0.5">•</span>
                    <span className="text-foreground">{tactic}</span>
                  </li>
                ))}
              </ul>
            </ResultSection>

            <ResultSection title="Negotiation Plan" icon={ListChecks} index={6}>
              <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 text-sm text-primary">
                <span className="font-semibold uppercase tracking-wider block text-[10px] mb-1">Opening Move</span>
                {evaluationResult.recommended_opening_move}
              </div>
            </ResultSection>

            <ResultSection title="Downloads" icon={Download} index={7}>
              <Button
                variant="outline"
                onClick={() => {
                  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(evaluationResult, null, 2));
                  const downloadAnchor = document.createElement('a');
                  downloadAnchor.setAttribute("href", dataStr);
                  downloadAnchor.setAttribute("download", `negotiation_strategy_${evaluationResult.supplier_id}.json`);
                  document.body.appendChild(downloadAnchor);
                  downloadAnchor.click();
                  downloadAnchor.remove();
                  toast.success("Downloaded strategy JSON.");
                }}
                className="rounded-xl"
              >
                <Download className="mr-2 h-4 w-4" />
                Download Strategy JSON
              </Button>
            </ResultSection>

          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
