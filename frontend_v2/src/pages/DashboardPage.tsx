import { motion, AnimatePresence } from "framer-motion";
import {
  Clock,
  Database,
  Download,
  HardDrive,
  Loader2,
  Route,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/home/EmptyState";
import { HeroSection } from "@/components/home/HeroSection";
import { PromptBox } from "@/components/workflow/PromptBox";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { WorkflowCard } from "@/components/home/WorkflowCard";
import { Button } from "@/components/ui/button";
import {
  EXAMPLE_PROMPTS,
  SAMPLE_DATASETS,
  WORKFLOWS,
} from "@/types/home";
import {
  listHistory,
  sendHomePrompt,
  type ChatResponse,
  type HistoryRun,
} from "@/services/api";
import {
  LOCAL_HISTORY_EVENT,
  clearLocalHistory,
  exportLocalHistory,
  importLocalHistory,
  loadLocalHistory,
  type LocalHistoryEntry,
} from "@/services/localHistory";

export function DashboardPage() {
  const [prompt, setPrompt] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<ChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recommendedWorkflowId, setRecommendedWorkflowId] = useState<string | null>(null);
  const [recentRuns, setRecentRuns] = useState<HistoryRun[]>([]);
  const [localRuns, setLocalRuns] = useState<LocalHistoryEntry[]>([]);
  const importInputRef = useRef<HTMLInputElement | null>(null);

  // Browser-local summaries survive a Render restart; server history does not.
  useEffect(() => {
    const refresh = () => setLocalRuns(loadLocalHistory());
    refresh();
    window.addEventListener(LOCAL_HISTORY_EVENT, refresh);
    return () => window.removeEventListener(LOCAL_HISTORY_EVENT, refresh);
  }, []);

  const handleExportLocal = () => {
    const blob = new Blob([exportLocalHistory()], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `sourcewise-browser-history-${new Date()
      .toISOString()
      .slice(0, 10)}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
    toast.success("Exported browser-local history", {
      description: `${localRuns.length} summar${localRuns.length === 1 ? "y" : "ies"} saved to a JSON file.`,
    });
  };

  const handleImportLocal = async (file?: File) => {
    if (!file) return;
    try {
      const result = importLocalHistory(await file.text());
      setLocalRuns(result.entries);
      toast.success("Imported browser-local history", {
        description: `${result.imported} summar${result.imported === 1 ? "y" : "ies"} merged into this browser.`,
      });
    } catch (err) {
      toast.error("Import failed", {
        description: err instanceof Error ? err.message : String(err),
      });
    } finally {
      if (importInputRef.current) importInputRef.current.value = "";
    }
  };

  const handleClearLocal = () => {
    clearLocalHistory();
    setLocalRuns([]);
    toast.message("Browser-local history cleared", {
      description: "Only summaries stored in this browser were removed.",
    });
  };

  // Load persisted runs on mount and refresh after each new analysis.
  useEffect(() => {
    let cancelled = false;
    listHistory(6)
      .then((runs) => {
        if (!cancelled) setRecentRuns(runs);
      })
      .catch(() => {
        /* history is a convenience surface; ignore transport errors */
      });
    return () => {
      cancelled = true;
    };
  }, [result]);

  const handleSend = async () => {
    const trimmed = prompt.trim();
    if (!trimmed) {
      toast.message("Enter a prompt to get started", {
        description: "Describe a supplier, RFQ, or procurement question.",
      });
      return;
    }

    setIsLoading(true);
    setResult(null);
    setError(null);
    setRecommendedWorkflowId(null);

    try {
      const response = await sendHomePrompt(trimmed);
      setResult(response);

      // Detect which workflow is recommended based on name in response text
      const responseText = response.response;
      const recommended = WORKFLOWS.find(w => {
        // e.g. "Supplier Evaluation", "RFQ Evaluation", "Risk Assessment", "Negotiation Strategy", "Procurement Recommendation"
        return responseText.toLowerCase().includes(w.title.toLowerCase());
      });
      
      if (recommended) {
        setRecommendedWorkflowId(recommended.id);
      }
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "An unexpected error occurred.";
      setError(message);
      toast.error("Analysis failed", { description: message });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-16 pb-12">
      <div className="flex flex-col gap-10 pt-4">
        <HeroSection />
        <PromptBox
          value={prompt}
          onChange={setPrompt}
          showSendButton={!isLoading}
          onSend={handleSend}
        />
      </div>

      {/* Loading state */}
      <AnimatePresence>
        {isLoading && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="flex items-center gap-3 rounded-2xl border border-primary/20 bg-primary/5 px-6 py-5"
          >
            <Loader2 className="h-5 w-5 animate-spin text-primary" />
            <p className="text-sm font-medium text-foreground">
              Analysing your request via the orchestrator…
            </p>
          </motion.div>
        )}
      </AnimatePresence>

      {/* AI Response */}
      <AnimatePresence>
        {result && (
          <motion.section
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.35 }}
          >
            <SectionHeader
              title="AI Response"
              description="Generated by the SourceWise orchestrator and specialist agents."
            />
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
              {/* Agent path badge strip */}
              {result.agent_path.length > 0 && (
                <div className="mb-4 flex flex-wrap items-center gap-2">
                  <Route className="h-4 w-4 text-muted-foreground" />
                  {result.agent_path.map((agent) => (
                    <span
                      key={agent}
                      className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary"
                    >
                      {agent}
                    </span>
                  ))}
                </div>
              )}

              {/* Execution provenance */}
              {result.execution_path && (
                <p className="mb-4 text-xs text-muted-foreground">
                  Execution path:{" "}
                  <span className="font-mono text-foreground">
                    {result.execution_path}
                  </span>
                </p>
              )}

              {/* Response body */}
              <div className="prose prose-sm max-w-none dark:prose-invert whitespace-pre-wrap text-foreground">
                {result.response}
              </div>
            </div>
          </motion.section>
        )}
      </AnimatePresence>

      {/* Error display */}
      <AnimatePresence>
        {error && !isLoading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="rounded-2xl border border-destructive/30 bg-destructive/5 px-6 py-5 text-sm text-destructive"
          >
            {error}
          </motion.div>
        )}
      </AnimatePresence>

      <section>
        <SectionHeader
          title="Workflows"
          description="Choose a guided workflow to structure your procurement analysis."
        />
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {WORKFLOWS.map((workflow, index) => (
            <WorkflowCard
              key={workflow.id}
              workflow={workflow}
              index={index}
              isRecommended={workflow.id === recommendedWorkflowId}
            />
          ))}
        </div>
      </section>

      <section>
        <SectionHeader
          title="Example Prompts"
          description="Click a prompt to try it in the input above."
        />
        <div className="flex flex-wrap gap-3">
          {EXAMPLE_PROMPTS.map((example, index) => (
            <motion.button
              key={example.id}
              type="button"
              initial={{ opacity: 0, scale: 0.95 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true }}
              transition={{ delay: index * 0.05, duration: 0.3 }}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setPrompt(example.text)}
              className="rounded-full border border-border bg-card px-4 py-2.5 text-sm text-foreground shadow-sm transition-colors hover:border-primary/40 hover:bg-primary/5"
            >
              {example.text}
            </motion.button>
          ))}
        </div>
      </section>

      <section>
        <SectionHeader
          title="Sample Datasets"
          description="Demo data available for exploration across procurement workflows."
        />
        <div className="grid gap-4 sm:grid-cols-2">
          {SAMPLE_DATASETS.map((dataset, index) => {
            const Icon = dataset.icon;

            return (
              <motion.article
                key={dataset.id}
                initial={{ opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: "-40px" }}
                transition={{ delay: index * 0.06, duration: 0.35 }}
                className="flex gap-4 rounded-2xl border border-border bg-card p-5 shadow-sm"
              >
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-secondary text-secondary-foreground">
                  <Icon className="h-5 w-5 text-primary" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold text-foreground">
                      {dataset.name}
                    </h3>
                    <span className="rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
                      {dataset.tag}
                    </span>
                  </div>
                  <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
                    {dataset.description}
                  </p>
                </div>
              </motion.article>
            );
          })}
        </div>
      </section>

      <section>
        <SectionHeader
          title="Recent Analyses"
          description="Stored by the backend instance, newest first. On Render Free this list resets when the instance restarts."
        />
        {recentRuns.length === 0 ? (
          <EmptyState
            icon={Clock}
            title="No analyses yet"
            message="Start by evaluating a supplier or RFQ."
          />
        ) : (
          <div className="space-y-2">
            {recentRuns.map((run) => (
              <div
                key={run.run_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-card px-4 py-3 text-sm shadow-sm"
              >
                <div className="flex items-center gap-3">
                  <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-medium text-secondary-foreground">
                    {run.workflow}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {new Date(run.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  <span className="font-mono">{run.execution_path}</span>
                  {run.duration_ms != null && (
                    <span>
                      {run.duration_ms > 0 ? `${run.duration_ms} ms` : "<1 ms"}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section>
        <SectionHeader
          title="Saved in this browser"
          description="Browser-local evaluation summaries. They survive a refresh and a Render restart, and stay on this device only — they are not synced across devices or stored on the server."
        />
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleExportLocal}
            disabled={localRuns.length === 0}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            Export JSON
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => importInputRef.current?.click()}
          >
            <Upload className="mr-1.5 h-3.5 w-3.5" />
            Import JSON
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleClearLocal}
            disabled={localRuns.length === 0}
          >
            <Trash2 className="mr-1.5 h-3.5 w-3.5" />
            Clear
          </Button>
          <input
            ref={importInputRef}
            type="file"
            accept="application/json,.json"
            className="hidden"
            onChange={(event) => handleImportLocal(event.target.files?.[0])}
          />
        </div>
        {localRuns.length === 0 ? (
          <EmptyState
            icon={HardDrive}
            title="Nothing saved in this browser"
            message="Completed evaluations will be summarised here, ready for export and import."
          />
        ) : (
          <div className="space-y-2">
            {localRuns.slice(0, 12).map((entry) => (
              <div
                key={entry.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-card px-4 py-3 text-sm shadow-sm"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary">
                      {entry.workflow}
                    </span>
                    <span className="font-medium text-foreground">{entry.title}</span>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">{entry.detail}</p>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  {entry.execution_path && (
                    <span className="font-mono">{entry.execution_path}</span>
                  )}
                  <span>{new Date(entry.saved_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
            <p className="text-center text-xs text-muted-foreground">
              Showing {Math.min(localRuns.length, 12)} of {localRuns.length} · storage:
              browser-local only
            </p>
          </div>
        )}
      </section>

      <motion.div
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true }}
        className="flex items-center justify-center gap-2 text-xs text-muted-foreground"
      >
        <Database className="h-3.5 w-3.5" />
        <span>
          Demo datasets and server history come from the SourceWise API; browser-local
          history stays on this device.
        </span>
      </motion.div>
    </div>
  );
}
