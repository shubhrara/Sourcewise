import { AlertTriangle, Bot, Cpu, Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";
import type { ExecutionMeta } from "@/services/api";

/**
 * Renders the provenance of a finished analysis.
 *
 * Every structured response carries `_meta.execution_path`, which says which
 * engine actually produced the payload. Showing it next to the result is the
 * difference between an honest demo and one that implies an LLM did work that
 * deterministic Python did.
 */
export function ExecutionBanner({ meta }: { meta?: ExecutionMeta | null }) {
  if (!meta) return null;

  const isAdk = meta.execution_path === "adk";
  const isError = meta.execution_path === "deterministic_error";

  const label = isAdk
    ? "Served by ADK agent orchestration"
    : isError
      ? "Served by the deterministic skill engine (model call failed)"
      : "Served by the deterministic skill engine (agent did not call its tool)";

  const Icon = isAdk ? Bot : isError ? AlertTriangle : Cpu;
  const toolCalls = meta.tool_calls ?? [];

  return (
    <div
      className={cn(
        "rounded-xl border px-4 py-3 text-xs",
        isAdk && "border-primary/25 bg-primary/5",
        !isAdk && !isError && "border-border bg-muted/20",
        isError && "border-amber-500/30 bg-amber-500/5",
      )}
      data-execution-path={meta.execution_path}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <Icon
          className={cn(
            "h-4 w-4 shrink-0",
            isAdk ? "text-primary" : isError ? "text-amber-500" : "text-muted-foreground",
          )}
        />
        <span className="font-semibold text-foreground">{label}</span>

        {meta.agent_path.length > 0 && (
          <span className="text-muted-foreground">
            {meta.agent_path.join(" → ")}
          </span>
        )}

        {toolCalls.length > 0 && (
          <span className="rounded-full bg-card px-2 py-0.5 font-mono text-[10px] text-muted-foreground">
            {toolCalls.length} tool call{toolCalls.length === 1 ? "" : "s"}
          </span>
        )}

        <span className="ml-auto flex items-center gap-1 text-muted-foreground">
          {meta.duration_ms === 0 ? (
            <>
              <Loader2 className="h-3 w-3" />
              &lt;1&nbsp;ms
            </>
          ) : (
            <>{meta.duration_ms.toLocaleString()} ms</>
          )}
        </span>
      </div>

      {toolCalls.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {toolCalls.map((call, index) => (
            <li
              key={`${call.tool}-${index}`}
              className="rounded-md border border-border/60 bg-card px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground"
              title={call.agent}
            >
              {call.tool}
            </li>
          ))}
        </ul>
      )}

      {!isAdk && meta.llm_error && (
        <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">
          {meta.llm_error === "args_changed"
            ? "The AI changed the data you submitted, so its result was thrown away. This result was calculated from your original data."
            : meta.llm_error}
        </p>
      )}
    </div>
  );
}
