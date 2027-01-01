import { Sparkles } from "lucide-react";

/**
 * The short explanation the model writes on top of a finished result.
 *
 * It is always labelled as AI-written. The backend sends `null` when the AI did
 * not run, or when it wrote a number that is not in the result; then nothing is
 * shown.
 */
export function AiSummary({ text }: { text?: string | null }) {
  if (!text) return null;

  return (
    <section
      aria-label="AI-written summary"
      className="rounded-2xl border border-primary/20 bg-primary/5 p-6 lg:col-span-2"
    >
      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-foreground">
        <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
        AI-written summary
      </h3>
      <p className="whitespace-pre-line text-sm leading-relaxed text-foreground">{text}</p>
      <p className="mt-3 text-xs text-muted-foreground">
        The scores come from fixed rules. The AI only explains them, so check the
        details below before you decide.
      </p>
    </section>
  );
}
