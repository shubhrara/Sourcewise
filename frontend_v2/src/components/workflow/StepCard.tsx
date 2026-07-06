import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface StepCardProps {
  title: string;
  description: string;
  icon: LucideIcon;
  selected: boolean;
  onSelect: () => void;
  children?: ReactNode;
}

export function StepCard({
  title,
  description,
  icon: Icon,
  selected,
  onSelect,
  children,
}: StepCardProps) {
  return (
    <div className="flex flex-col gap-4">
      <motion.button
        type="button"
        onClick={onSelect}
        whileHover={{ y: -2 }}
        whileTap={{ scale: 0.99 }}
        className={cn(
          "rounded-2xl border bg-card p-5 text-left shadow-sm transition-all",
          selected
            ? "border-primary ring-2 ring-primary/20 shadow-md shadow-primary/10"
            : "border-border hover:border-primary/30 hover:shadow-md",
        )}
      >
        <div
          className={cn(
            "mb-3 flex h-10 w-10 items-center justify-center rounded-xl transition-colors",
            selected
              ? "bg-primary text-primary-foreground"
              : "bg-primary/10 text-primary",
          )}
        >
          <Icon className="h-5 w-5" />
        </div>
        <h3 className="font-semibold text-foreground">{title}</h3>
        <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
          {description}
        </p>
      </motion.button>

      {selected && children && (
        <motion.div
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: "auto" }}
          transition={{ duration: 0.3 }}
        >
          {children}
        </motion.div>
      )}
    </div>
  );
}
