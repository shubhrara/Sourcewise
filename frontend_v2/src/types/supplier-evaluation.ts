export type SupplierDataSource = "json" | "csv" | "demo" | "manual";

export interface DemoSupplierOption {
  id: string;
  name: string;
  region: string;
  industry: string;
}

export const DEMO_SUPPLIERS: DemoSupplierOption[] = [
  {
    id: "techsemi",
    name: "TechSemi Solutions",
    region: "United States",
    industry: "Semiconductor manufacturing",
  },
  {
    id: "globalchip",
    name: "GlobalChip Industries",
    region: "Taiwan",
    industry: "Integrated circuit fabrication",
  },
  {
    id: "pacific-logistics",
    name: "Pacific Logistics Co.",
    region: "Singapore",
    industry: "Electronics supply chain",
  },
  {
    id: "eurocomponents",
    name: "EuroComponents GmbH",
    region: "Germany",
    industry: "Industrial components",
  },
];
