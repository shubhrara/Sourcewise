import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import type { WorkflowDefinition } from "@/types/home";

interface WorkflowCardProps {
  workflow: WorkflowDefinition;
  index: number;
}

export function WorkflowCard({ workflow, index }: WorkflowCardProps) {
  const navigate = useNavigate();
  const Icon = workflow.icon;

  return (
    <motion.article
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ delay: index * 0.08, duration: 0.4 }}
      whileHover={{ y: -4 }}
      className="group flex flex-col rounded-2xl border border-border bg-card p-6 shadow-sm transition-shadow hover:border-primary/30 hover:shadow-lg hover:shadow-primary/5"
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
        <Icon className="h-6 w-6" />
      </div>

      <h3 className="text-lg font-semibold tracking-tight text-foreground">
        {workflow.title}
      </h3>
      <p className="mt-2 flex-1 text-sm leading-relaxed text-muted-foreground">
        {workflow.description}
      </p>

      <Button
        variant="outline"
        className="mt-6 w-full justify-between rounded-xl group-hover:border-primary/40"
        onClick={() => navigate(workflow.path)}
      >
        Open Workflow
        <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
      </Button>
    </motion.article>
  );
}
