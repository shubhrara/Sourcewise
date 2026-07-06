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
  NEGOTIATION_LOADING_DURATION_MS,
  NEGOTIATION_LOADING_MESSAGES,
  type NegotiationAnalysisPhase,
  type NegotiationSupplierSource,
} from "@/types/negotiation-strategy";
import { DEMO_SUPPLIERS } from "@/types/supplier-evaluation";

const RESULT_SECTIONS = [
  {
    id: "executive-summary",
    title: "Executive Summary",
    icon: FileText,
    emptyTitle: "No summary available",
    emptyMessage:
      "Executive summary will appear here after strategy generation is connected.",
  },
  {
    id: "negotiation-objectives",
    title: "Negotiation Objectives",
    icon: Target,
    emptyTitle: "No objectives defined",
    emptyMessage:
      "Primary and secondary negotiation objectives will be listed once processing runs.",
  },
  {
    id: "target-price",
    title: "Target Price",
    icon: Flag,
    emptyTitle: "No target price calculated",
    emptyMessage:
      "Target, stretch, and walk-away pricing guidance will appear after analysis.",
  },
  {
    id: "batna",
    title: "BATNA",
    icon: Scale,
    emptyTitle: "No BATNA analysis",
    emptyMessage:
      "Best alternative to a negotiated agreement will be outlined once evaluation is enabled.",
  },
  {
    id: "concession-strategy",
    title: "Concession Strategy",
    icon: Handshake,
    emptyTitle: "No concession plan",
    emptyMessage:
      "Structured concession sequencing and trade-off guidance will surface here.",
  },
  {
    id: "talking-points",
    title: "Talking Points",
    icon: MessageSquare,
    emptyTitle: "No talking points",
    emptyMessage:
      "Key discussion points and leverage arguments will be provided after analysis.",
  },
  {
    id: "negotiation-plan",
    title: "Negotiation Plan",
    icon: ListChecks,
    emptyTitle: "No negotiation plan",
    emptyMessage:
      "Step-by-step negotiation playbook will be displayed once generation completes.",
  },
  {
    id: "downloads",
    title: "Downloads",
    icon: Download,
    emptyTitle: "No exports available",
    emptyMessage:
      "PDF and Markdown strategy report downloads will be offered after generation.",
  },
] as const;

const MANUAL_FIELDS = [
  "Company name",
  "Country",
  "Current quoted price",
  "Contract terms",
  "Key negotiation priorities",
] as const;

export function NegotiationStrategyPage() {
  const [supplierSource, setSupplierSource] =
    useState<NegotiationSupplierSource | null>(null);
  const [demoSupplierId, setDemoSupplierId] = useState(DEMO_SUPPLIERS[0].id);
  const [manualExpanded, setManualExpanded] = useState(false);
  const [instructions, setInstructions] = useState("");
  const [analysisPhase, setAnalysisPhase] =
    useState<NegotiationAnalysisPhase>("idle");

  const handleDataSourceChange = (source: NegotiationSupplierSource) => {
    setSupplierSource(source);
    if (source !== "manual") {
      setManualExpanded(false);
    }
  };

  const handleGenerate = useCallback(() => {
    if (!supplierSource) {
      toast.message("Select a supplier", {
        description: "Choose how you want to provide supplier information.",
      });
      return;
    }

    setAnalysisPhase("loading");

    window.setTimeout(() => {
      setAnalysisPhase("revealed");
      toast.message("Strategy UI complete", {
        description:
          "Results containers are ready. Backend integration will populate them in a future phase.",
      });
    }, NEGOTIATION_LOADING_DURATION_MS);
  }, [supplierSource]);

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
                "text/csv": [".csv"],
              }}
              fileTypeLabel="supplier data"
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
                  {MANUAL_FIELDS.map((field) => (
                    <div
                      key={field}
                      className={cn(
                        field === "Key negotiation priorities" && "sm:col-span-2",
                      )}
                    >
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
        {analysisPhase === "revealed" && (
          <ResultsContainer key="negotiation-results" step={4}>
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
