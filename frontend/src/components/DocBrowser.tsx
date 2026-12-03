import { createContext, useContext } from "react";
import WikiBrowser from "./WikiBrowser";
import CodeBrowser from "./CodeBrowser";

/** Which engine produced the trace on screen: OpenWiki traces link to wiki pages, Graphify traces to code lines. */
export const EngineContext = createContext<"openwiki" | "graphify">("openwiki");

export default function DocBrowser(props: { traceId: number; repo: string; page: string; onNavigate: (page: string) => void; compact?: boolean }) {
  return useContext(EngineContext) === "graphify" ? <CodeBrowser {...props} /> : <WikiBrowser {...props} />;
}
