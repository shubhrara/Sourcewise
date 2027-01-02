import { AnimatePresence } from "framer-motion";
import {
  AlertTriangle,
  Download,
  FileText,
  Grid3x3,
  Layers,
  ShieldAlert,
  Target,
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
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { assessRisk } from "@/services/api";
import {
  RISK_LOADING_MESSAGES,
  type RiskAnalysisPhase,
} from "@/types/risk-assessment";


const DEMO_SUPPLIERS = [
  {
    supplier_id: "SUP-001",
    supplier_name: "Apex Semiconductor Solutions",
    country: "USA",
    credit_rating: "A",
    years_in_business: 12,
    annual_revenue_usd: 150000000.0,
    on_time_delivery_pct: 98.5,
    defect_rate_pct: 0.05,
    capacity_utilisation_pct: 82.0,
    single_source: false,
    geographic_risk_score: 1.5,
    geopolitical_index: 1.2,
    esg_score: 88.0,
    regulatory_violations_3y: 0,
    has_cyber_cert: true,
    has_bcp_plan: true,
    natural_disaster_exposure_score: 2.0
  },
  {
    supplier_id: "SUP-002",
    supplier_name: "Vanguard Precision Components",
    country: "Taiwan",
    credit_rating: "BBB",
    years_in_business: 8,
    annual_revenue_usd: 75000000.0,
    on_time_delivery_pct: 92.0,
    defect_rate_pct: 0.12,
    capacity_utilisation_pct: 91.0,
    single_source: true,
    geographic_risk_score: 3.5,
    geopolitical_index: 3.8,
    esg_score: 72.0,
    regulatory_violations_3y: 1,
    has_cyber_cert: true,
    has_bcp_plan: false,
    natural_disaster_exposure_score: 4.0
  },
  {
    supplier_id: "SUP-004",
    supplier_name: "Orient Eastern Microtech",
    country: "China",
    credit_rating: "BB",
    years_in_business: 6,
    annual_revenue_usd: 45000000.0,
    on_time_delivery_pct: 86.5,
    defect_rate_pct: 0.28,
    capacity_utilisation_pct: 78.0,
    single_source: false,
    geographic_risk_score: 2.5,
    geopolitical_index: 4.2,
    esg_score: 61.0,
    regulatory_violations_3y: 2,
    has_cyber_cert: false,
    has_bcp_plan: true,
    natural_disaster_exposure_score: 3.0
  }
];

export function RiskAssessmentPage() {
  const [supplierFiles, setSupplierFiles] = useState<File[]>([]);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<RiskAnalysisPhase>("idle");
  const [evaluationResult, setEvaluationResult] = useState<any>(null);

  const handleAnalyze = useCallback(async () => {
    if (supplierFiles.length === 0) {
      toast.message("Upload supplier data", {
        description: "Provide a supplier data file before running risk analysis.",
      });
      return;
    }

    setAnalysisPhase("loading");

    try {
      // 1. Read supplier file
      const file = supplierFiles[0];
      const text = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result as string);
        reader.onerror = () => reject(reader.error);
        reader.readAsText(file);
      });
      const suppliers = JSON.parse(text);
      const suppliersList = Array.isArray(suppliers) ? suppliers : [suppliers];

      // 2. Call backend API
      const result = await assessRisk(suppliersList, instructions);
      setEvaluationResult(result);
      setAnalysisPhase("revealed");
      toast.success("Risk assessment completed successfully.");
    } catch (error: any) {
      console.error("Risk assessment failed:", error);
      setAnalysisPhase("idle");
      toast.error("Assessment Failed", {
        description: error.message || "An error occurred during backend analysis.",
      });
    }
  }, [supplierFiles, instructions]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <WorkflowHeader
          title="Risk Assessment"
          subtitle="Evaluate supplier and supply-chain risk across multiple dimensions with prioritized mitigation guidance using SourceWise AI."
        />
        <div className="flex-shrink-0 self-start md:self-center">
          <Button
            variant="outline"
            onClick={() => {
              const mockFile = new File([JSON.stringify(DEMO_SUPPLIERS)], "suppliers_demo.json", { type: "application/json" });
              setSupplierFiles([mockFile]);
              toast.success("Loaded demo supplier risk dataset.");
            }}
            className="rounded-xl border-primary/20 hover:border-primary/40 text-primary bg-primary/5 hover:bg-primary/10"
          >
            Load Demo Dataset
          </Button>
        </div>
      </div>

      <section className="space-y-4">
        <SectionHeader
          step={1}
          title="Upload Supplier Data"
          description="Provide supplier profile or risk data to assess exposure and mitigation priorities."
        />
        <UploadCard
          label="Drop supplier data here"
          accept={{
            "application/json": [".json"],
          }}
          fileTypeLabel="supplier data"
          onFilesChange={setSupplierFiles}
        />
      </section>

      <section className="space-y-4">
        <SectionHeader
          step={2}
          title="Analysis Instructions"
          description="Optionally guide the assessment with specific risk priorities or focus areas."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Focus on geographic concentration and financial stability risks."
          helperText="Instructions are optional. Leave blank for a standard ten-dimension risk evaluation."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={3}
          title="Analyze Risk"
          description="Run the assessment when your supplier data is ready."
        />
        <AnalysisButton
          label="Analyze Risk"
          onClick={handleAnalyze}
          isLoading={analysisPhase === "loading"}
        />
        <AnimatePresence>
          {analysisPhase === "loading" && (
            <AnalysisLoading
              key="risk-analysis-loading"
              messages={RISK_LOADING_MESSAGES}
            />
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {analysisPhase === "revealed" && evaluationResult && (
          <ResultsContainer
            key="risk-results"
            step={4}
            meta={(evaluationResult as { _meta?: any })?._meta}
          >
            <AiSummary text={evaluationResult.ai_summary} />
            <ResultSection
              title="Executive Summary"
              icon={FileText}
              index={0}
            >
              <div className="space-y-4 text-sm leading-relaxed">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="rounded-xl border border-border bg-muted/20 p-4">
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Lowest Risk Supplier
                    </span>
                    <span className="text-base font-bold text-green-500 block mt-1">
                      {evaluationResult.lowest_risk_supplier}
                    </span>
                  </div>
                  <div className="rounded-xl border border-border bg-muted/20 p-4">
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Highest Risk Supplier
                    </span>
                    <span className="text-base font-bold text-red-500 block mt-1">
                      {evaluationResult.highest_risk_supplier}
                    </span>
                  </div>
                </div>
                <p className="text-muted-foreground text-xs mt-2">
                  Completed ten-dimension risk evaluation for {evaluationResult.assessments?.length} suppliers.
                </p>
              </div>
            </ResultSection>

            <ResultSection
              title="Overall Risk Score"
              icon={ShieldAlert}
              index={1}
            >
              <div className="space-y-4">
                {evaluationResult.assessments?.map((a: any) => (
                  <div key={a.supplier_id} className="space-y-2 border-b border-border pb-4 last:border-0 last:pb-0">
                    <div className="flex justify-between items-center text-sm font-semibold">
                      <span>{a.supplier_name}</span>
                      <span className={cn(
                        "px-2 py-0.5 rounded-full text-xs font-bold",
                        a.overall_risk_rating === "Low" && "bg-green-500/10 text-green-500",
                        a.overall_risk_rating === "Medium" && "bg-yellow-500/10 text-yellow-500",
                        a.overall_risk_rating === "High" && "bg-orange-500/10 text-orange-500",
                        a.overall_risk_rating === "Critical" && "bg-red-500/10 text-red-500"
                      )}>
                        {a.overall_risk_rating} Risk ({a.overall_risk_score.toFixed(1)}/100)
                      </span>
                    </div>
                    <div className="w-full bg-muted rounded-full h-2">
                      <div
                        className={cn(
                          "h-2 rounded-full",
                          a.overall_risk_rating === "Low" && "bg-green-500",
                          a.overall_risk_rating === "Medium" && "bg-yellow-500",
                          a.overall_risk_rating === "High" && "bg-orange-500",
                          a.overall_risk_rating === "Critical" && "bg-red-500"
                        )}
                        style={{ width: `${a.overall_risk_score}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Risk Heatmap"
              icon={Grid3x3}
              index={2}
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-border bg-muted/40">
                      <th className="p-3 font-semibold text-muted-foreground uppercase">Risk Dimension</th>
                      {evaluationResult.assessments?.map((a: any) => (
                        <th key={a.supplier_id} className="p-3 font-semibold text-foreground">{a.supplier_name}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {evaluationResult.risk_heat_map && Object.keys(evaluationResult.risk_heat_map).map((dim) => (
                      <tr key={dim} className="border-b border-border hover:bg-muted/10">
                        <td className="p-3 font-medium text-foreground capitalize">{dim.replace(/_/g, " ")}</td>
                        {evaluationResult.assessments?.map((a: any) => {
                          const score = evaluationResult.risk_heat_map[dim][a.supplier_id] || 0;
                          return (
                            <td key={a.supplier_id} className="p-3">
                              <span className={cn(
                                "px-2 py-1 rounded font-bold inline-block min-w-[40px] text-center",
                                score < 25 && "bg-green-500/10 text-green-600",
                                score >= 25 && score < 50 && "bg-yellow-500/10 text-yellow-600",
                                score >= 50 && score < 75 && "bg-orange-500/10 text-orange-600",
                                score >= 75 && "bg-red-500/10 text-red-600"
                              )}>
                                {score.toFixed(0)}
                              </span>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ResultSection>

            <ResultSection
              title="Risk Dimensions"
              icon={Layers}
              index={3}
            >
              <div className="space-y-6">
                {evaluationResult.assessments?.map((a: any) => (
                  <div key={a.supplier_id} className="space-y-3">
                    <h4 className="text-sm font-bold text-foreground border-l-2 border-primary pl-2">{a.supplier_name}</h4>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {a.dimension_risks && Object.entries(a.dimension_risks).map(([dim, details]: [string, any]) => (
                        <div key={dim} className="rounded-xl border border-border bg-card p-4 space-y-2">
                          <div className="flex justify-between items-start">
                            <span className="text-xs font-semibold text-foreground capitalize">{dim.replace(/_/g, " ")}</span>
                            <span className={cn(
                              "text-[10px] px-1.5 py-0.5 rounded font-bold uppercase",
                              details.severity === "Low" && "bg-green-500/10 text-green-500",
                              details.severity === "Medium" && "bg-yellow-500/10 text-yellow-500",
                              details.severity === "High" && "bg-orange-500/10 text-orange-500",
                              details.severity === "Critical" && "bg-red-500/10 text-red-500"
                            )}>
                              {details.severity}
                            </span>
                          </div>
                          <div className="text-[11px] text-muted-foreground">
                            <div className="flex justify-between mb-1">
                              <span>Likelihood: <strong className="text-foreground">{details.likelihood}/5</strong></span>
                              <span>Impact: <strong className="text-foreground">{details.impact}/5</strong></span>
                            </div>
                            <p className="mt-2 text-foreground font-medium">{details.primary_driver}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Risk Drivers"
              icon={AlertTriangle}
              index={4}
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {evaluationResult.assessments?.map((a: any) => (
                  <div key={a.supplier_id} className="rounded-xl border border-border bg-muted/10 p-4 space-y-3">
                    <h4 className="text-xs font-bold text-foreground uppercase tracking-wider">{a.supplier_name}</h4>
                    <ul className="space-y-2">
                      {a.top_risk_factors?.map((factor: string, idx: number) => (
                        <li key={idx} className="text-xs text-muted-foreground flex items-start gap-2">
                          <span className="text-red-500 mt-0.5">⚠️</span>
                          <span>{factor}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Mitigation Actions"
              icon={Target}
              index={5}
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {evaluationResult.assessments?.map((a: any) => (
                  <div key={a.supplier_id} className="rounded-xl border border-border bg-muted/10 p-4 space-y-3">
                    <h4 className="text-xs font-bold text-foreground uppercase tracking-wider">{a.supplier_name}</h4>
                    <ul className="space-y-2">
                      {a.key_mitigations?.map((mitigation: string, idx: number) => (
                        <li key={idx} className="text-xs text-muted-foreground flex items-start gap-2">
                          <span className="text-green-500 mt-0.5">✓</span>
                          <span>{mitigation}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Downloads"
              icon={Download}
              index={6}
            >
              <div className="flex flex-wrap gap-4">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(evaluationResult, null, 2));
                    const downloadAnchor = document.createElement('a');
                    downloadAnchor.setAttribute("href", dataStr);
                    downloadAnchor.setAttribute("download", "risk_assessment_report.json");
                    document.body.appendChild(downloadAnchor);
                    downloadAnchor.click();
                    downloadAnchor.remove();
                    toast.success("Downloaded risk comparison JSON.");
                  }}
                  className="rounded-xl"
                >
                  <Download className="mr-2 h-4 w-4" />
                  Download Report JSON
                </Button>
              </div>
            </ResultSection>
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
