import { AnimatePresence } from "framer-motion";
import {
  CheckCircle2,
  ClipboardCheck,
  Coins,
  Download,
  FileText,
  GitCompare,
  Wrench,
} from "lucide-react";
import { useCallback, useState } from "react";
import { toast } from "sonner";

import { AnalysisButton } from "@/components/workflow/AnalysisButton";
import { AnalysisLoading } from "@/components/workflow/AnalysisLoading";
import { PromptBox } from "@/components/workflow/PromptBox";
import { ResultSection } from "@/components/workflow/ResultSection";
import { ResultsContainer } from "@/components/workflow/ResultsContainer";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { evaluateRfq, extractDocument } from "@/services/api";
import {
  RFQ_LOADING_MESSAGES,
  type RfqAnalysisPhase,
} from "@/types/rfq-evaluation";

const DEMO_RFQ_DOCUMENT = {
  rfq_id: "RFQ-2026-MICROCHIP",
  title: "Industrial Grade Microcontroller Unit Sourcing",
  buyer_name: "SourceWise Procurement Enterprise",
  target_unit_price: 42.50,
  target_lead_time_days: 21,
  target_payment_terms_days: 60,
  required_incoterms: "DDP",
  required_quantity: 25000,
  currency: "USD",
  required_certifications: ["ISO 9001", "ISO 27001"]
};

const DEMO_QUOTES = [
  {
    quote_id: "Q-APEX-01",
    supplier_id: "SUP-001",
    supplier_name: "Apex Semiconductor Solutions",
    unit_price: 40.00,
    total_price: 1000000.0,
    moq: 5000,
    lead_time_days: 18,
    incoterms: "DDP",
    payment_terms_days: 60,
    currency: "USD",
    validity_days: 60,
    certifications_provided: ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949"]
  },
  {
    quote_id: "Q-VANGUARD-01",
    supplier_id: "SUP-002",
    supplier_name: "Vanguard Precision Components",
    unit_price: 44.20,
    total_price: 1105000.0,
    moq: 2500,
    lead_time_days: 20,
    incoterms: "DDP",
    payment_terms_days: 45,
    currency: "USD",
    validity_days: 45,
    certifications_provided: ["ISO 9001", "ISO 14001"]
  },
  {
    quote_id: "Q-ORIENT-01",
    supplier_id: "SUP-004",
    supplier_name: "Orient Eastern Microtech",
    unit_price: 36.50,
    total_price: 912500.0,
    moq: 10000,
    lead_time_days: 35,
    incoterms: "FOB",
    payment_terms_days: 30,
    currency: "USD",
    validity_days: 30,
    certifications_provided: ["ISO 9001"]
  }
];

