import React from "react";
import { createRoot } from "react-dom/client";
import { ModelHealthDashboardContainer } from "./ModelHealthDashboardContainer";
import { ResearchSnapshotPanel } from "./ResearchSnapshotPanel";
import { DatasetAcceptancePanel } from "./DatasetAcceptancePanel";
import { SourceStagingPanel } from "./SourceStagingPanel";
import { SourceReadinessPanel } from "./SourceReadinessPanel";
import { AcquisitionControlPanel } from "./AcquisitionControlPanel";
import { FeatureDataQualityPanel } from "./FeatureDataQualityPanel";
import { ResearchBacktestPanel } from "./ResearchBacktestPanel";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <>
      <ResearchSnapshotPanel />
      <DatasetAcceptancePanel />
      <SourceStagingPanel />
      <SourceReadinessPanel />
      <AcquisitionControlPanel />
      <FeatureDataQualityPanel />
      <ResearchBacktestPanel />
      <ModelHealthDashboardContainer />
    </>
  </React.StrictMode>,
);
