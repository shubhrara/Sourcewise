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
  Scale,
  Upload,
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
import {
  RECOMMENDATION_LOADING_DURATION_MS,
  RECOMMENDATION_LOADING_MESSAGES,
  type ProcurementAnalysisPhase,
  type ProcurementScenarioSource,
} from "@/types/procurement-recommendation";

const RESULT_SECTIONS = [
  {
    id: "executive-award-summary",
    title: "Executive Award Summary",
    icon: Award,
    emptyTitle: "No summary available",
    emptyMessage:
      "Executive summary of the recommended winner and award structure will be shown here.",
  },
  {
    id: "sourcing-context",
    title: "Sourcing Context",
    icon: FileText,
    emptyTitle: "No context details",
    emptyMessage:
      "Synthesized sourcing background, scopes, and target boundaries will render after generation.",
  },
  {
    id: "supplier-evaluation-matrix",
    title: "Supplier Evaluation Matrix",
    icon: Layout,
    emptyTitle: "No scorecard breakdown",
    emptyMessage:
      "Comprehensive matrix comparing suppliers side-by-side will surface here.",
  },
  {
    id: "detailed-recommendation-rationale",
    title: "Detailed Rationale & Trade-offs",
    icon: Scale,
    emptyTitle: "No recommendation rationale",
    emptyMessage:
      "Risk adjustments, commercial savings, and comparative selection rationale will be listed.",
  },
  {
    id: "implementation-roadmap",
    title: "Next Steps & Roadmap",
    icon: ListTodo,
    emptyTitle: "No roadmap outlined",
    emptyMessage:
      "Implementation steps, negotiation focus areas, and milestone plan will appear here.",
  },
  {
    id: "downloads",
    title: "Downloads & Exports",
    icon: Download,
    emptyTitle: "No exports available",
    emptyMessage:
      "Markdown and HTML report document files will be available for download after analysis.",
  },
] as const;

export function ProcurementRecommendationPage() {
  const [scenarioSource, setScenarioSource] =
    useState<ProcurementScenarioSource | null>(null);
  const [demoScenarioId, setDemoScenarioId] = useState("REP-2026-MICROCHIP");
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] =
    useState<ProcurementAnalysisPhase>("idle");

  // Form states for manual configuration
  const [reportId, setReportId] = useState("REP-2026-MICROCHIP");
  const [reportTitle, setReportTitle] = useState(
    "Microcontroller Sourcing Award Recommendation",
  );
  const [category, setCategory] = useState("Direct Materials — Semiconductors");
  const [author, setAuthor] = useState("SourceWise AI Procurement Analyst");
  const [version, setVersion] = useState("1.0");

  const handleSourceChange = (source: ProcurementScenarioSource) => {
    setScenarioSource(source);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

  const handleGenerate = useCallback(() => {
    if (!scenarioSource) {
      toast.message("Select sourcing scenario source", {
        description: "Choose how you want to compile sourcing evaluations.",
      });
      return;
    }

    setAnalysisPhase("loading");

    window.setTimeout(() => {
      setAnalysisPhase("revealed");
      toast.message("Recommendation UI complete", {
        description:
          "Report synthesis completed. Backend integration will populate detailed findings in a future phase.",
      });
    }, RECOMMENDATION_LOADING_DURATION_MS);
  }, [scenarioSource]);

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
              }}
              fileTypeLabel="sourcing files"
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
        {analysisPhase === "revealed" && (
          <ResultsContainer key="rec-results" step={4}>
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
