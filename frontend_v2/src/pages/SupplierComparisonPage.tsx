import { AnimatePresence } from "framer-motion";
import {
  BarChart3,
  Download,
  FileJson,
  GitCompare,
  Inbox,
  Layers,
  Trophy,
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
  compareSuppliers,
  getDemoDataset,
  type SupplierComparisonResponse,
} from "@/services/api";

const CATEGORIES = [
  { value: "general_commodities", label: "General commodities" },
  { value: "direct_materials", label: "Direct materials" },
  { value: "logistics_services", label: "Logistics services" },
  { value: "software_it", label: "Software / IT" },
  { value: "critical_components", label: "Critical components" },
];

const DEMO_SELECTION_SIZE = 6;

type DataSource = "catalogue" | "json";
type Phase = "idle" | "loading" | "revealed";

export function SupplierComparisonPage() {
  const [dataSource, setDataSource] = useState<DataSource | null>(null);
  const [uploadedSuppliers, setUploadedSuppliers] = useState<any[] | null>(null);
  const [category, setCategory] = useState(CATEGORIES[0].value);
  const [instructions, setInstructions] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [result, setResult] = useState<SupplierComparisonResponse | null>(null);

  const handleJsonFileChange = useCallback((files: File[]) => {
    if (files.length === 0) return;
    const file = files[0];
    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        const parsed = JSON.parse(event.target?.result as string);
        const list = Array.isArray(parsed) ? parsed : parsed?.suppliers;
        if (!Array.isArray(list) || list.length === 0) {
          throw new Error("Expected a JSON array of suppliers.");
        }
        setUploadedSuppliers(list);
        toast.success("Suppliers loaded", {
          description: `${list.length} supplier record(s) from ${file.name}`,
        });
      } catch (error) {
        toast.error("Failed to parse supplier file", {
          description: String(error),
        });
      }
    };
    reader.readAsText(file);
  }, []);

  const handleAnalyze = useCallback(async () => {
    if (!dataSource) {
      toast.message("Select a data source", {
        description: "Load the catalogue dataset or upload a supplier file.",
      });
      return;
    }

    setPhase("loading");
    try {
      let suppliers: any[];
      if (dataSource === "catalogue") {
        // Served by the backend from data/suppliers.json - the canonical demo
        // dataset, not a copy embedded in the client.
        const dataset = await getDemoDataset<any[]>("suppliers");
        suppliers = dataset.slice(0, DEMO_SELECTION_SIZE);
      } else {
        if (!uploadedSuppliers) {
          toast.error("No suppliers loaded", {
            description: "Drop a supplier JSON file before running the comparison.",
          });
          setPhase("idle");
          return;
        }
        suppliers = uploadedSuppliers;
      }

      const comparison = await compareSuppliers(suppliers, category, instructions);
      setResult(comparison);
      setPhase("revealed");
      toast.success(`Compared ${comparison.rankings.length} suppliers.`);
    } catch (error: any) {
      console.error("[SourceWise-Client] Supplier comparison failed:", error);
      setPhase("idle");
      toast.error("Comparison failed", {
        description: error.message || "An error occurred during comparison.",
      });
    }
  }, [category, dataSource, instructions, uploadedSuppliers]);

  const ranked = result?.rankings ?? [];
  const winner = ranked[0];
  const scorecards = result?.scorecards ?? [];
  const matrixDimensions = result
    ? Object.keys(result.comparison_matrix ?? {})
    : [];

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-12 pb-12">
      <WorkflowHeader
        title="Supplier Comparison"
        subtitle="Rank multiple suppliers side-by-side using weighted, category-aware scorecards."
      />

      <section className="space-y-5">
        <SectionHeader
          step={1}
          title="Supplier Set"
          description="Compare the curated catalogue dataset or your own supplier records."
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <StepCard
            title="Use Catalogue Dataset"
            description={`Compares the top ${DEMO_SELECTION_SIZE} suppliers from the backend catalogue.`}
            icon={Inbox}
            selected={dataSource === "catalogue"}
            onSelect={() => setDataSource("catalogue")}
          >
            <div className="rounded-xl border border-border bg-muted/20 p-4 text-xs text-muted-foreground">
              Served from <span className="font-mono">data/suppliers.json</span> via
              <span className="font-mono"> GET /api/demo-datasets/suppliers</span>.
            </div>
          </StepCard>

          <StepCard
            title="Upload Supplier JSON"
            description="Import an array of supplier records to compare."
            icon={FileJson}
            selected={dataSource === "json"}
            onSelect={() => setDataSource("json")}
          >
            <UploadCard
              label="Drop supplier JSON here"
              accept={{ "application/json": [".json"] }}
              fileTypeLabel="JSON"
              onFilesChange={handleJsonFileChange}
            />
            {uploadedSuppliers && (
              <p className="mt-2 text-xs text-muted-foreground">
                {uploadedSuppliers.length} supplier record(s) ready.
              </p>
            )}
          </StepCard>
        </div>

        <div className="rounded-xl border border-border bg-muted/20 p-4">
          <label
            htmlFor="comparison-category"
            className="mb-2 block text-sm font-medium text-foreground"
          >
            Procurement category
          </label>
          <select
            id="comparison-category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            className="w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-foreground focus:border-primary/40 focus:outline-none focus:ring-2 focus:ring-primary/20"
          >
            {CATEGORIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
          <p className="mt-2 text-xs text-muted-foreground">
            The category selects the dimension weighting used by the scoring skill.
          </p>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          step={2}
          title="Analysis Instructions"
          description="Optionally prioritise specific dimensions or constraints."
        />
        <PromptBox
          value={instructions}
          onChange={setInstructions}
          placeholder="Example: Weight delivery reliability heavily; we cannot tolerate stockouts."
          helperText="Instructions are optional. Leave blank for the category default weighting."
        />
      </section>

      <section className="space-y-6">
        <SectionHeader
          step={3}
          title="Compare"
          description="Run the comparison when your supplier set is ready."
        />
        <AnalysisButton
          label="Compare Suppliers"
          onClick={handleAnalyze}
          isLoading={phase === "loading"}
        />
        <AnimatePresence>
          {phase === "loading" && <AnalysisLoading key="comparison-loading" />}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {phase === "revealed" && result && (
          <ResultsContainer key="comparison-results" step={4} meta={result?._meta}>
            <ResultSection title="Executive Summary" icon={Trophy} index={0}>
              <div className="space-y-4 text-sm leading-relaxed">
                <div className="rounded-xl border border-primary/20 bg-primary/5 p-4">
                  <span className="block text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
                    Highest ranked supplier
                  </span>
                  <span className="mt-1 block text-lg font-bold text-foreground">
                    {winner?.supplier_name ?? "—"}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    Composite score {winner ? winner.composite_score.toFixed(1) : "—"}/100 ·{" "}
                    {winner?.recommendation_tier ?? "—"}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">
                  Compared {ranked.length} suppliers in the{" "}
                  <span className="font-semibold text-foreground">{result.category}</span>{" "}
                  category.
                  {result.tie_breaker_applied && (
                    <>
                      {" "}
                      A tie-break was applied: {result.tie_breaker_details}
                    </>
                  )}
                </p>
                {result._meta && (
                  <p className="text-[11px] text-muted-foreground">
                    Execution path:{" "}
                    <span className="font-mono">{result._meta.execution_path}</span>
                    {result._meta.agent_path.length > 0 && (
                      <> · agents: {result._meta.agent_path.join(" → ")}</>
                    )}{" "}
                    · {result._meta.duration_ms} ms
                  </p>
                )}
              </div>
            </ResultSection>

            <ResultSection title="Ranking" icon={GitCompare} index={1}>
              <div className="overflow-x-auto text-xs">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="border-b border-border">
                      <th className="py-2 pr-4 font-semibold text-muted-foreground">#</th>
                      <th className="py-2 pr-4 font-semibold text-muted-foreground">
                        Supplier
                      </th>
                      <th className="py-2 px-2 font-semibold text-muted-foreground text-center">
                        Composite
                      </th>
                      <th className="py-2 px-2 font-semibold text-muted-foreground text-center">
                        Tier
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {ranked.map((row) => (
                      <tr key={row.supplier_id} className="border-b border-border/50">
                        <td className="py-2 pr-4 font-medium text-muted-foreground">
                          {row.rank}
                        </td>
                        <td className="py-2 pr-4 font-medium text-foreground">
                          {row.supplier_name}
                        </td>
                        <td className="py-2 px-2 text-center font-bold text-foreground">
                          {row.composite_score.toFixed(1)}
                        </td>
                        <td className="py-2 px-2 text-center">
                          <span
                            className={cn(
                              "rounded px-1.5 py-0.5 text-[10px] font-semibold",
                              row.recommendation_tier.includes("Preferred")
                                ? "bg-green-500/10 text-green-600 dark:text-green-400"
                                : row.recommendation_tier.includes("Approved")
                                ? "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                                : "bg-red-500/10 text-red-600 dark:text-red-400",
                            )}
                          >
                            {row.recommendation_tier}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </ResultSection>

            {matrixDimensions.length > 0 && (
              <ResultSection title="Dimension Matrix" icon={Layers} index={2}>
                <div className="overflow-x-auto text-xs">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-border">
                        <th className="py-2 pr-4 font-semibold text-muted-foreground">
                          Dimension
                        </th>
                        {scorecards.map((card) => (
                          <th
                            key={card.supplier_id}
                            className="py-2 px-2 font-semibold text-foreground text-center"
                          >
                            {card.supplier_name}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {matrixDimensions.map((dimension) => (
                        <tr key={dimension} className="border-b border-border/50">
                          <td className="py-2 pr-4 font-medium text-muted-foreground capitalize">
                            {dimension}
                          </td>
                          {scorecards.map((card) => {
                            const value =
                              result.comparison_matrix[dimension]?.[card.supplier_id];
                            return (
                              <td
                                key={`${dimension}-${card.supplier_id}`}
                                className="py-2 px-2 text-center text-foreground"
                              >
                                {typeof value === "number" ? value.toFixed(1) : "—"}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </ResultSection>
            )}

            <ResultSection title="Scorecard Detail" icon={BarChart3} index={3}>
              <div className="space-y-4">
                {scorecards.map((card) => (
                  <div
                    key={card.supplier_id}
                    className="border-b border-border last:border-0 pb-4 last:pb-0 text-xs"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-semibold text-sm text-foreground">
                        {card.supplier_name}
                      </span>
                      <span className="font-bold text-foreground">
                        {card.composite_score.toFixed(1)}/100 · {card.overall_label}
                      </span>
                    </div>
                    <p className="text-muted-foreground mb-2">
                      {card.recommendation_reason}
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <div>
                        <span className="font-semibold text-green-600 dark:text-green-400">
                          Strengths
                        </span>
                        <ul className="mt-1 space-y-1 text-muted-foreground">
                          {card.strengths.length > 0 ? (
                            card.strengths.map((item, index) => (
                              <li key={index}>• {item}</li>
                            ))
                          ) : (
                            <li>None recorded</li>
                          )}
                        </ul>
                      </div>
                      <div>
                        <span className="font-semibold text-red-600 dark:text-red-400">
                          Weaknesses
                        </span>
                        <ul className="mt-1 space-y-1 text-muted-foreground">
                          {card.weaknesses.length > 0 ? (
                            card.weaknesses.map((item, index) => (
                              <li key={index}>• {item}</li>
                            ))
                          ) : (
                            <li>None recorded</li>
                          )}
                        </ul>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ResultSection>

            <ResultSection title="Downloads" icon={Download} index={4}>
              <Button
                variant="outline"
                onClick={() => {
                  const dataStr =
                    "data:text/json;charset=utf-8," +
                    encodeURIComponent(JSON.stringify(result, null, 2));
                  const anchor = document.createElement("a");
                  anchor.setAttribute("href", dataStr);
                  anchor.setAttribute("download", "supplier_comparison.json");
                  document.body.appendChild(anchor);
                  anchor.click();
                  anchor.remove();
                  toast.success("Comparison JSON downloaded.");
                }}
                className="w-full text-xs py-2 rounded-xl flex items-center justify-center gap-2"
              >
                <Download className="h-3.5 w-3.5" />
                Download Comparison JSON
              </Button>
            </ResultSection>
          </ResultsContainer>
        )}
      </AnimatePresence>
    </div>
  );
}
