import React from "react";
import { createRoot } from "react-dom/client";
import { ModelHealthDashboardContainer } from "./ModelHealthDashboardContainer";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ModelHealthDashboardContainer />
  </React.StrictMode>,
);
