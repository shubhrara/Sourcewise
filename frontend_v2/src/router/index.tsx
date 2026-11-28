import { createBrowserRouter } from "react-router-dom";

import { MainLayout } from "@/layouts/MainLayout";
import { DashboardPage } from "@/pages/DashboardPage";
import { NegotiationStrategyPage } from "@/pages/NegotiationStrategyPage";
import { ProcurementRecommendationPage } from "@/pages/ProcurementRecommendationPage";
import { RfqAnalysisPage } from "@/pages/RfqAnalysisPage";
import { RiskAssessmentPage } from "@/pages/RiskAssessmentPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SupplierAnalysisPage } from "@/pages/SupplierAnalysisPage";
import { SupplierComparisonPage } from "@/pages/SupplierComparisonPage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <MainLayout />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "supplier-analysis", element: <SupplierAnalysisPage /> },
      { path: "supplier-comparison", element: <SupplierComparisonPage /> },
      { path: "rfq-analysis", element: <RfqAnalysisPage /> },
      { path: "risk-assessment", element: <RiskAssessmentPage /> },
      { path: "negotiation-strategy", element: <NegotiationStrategyPage /> },
      {
        path: "procurement-recommendation",
        element: <ProcurementRecommendationPage />,
      },
      { path: "settings", element: <SettingsPage /> },
    ],
  },
]);
