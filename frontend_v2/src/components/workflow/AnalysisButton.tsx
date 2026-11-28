import { motion } from "framer-motion";
import { Loader2, Sparkles } from "lucide-react";

import { Button } from "@/components/ui/button";

interface AnalysisButtonProps {
  onClick: () => void;
  isLoading: boolean;
  disabled?: boolean;
  label?: string;
}

export function AnalysisButton({
  onClick,
  isLoading,
  disabled = false,
  label = "Analyze Supplier",
}: AnalysisButtonProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.35 }}
      className="flex justify-center"
    >
      <Button
        size="default"
        disabled={disabled || isLoading}
        onClick={onClick}
        className="h-12 min-w-[220px] rounded-xl px-8 text-base font-semibold shadow-lg shadow-primary/20"
      >
        {isLoading ? (
          <>
            <Loader2 className="h-5 w-5 animate-spin" />
            Analyzing...
          </>
        ) : (
          <>
            <Sparkles className="h-5 w-5" />
            {label}
          </>
        )}
      </Button>
    </motion.div>
  );
}
