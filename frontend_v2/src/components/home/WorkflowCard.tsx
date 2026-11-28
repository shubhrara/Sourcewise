import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import type { WorkflowDefinition } from "@/types/home";

interface WorkflowCardProps {
  workflow: WorkflowDefinition;
  index: number;
  isRecommended?: boolean;
}

export function WorkflowCard({ workflow, index, isRecommended }: WorkflowCardProps) {
  const navigate = useNavigate();
  const Icon = workflow.icon;
  const cardRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (isRecommended && cardRef.current) {
      const timer = setTimeout(() => {
        cardRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 400);
      return () => clearTimeout(timer);
    }
  }, [isRecommended]);

  return (
    <motion.article
      ref={cardRef}
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ 
        delay: index * 0.08, 
        duration: 0.4,
        scale: { type: "spring", stiffness: 300, damping: 20 },
        ...(isRecommended ? {
          boxShadow: {
            repeat: Infinity,
            duration: 2.2,
            ease: "easeInOut"
          }
        } : {})
      }}
      animate={isRecommended ? {
        scale: 1.03,
        boxShadow: [
          "0 0 12px rgba(168,85,247,0.2)",
          "0 0 24px rgba(168,85,247,0.5)",
          "0 0 12px rgba(168,85,247,0.2)"
        ]
      } : {
        scale: 1,
        boxShadow: "0 1px 2px 0 rgba(0,0,0,0.05)"
      }}
      whileHover={isRecommended ? { scale: 1.05 } : { y: -4 }}
      className={`group relative flex flex-col rounded-2xl border p-6 transition-all duration-300 ${
        isRecommended
          ? "border-purple-500 dark:border-purple-400 bg-card ring-2 ring-purple-500/10"
          : "border-border bg-card hover:border-primary/30 hover:shadow-lg hover:shadow-primary/5"
      }`}
    >
      {isRecommended && (
        <span className="absolute -top-3 right-6 rounded-full bg-purple-600 dark:bg-purple-500 px-3 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white shadow-md ring-2 ring-background">
          Recommended
        </span>
      )}

      <div className={`mb-4 flex h-12 w-12 items-center justify-center rounded-xl transition-colors ${
        isRecommended
          ? "bg-purple-500 text-white"
          : "bg-primary/10 text-primary group-hover:bg-primary group-hover:text-primary-foreground"
      }`}>
        <Icon className="h-6 w-6" />
      </div>

      <h3 className="text-lg font-semibold tracking-tight text-foreground">
        {workflow.title}
      </h3>
      <p className="mt-2 flex-1 text-sm leading-relaxed text-muted-foreground">
        {workflow.description}
      </p>

      <Button
        variant={isRecommended ? "default" : "outline"}
        className={`mt-6 w-full justify-between rounded-xl transition-all ${
          isRecommended
            ? "bg-purple-600 text-white hover:bg-purple-700 shadow-md shadow-purple-500/20"
            : "group-hover:border-primary/40"
        }`}
        onClick={() => navigate(workflow.path)}
      >
        Open Workflow
        <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
      </Button>
    </motion.article>
  );
}
