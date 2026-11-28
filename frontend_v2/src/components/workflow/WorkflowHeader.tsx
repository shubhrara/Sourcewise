import { motion } from "framer-motion";

interface WorkflowHeaderProps {
  title: string;
  subtitle: string;
}

export function WorkflowHeader({ title, subtitle }: WorkflowHeaderProps) {
  return (
    <motion.header
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="text-center"
    >
      <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
        {title}
      </h1>
      <p className="mx-auto mt-3 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
        {subtitle}
      </p>
    </motion.header>
  );
}
