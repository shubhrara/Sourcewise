import { motion } from "framer-motion";
import { Clock, Database } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/home/EmptyState";
import { HeroSection } from "@/components/home/HeroSection";
import { PromptBox } from "@/components/workflow/PromptBox";
import { SectionHeader } from "@/components/workflow/SectionHeader";
import { WorkflowCard } from "@/components/home/WorkflowCard";
import {
  EXAMPLE_PROMPTS,
  SAMPLE_DATASETS,
  WORKFLOWS,
} from "@/types/home";

export function DashboardPage() {
  const [prompt, setPrompt] = useState("");

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-16 pb-12">
      <div className="flex flex-col gap-10 pt-4">
        <HeroSection />
        <PromptBox
          value={prompt}
          onChange={setPrompt}
          showSendButton
          onSend={() => {
            if (!prompt.trim()) {
              toast.message("Enter a prompt to get started", {
                description:
                  "Describe a supplier, RFQ, or procurement question.",
              });
              return;
            }
            toast.message("Analysis coming soon", {
              description:
                "Prompt submission will be connected in a future phase. Use workflow cards below to explore modules.",
            });
          }}
        />
      </div>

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
        <SectionHeader title="Recent Analyses" />
        <EmptyState
          icon={Clock}
          title="No analyses yet"
          message="Start by evaluating a supplier or RFQ."
        />
      </section>

      <motion.div
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true }}
        className="flex items-center justify-center gap-2 text-xs text-muted-foreground"
      >
        <Database className="h-3.5 w-3.5" />
        <span>Demo datasets only — no live analysis history</span>
      </motion.div>
    </div>
  );
}
