import { motion } from "framer-motion";
import type { ReactNode } from "react";

interface PageShellProps {
  title: string;
  description: string;
  children?: ReactNode;
}

export function PageShell({ title, description, children }: PageShellProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className="space-y-6"
    >
      <div className="header-gradient rounded-xl px-8 py-6 text-white shadow-lg shadow-primary/25">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <p className="mt-1 text-sm text-violet-100">{description}</p>
      </div>

      {children ?? (
        <div className="rounded-xl border border-border bg-card p-8 text-card-foreground shadow-sm">
          <p className="text-sm text-muted-foreground">
            This module will be implemented in a future phase. Use the sidebar
            to navigate between procurement workflows.
          </p>
        </div>
      )}
    </motion.div>
  );
}
