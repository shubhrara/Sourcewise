import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

export function HeroSection() {
  return (
    <motion.section
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="text-center"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ delay: 0.1, duration: 0.4 }}
        className="mx-auto mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary"
      >
        <Sparkles className="h-7 w-7" />
      </motion.div>

      <h1 className="text-5xl font-bold tracking-tight text-foreground sm:text-6xl">
        SourceWise
      </h1>
      <p className="mt-3 text-xl font-medium text-primary sm:text-2xl">
        AI Procurement Analyst
      </p>
      <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
        Turn supplier data, RFQs, and commercial terms into clear sourcing
        intelligence. Ask questions, run workflows, and move from analysis to
        decision with confidence.
      </p>
    </motion.section>
  );
}
