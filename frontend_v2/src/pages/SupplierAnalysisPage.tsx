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
import { EmptyResults } from "@/components/workflow/EmptyResults";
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

const LOADING_DURATION_MS = 5400;

type AnalysisPhase = "idle" | "loading" | "revealed";

export function SupplierAnalysisPage() {
  const [dataSource, setDataSource] = useState<SupplierDataSource | null>(
    null,
  );
  const [demoSupplierId, setDemoSupplierId] = useState(DEMO_SUPPLIERS[0].id);
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<AnalysisPhase>("idle");

  const handleAnalyze = useCallback(() => {
    if (!dataSource) {
      toast.message("Select a data source", {
        description: "Choose how you want to provide supplier information.",
      });
      return;
    }

    setAnalysisPhase("loading");

    window.setTimeout(() => {
      setAnalysisPhase("revealed");
      toast.message("Analysis UI complete", {
        description:
          "Results containers are ready. Backend integration will populate them in a future phase.",
      });
    }, LOADING_DURATION_MS);
  }, [dataSource]);

  const handleDataSourceChange = (source: SupplierDataSource) => {
    setDataSource(source);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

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
              accept={{ "application/json": [".json"] }}
              fileTypeLabel="JSON"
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
                  {[
                    "Company name",
                    "Country",
                    "Industry",
                    "Annual revenue",
                    "Certifications",
                    "Key capabilities",
                  ].map((field) => (
                    <div key={field} className={cn(field === "Key capabilities" && "sm:col-span-2")}>
                      <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                        {field}
                      </label>
                      <input
                        type="text"
                        placeholder={`Enter ${field.toLowerCase()}`}
                        className="w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
                      />
                    </div>
                  ))}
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
        {analysisPhase === "revealed" && (
          <ResultsContainer key="results">
            <ResultSection
              title="Executive Summary"
              icon={RESULT_ICONS["executive-summary"]}
              index={0}
            >
              <EmptyResults
                icon={FileText}
                title="No summary available"
                message="Executive summary will appear here after analysis is connected."
              />
            </ResultSection>

            <ResultSection
              title="Supplier Profile"
              icon={RESULT_ICONS["supplier-profile"]}
              index={1}
            >
              <EmptyResults
                icon={Building2}
                title="No profile data"
                message="Normalized supplier profile fields will be displayed here."
              />
            </ResultSection>

            <ResultSection
              title="Capability Scorecard"
              icon={RESULT_ICONS["capability-scorecard"]}
              index={2}
            >
              <EmptyResults
                icon={BarChart3}
                title="No scorecard generated"
                message="Weighted capability scores will be shown once evaluation runs."
              />
            </ResultSection>

            <ResultSection
              title="Strengths"
              icon={RESULT_ICONS.strengths}
              index={3}
            >
              <EmptyResults
                icon={ThumbsUp}
                title="No strengths identified"
                message="Key supplier strengths will be listed after analysis."
              />
            </ResultSection>

            <ResultSection
              title="Weaknesses"
              icon={RESULT_ICONS.weaknesses}
              index={4}
            >
              <EmptyResults
                icon={ThumbsDown}
                title="No weaknesses identified"
                message="Areas for improvement will appear here after evaluation."
              />
            </ResultSection>

            <ResultSection
              title="Risk Flags"
              icon={RESULT_ICONS["risk-flags"]}
              index={5}
            >
              <EmptyResults
                icon={AlertTriangle}
                title="No risk flags"
                message="Supplier risk indicators will surface once processing is enabled."
              />
            </ResultSection>

            <ResultSection
              title="Recommendation"
              icon={RESULT_ICONS.recommendation}
              index={6}
            >
              <EmptyResults
                icon={CheckCircle2}
                title="No recommendation yet"
                message="Sourcing tier and recommendation rationale will appear here."
              />
            </ResultSection>

            <ResultSection
              title="Downloads"
              icon={RESULT_ICONS.downloads}
              index={7}
            >
              <EmptyResults
                icon={Download}
                title="No exports available"
                message="PDF and Markdown report downloads will be offered after analysis."
              />
            </ResultSection>
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
