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
import { EmptyResults } from "@/components/workflow/EmptyResults";
import { PromptBox } from "@/components/workflow/PromptBox";
import { ResultSection } from "@/components/workflow/ResultSection";
import { ResultsContainer } from "@/components/workflow/ResultsContainer";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { UploadCard } from "@/components/workflow/UploadCard";
import { WorkflowHeader } from "@/components/workflow/WorkflowHeader";
import {
  RFQ_LOADING_DURATION_MS,
  RFQ_LOADING_MESSAGES,
  type RfqAnalysisPhase,
} from "@/types/rfq-evaluation";

const RESULT_SECTIONS = [
  {
    id: "executive-summary",
    title: "Executive Summary",
    icon: FileText,
    emptyTitle: "No summary available",
    emptyMessage:
      "Executive summary will appear here after RFQ analysis is connected.",
  },
  {
    id: "compliance-analysis",
    title: "Compliance Analysis",
    icon: ClipboardCheck,
    emptyTitle: "No compliance review",
    emptyMessage:
      "Quote completeness and requirement compliance will be shown here.",
  },
  {
    id: "commercial-analysis",
    title: "Commercial Analysis",
    icon: Coins,
    emptyTitle: "No commercial analysis",
    emptyMessage:
      "Pricing and commercial term comparisons will appear once processing runs.",
  },
  {
    id: "technical-analysis",
    title: "Technical Analysis",
    icon: Wrench,
    emptyTitle: "No technical analysis",
    emptyMessage:
      "Specification alignment and technical scoring will be displayed here.",
  },
  {
    id: "supplier-comparison",
    title: "Supplier Comparison",
    icon: GitCompare,
    emptyTitle: "No comparison matrix",
    emptyMessage:
      "Side-by-side supplier quote comparison will appear after evaluation.",
  },
  {
    id: "recommendation",
    title: "Recommendation",
    icon: CheckCircle2,
    emptyTitle: "No recommendation yet",
    emptyMessage:
      "Award guidance and rationale will surface once analysis is enabled.",
  },
  {
    id: "downloads",
    title: "Downloads",
    icon: Download,
    emptyTitle: "No exports available",
    emptyMessage:
      "PDF and Markdown report downloads will be offered after analysis.",
  },
] as const;

export function RfqAnalysisPage() {
  const [rfqFiles, setRfqFiles] = useState<File[]>([]);
  const [quoteFiles, setQuoteFiles] = useState<File[]>([]);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] = useState<RfqAnalysisPhase>("idle");

  const handleAnalyze = useCallback(() => {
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

    window.setTimeout(() => {
      setAnalysisPhase("revealed");
      toast.message("Analysis UI complete", {
        description:
          "Results containers are ready. Backend integration will populate them in a future phase.",
      });
    }, RFQ_LOADING_DURATION_MS);
  }, [rfqFiles.length, quoteFiles.length]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="RFQ Evaluation"
        subtitle="Compare supplier quotes against RFQ requirements across commercial, technical, and compliance criteria using SourceWise AI."
      />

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
            "text/markdown": [".md"],
          }}
          fileTypeLabel="RFQ"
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
            "text/csv": [".csv"],
            "application/pdf": [".pdf"],
          }}
          fileTypeLabel="quote"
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
        {analysisPhase === "revealed" && (
          <ResultsContainer key="rfq-results" step={5}>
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
