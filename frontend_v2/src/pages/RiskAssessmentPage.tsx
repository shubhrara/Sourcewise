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
import { EmptyResults } from "@/components/workflow/EmptyResults";
import { PromptBox } from "@/components/workflow/PromptBox";
import { ResultSection } from "@/components/workflow/ResultSection";
import { ResultsContainer } from "@/components/workflow/ResultsContainer";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import {
  RISK_LOADING_DURATION_MS,
  RISK_LOADING_MESSAGES,
  type RiskAnalysisPhase,
} from "@/types/risk-assessment";

const RESULT_SECTIONS = [
  {
    id: "executive-summary",
    title: "Executive Summary",
    icon: FileText,
    emptyTitle: "No summary available",
    emptyMessage:
      "Executive summary will appear here after risk analysis is connected.",
  },
  {
    id: "overall-risk-score",
    title: "Overall Risk Score",
    icon: ShieldAlert,
    emptyTitle: "No risk score calculated",
    emptyMessage:
      "Composite risk score will be displayed once evaluation runs.",
  },
  {
    id: "risk-heatmap",
    title: "Risk Heatmap",
    icon: Grid3x3,
    emptyTitle: "Heatmap not available",
    emptyMessage:
      "Likelihood and impact heatmap visualization will render here after analysis.",
  },
  {
    id: "risk-dimensions",
    title: "Risk Dimensions",
    icon: Layers,
    emptyTitle: "No dimension breakdown",
    emptyMessage:
      "Per-dimension risk scores across all evaluation criteria will appear here.",
  },
  {
    id: "risk-drivers",
    title: "Risk Drivers",
    icon: AlertTriangle,
    emptyTitle: "No risk drivers identified",
    emptyMessage:
      "Primary factors contributing to supplier risk will be listed after evaluation.",
  },
  {
    id: "mitigation-actions",
    title: "Mitigation Actions",
    icon: Target,
    emptyTitle: "No mitigation actions",
    emptyMessage:
      "Prioritized mitigation recommendations will surface once processing is enabled.",
  },
  {
    id: "downloads",
    title: "Downloads",
    icon: Download,
    emptyTitle: "No exports available",
    emptyMessage:
      "PDF and Markdown risk report downloads will be offered after analysis.",
  },
] as const;

export function RiskAssessmentPage() {
  const [supplierFiles, setSupplierFiles] = useState<File[]>([]);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] =
    useState<RiskAnalysisPhase>("idle");

  const handleAnalyze = useCallback(() => {
    if (supplierFiles.length === 0) {
      toast.message("Upload supplier data", {
        description: "Provide a supplier data file before running risk analysis.",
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
    }, RISK_LOADING_DURATION_MS);
  }, [supplierFiles.length]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="Risk Assessment"
        subtitle="Evaluate supplier and supply-chain risk across multiple dimensions with prioritized mitigation guidance using SourceWise AI."
      />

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
            "text/csv": [".csv"],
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
        {analysisPhase === "revealed" && (
          <ResultsContainer key="risk-results" step={4}>
            {RESULT_SECTIONS.map((section, index) => {
              const Icon = section.icon;

              return (
                <ResultSection
                  key={section.id}
                  title={section.title}
                  icon={Icon}
                  index={index}
                >
                  <EmptyResults
                    icon={Icon}
                    title={section.emptyTitle}
                    message={section.emptyMessage}
                  />
                </ResultSection>
              );
            })}
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
