import type { LucideIcon } from "lucide-react";

interface EmptyResultsProps {
  icon: LucideIcon;
  title: string;
  message: string;
}

export function EmptyResults({ icon: Icon, title, message }: EmptyResultsProps) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-border bg-muted/20 px-6 py-10 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
        <Icon className="h-5 w-5" />
      </div>
      <p className="text-sm font-medium text-foreground">{title}</p>
      <p className="mt-1 max-w-xs text-xs leading-relaxed text-muted-foreground">
        {message}
      </p>
    </div>
  );
}
