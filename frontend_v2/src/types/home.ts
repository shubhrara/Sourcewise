import type { LucideIcon } from "lucide-react";
import {
  Building2,
  Database,
  FileCheck,
  FileText,
  Handshake,
  Layers,
  ShieldAlert,
} from "lucide-react";

export interface WorkflowDefinition {
  id: string;
  title: string;
  description: string;
  path: string;
  icon: LucideIcon;
}

export interface ExamplePrompt {
  id: string;
  text: string;
}

export interface SampleDataset {
  id: string;
  name: string;
  description: string;
  icon: LucideIcon;
  tag: string;
}

export const WORKFLOWS: WorkflowDefinition[] = [
  {
    id: "supplier-evaluation",
    title: "Supplier Evaluation",
    description:
      "Profile capabilities, score performance, and rank suppliers for sourcing decisions.",
    path: "/supplier-analysis",
    icon: Building2,
  },
  {
    id: "rfq-evaluation",
    title: "RFQ Evaluation",
    description:
      "Compare quotes against requirements across commercial, technical, and delivery criteria.",
    path: "/rfq-analysis",
    icon: FileText,
  },
  {
    id: "risk-assessment",
    title: "Risk Assessment",
    description:
      "Evaluate supplier and supply-chain risk across ten dimensions with mitigation priorities.",
    path: "/risk-assessment",
    icon: ShieldAlert,
  },
  {
    id: "negotiation-advisor",
    title: "Negotiation Strategy",
    description:
      "Develop leverage insights, pricing objectives, and structured concession strategies.",
    path: "/negotiation-strategy",
    icon: Handshake,
  },
  {
    id: "procurement-recommendation",
    title: "Procurement Recommendation",
    description:
      "Synthesize findings into an executive award recommendation and procurement report.",
    path: "/procurement-recommendation",
    icon: FileCheck,
  },
];

export const EXAMPLE_PROMPTS: ExamplePrompt[] = [
  { id: "compare-suppliers", text: "Compare these suppliers." },
  { id: "analyze-rfq", text: "Analyze this RFQ." },
  { id: "assess-risk", text: "Assess procurement risk." },
  { id: "negotiation-strategy", text: "Suggest a negotiation strategy." },
  { id: "executive-recommendation", text: "Generate an executive recommendation." },
];

export const SAMPLE_DATASETS: SampleDataset[] = [
  {
    id: "semiconductor-suppliers",
    name: "Semiconductor Suppliers",
    description:
      "Four demo suppliers with capability profiles for electronics and logistics sourcing.",
    icon: Building2,
    tag: "Suppliers",
  },
  {
    id: "microcontroller-rfq",
    name: "Microcontroller RFQ",
    description:
      "Sample RFQ package with three supplier quotes for side-by-side evaluation.",
    icon: FileText,
    tag: "RFQ",
  },
  {
    id: "procurement-records",
    name: "Procurement Records",
    description:
      "Structured JSON datasets covering suppliers, RFQs, quotes, contracts, and risk profiles.",
    icon: Layers,
    tag: "JSON",
  },
  {
    id: "manufacturer-catalog",
    name: "Indian Manufacturer Catalog",
    description:
      "SQLite catalog of promotional-products manufacturers with products and certifications.",
    icon: Database,
    tag: "Catalog",
  },
];
