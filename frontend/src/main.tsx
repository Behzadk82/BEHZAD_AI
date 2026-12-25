import React from "react";
import { createRoot } from "react-dom/client";
import { ModelHealthDashboardContainer } from "./ModelHealthDashboardContainer";
import { ResearchSnapshotPanel } from "./ResearchSnapshotPanel";
import { DatasetAcceptancePanel } from "./DatasetAcceptancePanel";
import { SourceStagingPanel } from "./SourceStagingPanel";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <>
      <ResearchSnapshotPanel />
      <DatasetAcceptancePanel />
      <SourceStagingPanel />
      <ModelHealthDashboardContainer />
    </>
  </React.StrictMode>,
);
