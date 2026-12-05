import type {
  AnalysisRun,
  AnalysisSettings,
  Architecture,
  AssistantStatus,
  CallGraph,
  ChatResponse,
  Conversation,
  ConversationDetail,
  DatabaseSchema,
  DependencyGraph,
  EndpointList,
  FileContent,
  FileDetail,
  FileItem,
  FileTree,
  Impact,
  Insights,
  Overview,
  Page,
  Repository,
  RepositoryDetail,
  SearchResponse,
  SymbolDetail,
  SymbolItem,
  UserSettings,
} from "./types";

const API_BASE = "/api";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    let detail = response.statusText || `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((item: { msg?: string; loc?: unknown[] }) => item.msg ?? JSON.stringify(item))
          .join("; ");
      }
    } catch {
      // keep status text
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function queryString(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    search.set(key, String(value));
  });
  const result = search.toString();
  return result ? `?${result}` : "";
}

// --- Repositories ---------------------------------------------------------

export function listRepositories() {
  return request<Repository[]>("/repositories");
}

export function getRepository(repositoryId: string) {
  return request<RepositoryDetail>(`/repositories/${repositoryId}`);
}

export function importGitRepository(payload: { gitUrl: string; name?: string | null }) {
  return request<{ repository: Repository; analysis: AnalysisRun }>("/repositories/git", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function importLocalRepository(payload: { path: string; name?: string | null }) {
  return request<{ repository: Repository; analysis: AnalysisRun }>("/repositories/local", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function uploadRepository(file: File, name?: string | null) {
  const form = new FormData();
  form.append("file", file);
  if (name) form.append("name", name);
  return request<{ repository: Repository; analysis: AnalysisRun }>("/repositories/upload", {
    method: "POST",
    body: form,
  });
}

export function deleteRepository(repositoryId: string) {
  return request<void>(`/repositories/${repositoryId}`, { method: "DELETE" });
}

export function updateRepository(
  repositoryId: string,
  payload: { name?: string; excludedPatterns?: string[] },
) {
  return request<Repository>(`/repositories/${repositoryId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function triggerAnalysis(repositoryId: string) {
  return request<{ analysis: AnalysisRun }>(`/repositories/${repositoryId}/analyze`, {
    method: "POST",
  });
}

export function getAnalysis(repositoryId: string) {
  return request<AnalysisRun>(`/repositories/${repositoryId}/analysis`);
}

export function getAnalysisHistory(repositoryId: string) {
  return request<AnalysisRun[]>(`/repositories/${repositoryId}/analysis/history`);
}

// --- Overview / files / symbols ------------------------------------------

export function getOverview(repositoryId: string) {
  return request<Overview>(`/repositories/${repositoryId}/overview`);
}

export function getFileTree(repositoryId: string) {
  return request<FileTree>(`/repositories/${repositoryId}/files/tree`);
}

export function listFiles(
  repositoryId: string,
  params: {
    page?: number;
    pageSize?: number;
    q?: string;
    language?: string;
    directory?: string;
    status?: string;
  } = {},
) {
  return request<Page<FileItem>>(
    `/repositories/${repositoryId}/files${queryString(params)}`,
  );
}

export function getFile(repositoryId: string, fileId: string) {
  return request<FileDetail>(`/repositories/${repositoryId}/files/${fileId}`);
}

export function getFileContent(repositoryId: string, fileId: string) {
  return request<FileContent>(`/repositories/${repositoryId}/files/${fileId}/content`);
}

export function listSymbols(
  repositoryId: string,
  params: {
    page?: number;
    pageSize?: number;
    q?: string;
    types?: string;
    language?: string;
    fileId?: string;
    sort?: string;
  } = {},
) {
  return request<Page<SymbolItem>>(
    `/repositories/${repositoryId}/symbols${queryString(params)}`,
  );
}

export function getSymbolFilters(repositoryId: string) {
  return request<{
    types: Array<{ name: string; count: number }>;
    languages: Array<{ name: string; count: number }>;
    total: number;
  }>(`/repositories/${repositoryId}/symbols/filters`);
}

export function getSymbol(repositoryId: string, symbolId: string) {
  return request<SymbolDetail>(`/repositories/${repositoryId}/symbols/${symbolId}`);
}

// --- Graphs / impact ------------------------------------------------------

export function getDependencyGraph(
  repositoryId: string,
  params: {
    view?: string;
    focus?: string;
    depth?: number;
    includeExternal?: boolean;
    language?: string;
    q?: string;
    limit?: number;
  } = {},
) {
  return request<DependencyGraph>(
    `/repositories/${repositoryId}/graph/dependencies${queryString(params)}`,
  );
}

export function getCallGraph(
  repositoryId: string,
  params: {
    rootSymbolId?: string;
    symbolId?: string;
    depth?: number;
    direction?: string;
  } = {},
) {
  return request<CallGraph>(
    `/repositories/${repositoryId}/graph/calls${queryString(params)}`,
  );
}

export function getImpact(
  repositoryId: string,
  params: { symbolId?: string; fileId?: string; depth?: number },
) {
  return request<Impact>(`/repositories/${repositoryId}/impact${queryString(params)}`);
}

// --- Intelligence ---------------------------------------------------------

export function getArchitecture(repositoryId: string) {
  return request<Architecture>(`/repositories/${repositoryId}/architecture`);
}

export function getEndpoints(repositoryId: string, params: { method?: string; q?: string } = {}) {
  return request<EndpointList>(
    `/repositories/${repositoryId}/endpoints${queryString(params)}`,
  );
}

export function getDatabaseSchema(repositoryId: string) {
  return request<DatabaseSchema>(`/repositories/${repositoryId}/database`);
}

export function getInsights(repositoryId: string) {
  return request<Insights>(`/repositories/${repositoryId}/insights`);
}

// --- Search ---------------------------------------------------------------

export function search(
  repositoryId: string,
  params: { q: string; mode?: string; types?: string; language?: string; limit?: number },
) {
  return request<SearchResponse>(
    `/repositories/${repositoryId}/search${queryString(params)}`,
  );
}

export function getSearchSuggestions(repositoryId: string, q: string) {
  return request<{ suggestions: Array<{ label: string; kind: string; value: string }> }>(
    `/repositories/${repositoryId}/search/suggestions${queryString({ q })}`,
  );
}

// --- Assistant ------------------------------------------------------------

export function getAssistantStatus(repositoryId: string) {
  return request<AssistantStatus>(`/repositories/${repositoryId}/assistant/status`);
}

export function sendChat(
  repositoryId: string,
  payload: {
    message: string;
    conversationId?: string | null;
    context?: { fileId?: string | null; symbolId?: string | null } | null;
  },
) {
  return request<ChatResponse>(`/repositories/${repositoryId}/assistant/chat`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listConversations(repositoryId: string) {
  return request<Conversation[]>(`/repositories/${repositoryId}/conversations`);
}

export function getConversation(repositoryId: string, conversationId: string) {
  return request<ConversationDetail>(
    `/repositories/${repositoryId}/conversations/${conversationId}`,
  );
}

export function deleteConversation(repositoryId: string, conversationId: string) {
  return request<void>(`/repositories/${repositoryId}/conversations/${conversationId}`, {
    method: "DELETE",
  });
}

export function buildEmbeddings(repositoryId: string) {
  return request<{ created: number; message: string }>(
    `/repositories/${repositoryId}/embeddings`,
    { method: "POST" },
  );
}

// --- Settings / system ----------------------------------------------------

export function getSettings() {
  return request<UserSettings>("/settings");
}

export function updateAISettings(payload: Partial<AssistantSettingsPayload>) {
  return request<UserSettings["ai"]>("/settings/ai", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export interface AssistantSettingsPayload {
  provider: string;
  model: string | null;
  baseUrl: string | null;
  apiKey: string | null;
  temperature: number;
  maxContextChars: number;
  embeddingProvider: string;
  embeddingModel: string | null;
}

export function updateAnalysisSettings(payload: Partial<AnalysisSettings>) {
  return request<AnalysisSettings>("/settings/analysis", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function testAIProvider(payload: { provider: string; baseUrl?: string | null; model?: string | null; apiKey?: string | null }) {
  return request<{ ok: boolean; message: string; models: string[] }>(
    "/settings/ai/test",
    { method: "POST", body: JSON.stringify(payload) },
  );
}

export interface SystemInfo {
  app: string;
  environment: string;
  database: { url: string; ok: boolean; error: string | null };
  queue: { mode: string; redisConfigured: boolean };
  ai: { provider: string; configured: boolean };
  parsers: { supportedLanguages: string[]; problems: string[] };
  runtime: { python: string; platform: string };
  limits: {
    maxUploadBytes: number;
    maxExtractedBytes: number;
    maxFileBytes: number;
    maxFiles: number;
  };
}

export function getSystemInfo() {
  return request<SystemInfo>("/system");
}

export function getHealth() {
  return request<{ status: string; app: string; environment: string; uptimeSeconds: number }>(
    "/health",
  );
}
