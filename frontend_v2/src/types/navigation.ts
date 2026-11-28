import type { LucideIcon } from "lucide-react";
import {
  Building2,
  FileCheck,
  FileText,
  GitCompare,
  Handshake,
  LayoutDashboard,
  Settings,
  ShieldAlert,
} from "lucide-react";

export interface NavItem {
  title: string;
  description: string;
  path: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  {
    title: "Home",
    description: "AI-powered procurement intelligence and workflows",
    path: "/",
    icon: LayoutDashboard,
  },
  {
    title: "Supplier Evaluation",
    description: "Evaluate supplier capabilities, performance, and sourcing suitability",
    path: "/supplier-analysis",
    icon: Building2,
  },
  {
    title: "Supplier Comparison",
    description: "Multi-supplier ranking and evaluation",
    path: "/supplier-comparison",
    icon: GitCompare,
  },
  {
    title: "RFQ Evaluation",
    description: "Compare supplier quotes against RFQ requirements",
    path: "/rfq-analysis",
    icon: FileText,
  },
  {
    title: "Risk Assessment",
    description: "Evaluate supplier risk across dimensions with mitigation priorities",
    path: "/risk-assessment",
    icon: ShieldAlert,
  },
  {
    title: "Negotiation Advisor",
    description: "Develop leverage insights, pricing objectives, and concession strategies",
    path: "/negotiation-strategy",
    icon: Handshake,
  },
  {
    title: "Procurement Recommendation",
    description: "Executive award recommendation and report",
    path: "/procurement-recommendation",
    icon: FileCheck,
  },
  {
    title: "Settings",
    description: "Manage system preferences, appearance, and backend connection",
    path: "/settings",
    icon: Settings,
  },
];

export function getNavItemByPath(pathname: string): NavItem {
  const match =
    NAV_ITEMS.find((item) =>
      item.path === "/"
        ? pathname === "/"
        : pathname.startsWith(item.path),
    ) ?? NAV_ITEMS[0];

  return match;
}