export function RfqAnalysisPage() {
  const [rfqFiles, setRfqFiles] = useState<File[]>([]);
  const [quoteFiles, setQuoteFiles] = useState<File[]>([]);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<RfqAnalysisPhase>("idle");
  const [evaluationResult, setEvaluationResult] = useState<any>(null);

  const handleAnalyze = useCallback(async () => {
    if (rfqFiles.length === 0) {
      toast.message("Upload an RFQ document", {
        description: "Provide the RFQ file before running analysis.",
      });
      return;
    }

    if (quoteFiles.length === 0) {
      toast.message("Upload supplier quotes", {
        description: "Add at least one supplier quote file to compare.",
      });
      return;
    }

    setAnalysisPhase("loading");

    try {
      // Reads either a JSON file (one record, or an array) or a PDF, which the
      // backend extracts. A PDF quotation table can yield several quotes, so
      // the result is always normalised to an array here.
      const loadRecords = async (
        file: File,
        kind: "rfq" | "quotes",
      ): Promise<any[]> => {
        const isPdf =
          file.type === "application/pdf" ||
          file.name.toLowerCase().endsWith(".pdf");
        if (isPdf) {
          const extracted = await extractDocument(file, kind);
          return extracted.records;
        }
        const text = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result as string);
          reader.onerror = () => reject(reader.error);
          reader.readAsText(file);
        });
        const parsed = JSON.parse(text);
        return Array.isArray(parsed) ? parsed : [parsed];
      };

      // 1. RFQ document
      const rfqJson = (await loadRecords(rfqFiles[0], "rfq"))[0];

      // 2. Supplier quotes (one JSON file per quote, or one PDF holding a table)
      const quoteGroups = await Promise.all(
        quoteFiles.map((file) => loadRecords(file, "quotes")),
      );
      const quotesJsons = quoteGroups.flat();

      // 3. Call backend API
      const result = await evaluateRfq(rfqJson, quotesJsons, instructions);
      setEvaluationResult(result);
      setAnalysisPhase("revealed");
      toast.success("RFQ Evaluation completed successfully.");
    } catch (error: any) {
      console.error("RFQ evaluation failed:", error);
      setAnalysisPhase("idle");
      toast.error("Evaluation Failed", {
        description: error.message || "An error occurred during backend analysis.",
      });
    }
  }, [rfqFiles, quoteFiles, instructions]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <WorkflowHeader
          title="RFQ Evaluation"
          subtitle="Compare supplier quotes against RFQ requirements across commercial, technical, and compliance criteria using SourceWise AI."
        />
        <div className="flex-shrink-0 self-start md:self-center">
          <Button
            variant="outline"
            onClick={() => {
              const mockRfqFile = new File([JSON.stringify(DEMO_RFQ_DOCUMENT)], "rfq_demo.json", { type: "application/json" });
              const mockQuoteFiles = DEMO_QUOTES.map((q, idx) => new File([JSON.stringify(q)], `quote_demo_${idx + 1}.json`, { type: "application/json" }));
              setRfqFiles([mockRfqFile]);
              setQuoteFiles(mockQuoteFiles);
              toast.success("Loaded demo RFQ and supplier quotes dataset.");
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
          title="Upload RFQ"
          description="Provide the request for quotation document to define evaluation criteria."
        />
        <UploadCard
          label="Drop RFQ document here"
          accept={{
            "application/json": [".json"],
            "application/pdf": [".pdf"],
          }}
          fileTypeLabel="RFQ (JSON or PDF)"
          onFilesChange={setRfqFiles}
        />
      </section>

      <section className="space-y-4">
        <SectionHeader
          step={2}
          title="Upload Supplier Quotes"
          description="Add one or more supplier quote files for side-by-side evaluation."
        />
        <UploadCard
          label="Drop supplier quote files here"
          accept={{
            "application/json": [".json"],
            "application/pdf": [".pdf"],
          }}
          fileTypeLabel="quote (JSON or PDF)"
          multiple
          onFilesChange={setQuoteFiles}
        />
      </section>

      <section className="space-y-4">
        <SectionHeader
          step={3}
          title="Analysis Instructions"
          description="Optionally guide the evaluation with specific priorities or focus areas."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Prioritize delivery timeline and warranty terms over unit cost."
          helperText="Instructions are optional. Leave blank for a standard RFQ compliance and commercial evaluation."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={4}
          title="Analyze RFQ"
          description="Run the evaluation when your RFQ and supplier quotes are ready."
        />
        <AnalysisButton
          label="Analyze RFQ"
          onClick={handleAnalyze}
          isLoading={analysisPhase === "loading"}
        />
        <AnimatePresence>
          {analysisPhase === "loading" && (
            <AnalysisLoading
              key="rfq-analysis-loading"
              messages={RFQ_LOADING_MESSAGES}
            />
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {analysisPhase === "revealed" && evaluationResult && (
          <ResultsContainer
            key="rfq-results"
            step={5}
            meta={(evaluationResult as { _meta?: any })?._meta}
          >
            <ResultSection
              title="Executive Summary"
              icon={FileText}
              index={0}
            >
              <div className="space-y-4 text-sm leading-relaxed">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="rounded-xl border border-border bg-muted/20 p-4">
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Best Overall Supplier
                    </span>
                    <span className="text-base font-bold text-foreground block mt-1">
                      {evaluationResult.best_overall_supplier}
                    </span>
                  </div>
                  <div className="rounded-xl border border-border bg-muted/20 p-4">
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Best Commercial Supplier
                    </span>
                    <span className="text-base font-bold text-foreground block mt-1">
                      {evaluationResult.best_commercial_supplier}
                    </span>
                  </div>
                  <div className="rounded-xl border border-border bg-muted/20 p-4">
                    <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                      Best Technical Supplier
                    </span>
                    <span className="text-base font-bold text-foreground block mt-1">
                      {evaluationResult.best_technical_supplier}
                    </span>
                  </div>
                </div>
                
                <p className="text-muted-foreground text-xs mt-2">
                  Analyzed {evaluationResult.total_quotes_analyzed} supplier quotes for RFQ <span className="font-semibold text-foreground">{evaluationResult.rfq_title || evaluationResult.rfq_id}</span>.
                </p>
              </div>
            </ResultSection>

            <ResultSection
              title="Compliance Analysis"
              icon={ClipboardCheck}
              index={1}
            >
              <div className="space-y-4">
                {evaluationResult.evaluations.map((evalItem: any) => (
                  <div key={evalItem.supplier_id} className="border-b border-border last:border-0 pb-4 last:pb-0 text-xs">
                    <div className="flex justify-between items-center mb-2">
                      <span className="font-semibold text-sm text-foreground">{evalItem.supplier_name}</span>
                      <span
                        className={cn(
                          "rounded-full px-2.5 py-0.5 text-[10px] font-semibold",
                          evalItem.completeness.is_fully_compliant
                            ? "bg-green-500/10 text-green-600 dark:text-green-400"
                            : "bg-red-500/10 text-red-600 dark:text-red-400"
                        )}
                      >
                        {evalItem.completeness.is_fully_compliant ? "Fully Compliant" : "Non-Compliant"}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-muted-foreground">
                      <div>
                        <span className="font-medium text-foreground">Completeness:</span> {evalItem.completeness.completeness_pct}%
                      </div>
                      <div>
                        <span className="font-medium text-foreground">Ambiguities Detected:</span> {evalItem.completeness.ambiguities_detected.length}
                      </div>
                    </div>
                    {evalItem.completeness.missing_mandatory_fields.length > 0 && (
                      <div className="mt-2 text-red-600 dark:text-red-400">
                        <span className="font-semibold">Missing Fields:</span> {evalItem.completeness.missing_mandatory_fields.join(", ")}
                      </div>
                    )}
                    {evalItem.completeness.ambiguities_detected.length > 0 && (
                      <div className="mt-1 text-amber-600 dark:text-amber-400">
                        <span className="font-semibold">Ambiguities:</span> {evalItem.completeness.ambiguities_detected.join(", ")}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Commercial Analysis"
              icon={Coins}
              index={2}
            >
              <div className="space-y-4">
                {evaluationResult.evaluations.map((evalItem: any) => (
                  <div key={evalItem.supplier_id} className="border-b border-border last:border-0 pb-4 last:pb-0 text-xs">
                    <div className="flex justify-between items-center mb-2">
                      <span className="font-semibold text-sm text-foreground">{evalItem.supplier_name}</span>
                      <span className="font-bold text-foreground">Score: {evalItem.commercial_eval.commercial_score.toFixed(1)}/100</span>
                    </div>
                    <div className="grid grid-cols-2 gap-y-2 gap-x-4 text-muted-foreground">
                      <div>
                        <span className="font-medium text-foreground">Unit Price:</span> ${evalItem.commercial_eval.unit_price}
                      </div>
                      <div>
                        <span className="font-medium text-foreground">Total Cost:</span> ${evalItem.commercial_eval.total_cost.toLocaleString()}
                      </div>
                      <div>
                        <span className="font-medium text-foreground">Price Variance:</span>{" "}
                        <span className={cn(evalItem.commercial_eval.price_variance_pct <= 0 ? "text-green-500" : "text-red-500")}>
                          {evalItem.commercial_eval.price_variance_pct > 0 ? "+" : ""}{evalItem.commercial_eval.price_variance_pct}%
                        </span>
                      </div>
                      <div>
                        <span className="font-medium text-foreground">MOQ Compliance:</span> {evalItem.commercial_eval.moq_compliance ? "Yes" : "No"}
                      </div>
                      <div className="col-span-2">
                        <span className="font-medium text-foreground">Payment Terms:</span> {evalItem.commercial_eval.payment_term_comment}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Technical Analysis"
              icon={Wrench}
              index={3}
            >
              <div className="space-y-4">
                {evaluationResult.evaluations.map((evalItem: any) => (
                  <div key={evalItem.supplier_id} className="border-b border-border last:border-0 pb-4 last:pb-0 text-xs">
                    <div className="flex justify-between items-center mb-2">
                      <span className="font-semibold text-sm text-foreground">{evalItem.supplier_name}</span>
                      <span className="font-bold text-foreground">Score: {evalItem.technical_eval.technical_score.toFixed(1)}/100</span>
                    </div>
                    <div className="space-y-1.5 text-muted-foreground">
                      <div>
                        <span className="font-medium text-foreground">Spec Compliance:</span> {evalItem.technical_eval.spec_compliance_pct}%
                      </div>
                      <div>
                        <span className="font-medium text-foreground">Certifications Met:</span>{" "}
                        <span className="flex flex-wrap gap-1 mt-1">
                          {evalItem.technical_eval.certifications_met.map((c: string) => (
                            <span key={c} className="bg-secondary text-secondary-foreground rounded px-1.5 py-0.5 text-[10px] border border-border">
                              {c}
                            </span>
                          ))}
                          {evalItem.technical_eval.certifications_met.length === 0 && "None"}
                        </span>
                      </div>
                      {evalItem.technical_eval.missing_certifications.length > 0 && (
                        <div className="text-red-500">
                          <span className="font-semibold">Missing Certifications:</span> {evalItem.technical_eval.missing_certifications.join(", ")}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection
              title="Supplier Comparison"
              icon={GitCompare}
              index={4}
            >
              <div className="overflow-x-auto text-xs">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="py-2 pr-4 font-semibold text-muted-foreground">Metric</th>
                      {evaluationResult.evaluations.map((e: any) => (
                        <th key={e.supplier_id} className="py-2 px-2 font-semibold text-foreground text-center">
                          {e.supplier_name}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Overall Score</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center font-bold text-foreground">
                          {e.overall_score.toFixed(1)}/100
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Recommendation Tier</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center">
                          <span className={cn(
                            "rounded px-1.5 py-0.5 text-[10px] font-semibold",
                            e.recommendation_tier === "Qualified" || e.recommendation_tier === "Preferred"
                              ? "bg-green-500/10 text-green-600 dark:text-green-400"
                              : "bg-red-500/10 text-red-600 dark:text-red-400"
                          )}>
                            {e.recommendation_tier}
                          </span>
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Unit Price</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center text-foreground">
                          ${e.commercial_eval.unit_price}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Total Cost</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center text-foreground">
                          ${e.commercial_eval.total_cost.toLocaleString()}
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Quoted Lead Time</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center text-foreground">
                          {e.delivery_eval.quoted_lead_time_days} days
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Technical Score</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center text-foreground">
                          {e.technical_eval.technical_score.toFixed(1)}%
                        </td>
                      ))}
                    </tr>
                    <tr className="border-b border-border/50">
                      <td className="py-2 pr-4 font-medium text-muted-foreground">Delivery Score</td>
                      {evaluationResult.evaluations.map((e: any) => (
                        <td key={e.supplier_id} className="py-2 px-2 text-center text-foreground">
                          {e.delivery_eval.delivery_score.toFixed(1)}%
                        </td>
                      ))}
                    </tr>
                  </tbody>
                </table>
              </div>
            </ResultSection>

            <ResultSection
              title="Recommendation"
              icon={CheckCircle2}
              index={5}
            >
              <div className="space-y-4">
                {evaluationResult.rankings.map((rankItem: any) => {
                  const fullEval = evaluationResult.evaluations.find((e: any) => e.supplier_id === rankItem.supplier_id);
                  return (
                    <div key={rankItem.supplier_id} className="border-b border-border last:border-0 pb-4 last:pb-0 text-xs">
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary/10 text-[10px] font-bold text-primary">
                            #{rankItem.rank}
                          </span>
                          <span className="font-semibold text-sm text-foreground">{rankItem.supplier_name}</span>
                        </div>
                        <span className="font-bold text-foreground">Rank Score: {rankItem.overall_score.toFixed(1)}</span>
                      </div>
                      <p className="text-muted-foreground mb-2">
                        {fullEval?.recommendation_reason || `Ranked #${rankItem.rank} with an overall score of ${rankItem.overall_score}.`}
                      </p>
                    </div>
                  );
                })}
              </div>
            </ResultSection>

            <ResultSection
              title="Downloads"
              icon={Download}
              index={6}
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
                      `rfq_${evaluationResult.rfq_id}_comparison_report.json`
                    );
                    document.body.appendChild(downloadAnchor);
                    downloadAnchor.click();
                    downloadAnchor.remove();
                    toast.success("Structured RFQ comparison JSON downloaded successfully.");
                  }}
                  className="w-full text-xs py-2 rounded-xl flex items-center justify-center gap-2"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Comparison JSON
                </Button>
              </div>
            </ResultSection>
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
