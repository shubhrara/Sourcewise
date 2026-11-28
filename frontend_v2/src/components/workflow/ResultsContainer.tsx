import { motion } from "framer-motion";
import type { ReactNode } from "react";

import { SectionHeader } from "@/components/workflow/SectionHeader";

interface ResultsContainerProps {
  children: ReactNode;
  step?: number;
  description?: string;
}

export function ResultsContainer({
  children,
  step = 4,
  description = "Analysis output will appear here once processing is connected.",
}: ResultsContainerProps) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45 }}
      className="space-y-5"
    >
      <SectionHeader
        step={step}
        title="Results"
        description={description}
      />
      <div className="grid gap-5 lg:grid-cols-2">{children}</div>
    </motion.section>
  );
}
