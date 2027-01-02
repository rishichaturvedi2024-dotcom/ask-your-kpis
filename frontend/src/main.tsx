import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { clients } from "./api";
import "./styles";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App clients={clients} />
  </StrictMode>,
);
