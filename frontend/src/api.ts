export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, credentials: "include", headers: {} };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const r = await fetch(url, init);
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* keep */ }
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  get: <T,>(u: string) => req<T>("GET", u),
  post: <T,>(u: string, b?: unknown) => req<T>("POST", u, b ?? {}),
  patch: <T,>(u: string, b: unknown) => req<T>("PATCH", u, b),
  put: <T,>(u: string, b: unknown) => req<T>("PUT", u, b),
  del: <T,>(u: string) => req<T>("DELETE", u),
};

export type User = { id: number; username: string };
export type TraceInfo = {
  id: number; mode: string; status: "queued" | "running" | "done" | "failed"; step: string; progress: number;
  repos: string[]; started_at: string; finished_at: string | null; log?: string;
};
export type Project = {
  id: number; name: string; created_at: string; repo_count: number; last_trace: TraceInfo | null;
  repos?: Repo[];
};
export type Repo = { id: number; name: string; source_type: "upload" | "github" | "demo"; source: string; status: string; error: string | null };

export type Evidence = { page: string; code?: string; repo?: string };
export type Payload = { status: string; content_type?: string; type_name?: string; body?: unknown; fields?: { path: string; type: string; source: string }[]; notes?: string[]; evidence?: Evidence[] } | null | undefined;
export type Endpoint = { method?: string; path: string; summary?: string; evidence: Evidence[]; payload: { accepts?: Payload; returns?: Payload } };
export type ServiceNode = {
  id: string; repo: string; name: string; kind: string; language?: string; framework?: string;
  hostnames: string[]; ports: { port: number; role?: string }[]; serves: Endpoint[];
  messaging: { direction: string; broker: string; destination: string }[]; infra: { kind: string; name: string; technology?: string }[];
  evidence: Evidence[]; notes: string[];
};
export type EdgeCall = {
  key: string; method?: string; caller_target?: string; caller_path?: string; endpoint?: string; status?: string;
  verification?: string; scenario?: string; name_fit?: number | null; checks: string[]; payload_check?: string;
  reason?: string; warning?: string; evidence: Evidence[]; caller_evidence: Evidence[]; callee_evidence: Evidence[];
  decided?: { service?: string; endpoint?: string; none?: boolean } | null;
  payload: { sends?: Payload; expects?: Payload; accepts?: Payload; returns?: Payload; message_sent?: Payload; message_received?: Payload };
};
export type Edge = { id: string; from: string; to: string; type: string; status: string; needs_review: boolean; calls: EdgeCall[] };
export type ReviewItem = {
  key: string; scenario: string; question?: string | null; evidence?: Evidence[]; caller?: string | null; method?: string; target?: string; path?: string; reason?: string;
  options: { service: string; endpoint?: string; fit?: number | null; why?: string }[];
  decided?: { service?: string; endpoint?: string; none?: boolean; note?: string } | null;
};
export type RelationState = "confirmed" | "needs_review" | "confirmed_by_you" | "changed" | "removed";
export type Relation = {
  key: string; from: string; type: string; method?: string; target?: string; path?: string;
  original_to: string; original_endpoint?: string; to: string | null; endpoint?: string;
  status?: string; verification?: string; reason?: string; question_reason?: string; evidence: Evidence[];
  decided?: { service?: string; endpoint?: string; none?: boolean; note?: string } | null;
  options: { service: string; endpoint?: string; fit?: number | null; why?: string }[]; state: RelationState;
};
export type View = {
  nodes: ServiceNode[]; edges: Edge[]; review: ReviewItem[]; relations: Relation[]; questions: ReviewItem[]; repos: string[];
  flows: { name: string; entry?: string; steps: string[] }[];
  summary: { services: number; edges: number; review: number; relations: number; review_open: number };
  reports: { service_map_md?: string; verification_md?: string };
  engine?: "openwiki" | "graphify";
};
export type WikiNode = { type: "page" | "folder"; path: string; title: string; children?: WikiNode[] };
export type ModelChoice = { id: string; label: string; note: string };
export type Settings = {
  provider: string; model: string; framework: string; api_key_set: boolean; key_source: "yours" | "server" | "none";
  own_key_last4: string | null; own_model: string | null; models: ModelChoice[]; default_model: string;
  langsmith: boolean; langsmith_project: string; warning?: string | null;
};
