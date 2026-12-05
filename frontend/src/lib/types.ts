export interface Repository {
  id: string;
  name: string;
  sourceType: string;
  sourceUrl: string | null;
  status: string;
  primaryLanguage: string | null;
  languages: Record<string, number>;
  frameworks: string[];
  fileCount: number;
  directoryCount: number;
  lineCount: number;
  symbolCount: number;
  endpointCount: number;
  dependencyCount: number;
  summary: string | null;
  description: string | null;
  excludedPatterns: string[];
  importMetadata: Record<string, unknown>;
  lastAnalysisId: string | null;
  lastAnalyzedAt: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface AnalysisRun {
  id: string;
  repositoryId: string;
  status: string;
  stage: string;
  progress: number;
  stageProgress: Record<string, { status: string; progress: number; detail?: string }>;
  startedAt: string | null;
  completedAt: string | null;
  durationMs: number | null;
  error: string | null;
  warnings: string[];
  stats: AnalysisStats;
  options: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
}

export interface AnalysisStats {
  files?: number;
  directories?: number;
  lines?: number;
  symbols?: number;
  symbolsByType?: Record<string, number>;
  languages?: Record<string, number>;
  frameworks?: string[];
  endpoints?: number;
  databaseModels?: number;
  internalDependencies?: number;
  externalModules?: number;
  findings?: number;
  resolvedImports?: number;
  totalImports?: number;
  resolvedCalls?: number;
  totalCalls?: number;
  durationMs?: number;
}

export interface RepositoryDetail extends Repository {
  latestAnalysis: AnalysisRun | null;
}

export interface PageMeta {
  total: number;
  page: number;
  pageSize: number;
  hasNext: boolean;
}

export interface Page<T> {
  items: T[];
  meta: PageMeta;
}

export interface FileNode {
  name: string;
  path: string;
  type: "directory" | "file";
  fileId: string | null;
  language: string | null;
  extension: string | null;
  sizeBytes: number | null;
  lineCount: number | null;
  children: FileNode[];
}

export interface FileTree {
  nodes: FileNode[];
  totalFiles: number;
  totalDirectories: number;
}

export interface FileItem {
  id: string;
  path: string;
  name: string;
  directory: string;
  extension: string;
  language: string | null;
  sizeBytes: number;
  lineCount: number;
  isBinary: boolean;
  isSecret: boolean;
  parseStatus: string;
  metadata: Record<string, unknown>;
}

export interface FileDependency {
  path: string;
  fileId: string | null;
  module: string | null;
  external: boolean;
  line: number | null;
  confidence: string;
}

export interface SymbolRef {
  id: string;
  name: string;
  qualifiedName: string;
  symbolType: string;
  fileId: string;
  filePath: string | null;
  startLine: number;
  endLine: number;
}

export interface SymbolItem extends SymbolRef {
  language: string;
  signature: string | null;
  docstring: string | null;
  parentSymbolId: string | null;
  parentName: string | null;
  decorators: string[];
  parameters: Array<Record<string, unknown>>;
  returnType: string | null;
  modifiers: string[];
  bases: string[];
  confidence: string;
}

export interface FileDetail extends FileItem {
  imports: FileDependency[];
  importedBy: FileDependency[];
  symbols: SymbolRef[];
  endpointCount: number;
  findings: Array<Record<string, unknown>>;
  firstLines: string | null;
}

export interface FileContent {
  id: string;
  path: string;
  language: string | null;
  content: string;
  lineCount: number;
  sizeBytes: number;
  truncated: boolean;
  isBinary: boolean;
  readme: boolean;
}

export interface CallEdge {
  caller: SymbolRef | null;
  callee: SymbolRef | null;
  calleeName: string;
  line: number;
  filePath: string | null;
  resolved: boolean;
  confidence: string;
  strategy: string | null;
}

export interface SymbolDetail extends SymbolItem {
  code: { content: string; startLine: number; endLine: number } | null;
  parent: SymbolRef | null;
  children: SymbolRef[];
  imports: Array<Record<string, unknown>>;
  calls: CallEdge[];
  calledBy: CallEdge[];
  related: SymbolRef[];
  endpoint: { id: string; method: string; path: string; framework: string } | null;
  databaseModel: { id: string; name: string; orm: string; tableName: string | null } | null;
}

export interface GraphNode {
  id: string;
  label: string;
  type: string;
  language: string | null;
  path: string | null;
  fileId: string | null;
  symbolId: string | null;
  degree: number;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  confidence: string;
  weight: number;
  label: string | null;
}

export interface DependencyGraph {
  view: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: {
    nodeCount: number;
    edgeCount: number;
    totalNodes: number;
    truncated: boolean;
    cycleCount: number;
    externalCount: number;
    density: number | null;
    highestDegree: Array<{ id: string; label: string; degree: number }>;
  };
  cycles: string[][];
  external: Array<{ name: string; count: number }>;
}

export interface CallGraph {
  rootSymbolId: string | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
  unresolved: Array<{ callerId: string; name: string; line: number; fileId: string }>;
  depth: number;
  direction: string;
}

export interface Overview {
  repository: Repository;
  summary: string | null;
  latestAnalysis: AnalysisRun | null;
  languageDistribution: Array<{ name: string; count: number; percentage: number }>;
  topModules: Array<{
    name: string;
    files: number;
    symbols: number;
    lines: number;
    endpoints: number;
    primaryLanguage: string | null;
  }>;
  importantSymbols: Array<{
    id: string;
    name: string;
    qualifiedName: string;
    symbolType: string;
    fileId: string;
    filePath: string | null;
    startLine: number;
    endLine: number;
    reason: string;
    metric: number;
  }>;
  architecturePreview: Array<{
    id: string;
    name: string;
    type: string;
    layer: string;
    fileCount: number;
    confidence: string;
  }>;
  findings: Array<{
    id: string;
    type: string;
    severity: string;
    title: string;
    fileId: string | null;
    filePath: string | null;
    line: number | null;
  }>;
  structure: Array<{
    name: string;
    path: string;
    type: string;
    fileCount: number;
    lineCount: number;
    languages: Record<string, number>;
  }>;
  dependencySummary: {
    internalEdges: number;
    externalModules: number;
    cycles: number;
    highestDegree: Array<{ fileId: string; path: string | null; degree: number }>;
  };
  endpointSummary: Array<{ name: string; count: number }>;
  recentFiles: Array<{
    id: string;
    path: string;
    language: string | null;
    lineCount: number;
    sizeBytes: number;
  }>;
}

export interface Endpoint {
  id: string;
  method: string;
  path: string;
  framework: string;
  fileId: string;
  filePath: string | null;
  line: number;
  handlerName: string | null;
  handlerSymbolId: string | null;
  parameters: Array<Record<string, unknown>>;
  requestModel: string | null;
  responseModel: string | null;
  authRequired: boolean | null;
  summary: string | null;
  confidence: string;
  relatedModels: string[];
  relatedServices: string[];
}

export interface EndpointList {
  endpoints: Endpoint[];
  summary: {
    methods: Array<{ name: string; count: number }>;
    frameworks: Array<{ name: string; count: number }>;
    total: number;
  };
  notes: string[];
}

export interface DatabaseField {
  name: string;
  type: string | null;
  primary_key: boolean;
  foreign_key: string | null;
  nullable: boolean | null;
  default: string | null;
}

export interface DatabaseModel {
  id: string;
  name: string;
  tableName: string | null;
  orm: string;
  fileId: string;
  filePath: string | null;
  symbolId: string | null;
  line: number;
  fields: DatabaseField[];
  confidence: string;
  relationships: Array<{
    type: string;
    targetModelId: string | null;
    targetName: string | null;
    fieldName: string | null;
    confidence: string;
  }>;
}

export interface DatabaseRelationship {
  id: string;
  sourceModelId: string;
  targetModelId: string | null;
  targetName: string | null;
  relationshipType: string;
  fieldName: string | null;
  confidence: string;
}

export interface DatabaseSchema {
  models: DatabaseModel[];
  relationships: DatabaseRelationship[];
  orms: Array<{ name: string; count: number }>;
  notes: string[];
}

export interface ArchitectureComponent {
  id: string;
  name: string;
  componentType: string;
  layer: string;
  description: string | null;
  fileCount: number;
  symbolCount: number;
  files: Array<{ id: string; path: string; language: string | null }>;
  confidence: string;
  evidence: Record<string, unknown>;
}

export interface Architecture {
  components: ArchitectureComponent[];
  edges: Array<{ source: string; target: string; weight: number }>;
  summary: string;
  detectedPatterns: string[];
  entryPoints: Array<{
    fileId: string;
    path: string;
    type: string;
    reason: string;
    confidence: string;
  }>;
  confidenceNotes: string[];
}

export interface Finding {
  id: string;
  findingType: string;
  severity: string;
  title: string;
  description: string | null;
  fileId: string | null;
  filePath: string | null;
  symbolId: string | null;
  line: number | null;
  metric: number | null;
  evidence: Record<string, unknown>;
}

export interface Insights {
  findings: Finding[];
  summary: {
    totalFindings: number;
    warnings: number;
    info: number;
    circularDependencies: number;
    unresolvedCalls: number;
    unusedImports: number;
    complexFunctions: number;
    largeFiles: number;
  };
  categoryCounts: Array<{ name: string; count: number }>;
  severityCounts: Array<{ name: string; count: number }>;
  limitations: string[];
}

export interface SearchResult {
  resultType: string;
  title: string;
  subtitle: string | null;
  fileId: string | null;
  filePath: string | null;
  symbolId: string | null;
  startLine: number | null;
  endLine: number | null;
  snippet: string | null;
  score: number | null;
  language: string | null;
  symbolType: string | null;
  match: string | null;
}

export interface SearchResponse {
  query: string;
  mode: string;
  results: SearchResult[];
  total: number;
  tookMs: number;
  semanticAvailable: boolean;
  notice: string | null;
  suggestions: string[];
}

export interface Citation {
  fileId: string | null;
  path: string;
  startLine: number;
  endLine: number;
  symbol: string | null;
  snippet: string | null;
}

export interface AssistantStatus {
  configured: boolean;
  provider: string;
  model: string | null;
  baseUrl: string | null;
  embeddingsConfigured: boolean;
  embeddingModel: string | null;
  embeddingCount: number;
  message: string;
}

export interface ChatResponse {
  conversationId: string;
  messageId: string;
  answer: string;
  citations: Citation[];
  uncertain: boolean;
  provider: string | null;
  model: string | null;
  contextSources: Citation[];
  suggestedFollowups: string[];
  grounded: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messageCount: number;
  lastMessage: string | null;
}

export interface ConversationMessage {
  id: string;
  role: string;
  content: string;
  citations: Citation[];
  uncertain: boolean;
  createdAt: string;
  provider: string | null;
  model: string | null;
}

export interface ConversationDetail extends Conversation {
  messages: ConversationMessage[];
}

export interface Impact {
  targetType: string;
  target: Record<string, unknown>;
  directCallers: Array<{
    symbol: SymbolRef;
    depth: number;
    resolved: boolean;
    confidence: string;
  }>;
  indirectCallers: Array<{
    symbol: SymbolRef;
    depth: number;
    resolved: boolean;
    confidence: string;
  }>;
  dependentFiles: Array<{ id: string; path: string; language: string | null }>;
  impactedFiles: Array<{ id: string; path: string; language: string | null }>;
  relatedEndpoints: Array<Record<string, unknown>>;
  relatedModels: Array<Record<string, unknown>>;
  connectedComponents: Array<Record<string, unknown>>;
  nodes: Array<Record<string, unknown>>;
  edges: Array<Record<string, unknown>>;
  totalAffected: number;
  disclaimer: string;
}

export interface AISettings {
  provider: string;
  model: string | null;
  baseUrl: string | null;
  hasApiKey: boolean;
  temperature: number;
  maxContextChars: number;
  embeddingProvider: string;
  embeddingModel: string | null;
  source: string;
}

export interface AnalysisSettings {
  excludedPatterns: string[];
  defaultExcludedDirs: string[];
  maxFileBytes: number;
  supportedLanguages: Array<{
    language: string;
    display: string;
    extensions: string[];
  }>;
}

export interface UserSettings {
  ai: AISettings;
  analysis: AnalysisSettings;
}
