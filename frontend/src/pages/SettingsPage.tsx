import { useEffect, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  Check,
  CircleDot,
  Cpu,
  Database,
  FlaskConical,
  Gauge,
  HardDrive,
  Info,
  KeyRound,
  Layers,
  RefreshCw,
  Save,
  Server,
  Settings2,
  Shield,
  Sparkles,
  TriangleAlert,
  Zap,
} from "lucide-react";
import {
  getHealth,
  getSettings,
  getSystemInfo,
  testAIProvider,
  updateAISettings,
  updateAnalysisSettings,
} from "../lib/api";
import { cn, formatBytes, formatDate } from "../lib/utils";
import {
  Badge,
  Button,
  ErrorState,
  Field,
  InlineError,
  Input,
  LoadingState,
  Panel,
  PanelHeader,
  SectionHeading,
  Select,
  Textarea,
  Toggle,
} from "../components/ui";

export function SettingsPage() {
  const settingsQuery = useQuery({ queryKey: ["settings"], queryFn: getSettings });
  const healthQuery = useQuery({ queryKey: ["health"], queryFn: getHealth, refetchInterval: 30_000 });

  return (
    <div className="mx-auto max-w-[1100px] px-5 py-7 lg:px-8">
      <SectionHeading
        eyebrow="Settings"
        title="Workspace configuration"
        description="Configure optional AI synthesis, analysis limits and verify the runtime. Core parsing, graphs and search work without AI."
        actions={
          healthQuery.data && (
            <Badge tone="success" dot="bg-success">
              API healthy · {Math.round(healthQuery.data.uptimeSeconds)}s uptime
            </Badge>
          )
        }
      />

      {settingsQuery.isLoading && <LoadingState label="Loading settings…" />}
      {settingsQuery.error && <ErrorState error={settingsQuery.error} />}

      {settingsQuery.data && (
        <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <AISettingsPanel settings={settingsQuery.data} />
            <AnalysisSettingsPanel settings={settingsQuery.data} />
          </div>
          <div className="space-y-4">
            <SystemPanel />
            <SecurityPanel />
          </div>
        </div>
      )}
    </div>
  );
}

function AISettingsPanel({ settings }: { settings: Awaited<ReturnType<typeof getSettings>> }) {
  const queryClient = useQueryClient();
  const [provider, setProvider] = useState(settings.ai.provider);
  const [model, setModel] = useState(settings.ai.model ?? "");
  const [baseUrl, setBaseUrl] = useState(settings.ai.baseUrl ?? "");
  const [apiKey, setApiKey] = useState("");
  const [temperature, setTemperature] = useState(settings.ai.temperature);
  const [maxContext, setMaxContext] = useState(settings.ai.maxContextChars);
  const [embeddingProvider, setEmbeddingProvider] = useState(settings.ai.embeddingProvider);
  const [embeddingModel, setEmbeddingModel] = useState(settings.ai.embeddingModel ?? "");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    setProvider(settings.ai.provider);
    setModel(settings.ai.model ?? "");
    setBaseUrl(settings.ai.baseUrl ?? "");
    setTemperature(settings.ai.temperature);
    setMaxContext(settings.ai.maxContextChars);
    setEmbeddingProvider(settings.ai.embeddingProvider);
    setEmbeddingModel(settings.ai.embeddingModel ?? "");
  }, [settings]);

  const saveMutation = useMutation({
    mutationFn: () =>
      updateAISettings({
        provider,
        model: model.trim() || null,
        baseUrl: baseUrl.trim() || null,
        apiKey: apiKey.trim() || null,
        temperature,
        maxContextChars: maxContext,
        embeddingProvider,
        embeddingModel: embeddingModel.trim() || null,
      }),
    onSuccess: () => {
      setApiKey("");
      setSaved(true);
      setError(null);
      window.setTimeout(() => setSaved(false), 2000);
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      void queryClient.invalidateQueries({ queryKey: ["assistant-status"] });
    },
    onError: (mutationError) => {
      setSaved(false);
      setError(mutationError instanceof Error ? mutationError.message : "Unable to save settings.");
    },
  });

  const testMutation = useMutation({
    mutationFn: () =>
      testAIProvider({
        provider,
        model: model.trim() || null,
        baseUrl: baseUrl.trim() || null,
        apiKey: apiKey.trim() || null,
      }),
    onSuccess: (result) => setTestResult({ ok: result.ok, message: result.message }),
    onError: (mutationError) =>
      setTestResult({
        ok: false,
        message: mutationError instanceof Error ? mutationError.message : "Connection test failed.",
      }),
  });

  return (
    <Panel>
      <PanelHeader
        title="AI assistant"
        description="Optional LLM synthesis for the repository assistant. Retrieval and citations remain deterministic."
        icon={<Bot size={15} />}
        actions={
          <Badge tone={settings.ai.source === "database" ? "violet" : "outline"}>
            source: {settings.ai.source}
          </Badge>
        }
      />
      <div className="grid gap-4 p-4 sm:grid-cols-2">
        <Field label="Chat provider" hint="Select “None” to use grounded, template-based answers only.">
          <Select value={provider} onChange={(event) => setProvider(event.target.value)}>
            <option value="none">None (offline grounded mode)</option>
            <option value="ollama">Ollama (local)</option>
            <option value="openai">OpenAI-compatible</option>
          </Select>
        </Field>
        <Field label="Chat model" hint="For Ollama, use a model that is already pulled locally.">
          <Input
            value={model}
            onChange={(event) => setModel(event.target.value)}
            placeholder={provider === "openai" ? "gpt-4o-mini" : "llama3.1"}
          />
        </Field>
        {provider !== "none" && (
          <Field label="Base URL" hint="Leave blank for provider defaults (Ollama: localhost:11434).">
            <Input
              value={baseUrl}
              onChange={(event) => setBaseUrl(event.target.value)}
              placeholder={provider === "ollama" ? "http://localhost:11434" : "https://api.openai.com/v1"}
            />
          </Field>
        )}
        {provider !== "none" && (
          <Field
            label="API key"
            hint={
              settings.ai.hasApiKey
                ? "A key is stored. Leave blank to keep the existing key."
                : "Required for OpenAI-compatible providers."
            }
          >
            <Input
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder={settings.ai.hasApiKey ? "•••••••• (stored)" : "sk-…"}
              autoComplete="off"
            />
          </Field>
        )}
        <Field label="Temperature" hint="Lower values produce more deterministic answers.">
          <div className="flex items-center gap-3">
            <input
              type="range"
              min={0}
              max={2}
              step={0.1}
              value={temperature}
              onChange={(event) => setTemperature(Number(event.target.value))}
              className="flex-1 accent-[rgb(var(--accent))]"
            />
            <span className="w-8 text-right text-xs tabular-nums text-muted">{temperature.toFixed(1)}</span>
          </div>
        </Field>
        <Field label="Max context characters" hint="Evidence packed into each assistant prompt.">
          <Input
            type="number"
            min={2000}
            max={100000}
            step={1000}
            value={maxContext}
            onChange={(event) => setMaxContext(Number(event.target.value))}
          />
        </Field>
        <Field label="Embedding provider" hint="Semantic search needs embeddings. Lexical search always works.">
          <Select value={embeddingProvider} onChange={(event) => setEmbeddingProvider(event.target.value)}>
            <option value="none">None (structural search only)</option>
            <option value="ollama">Ollama</option>
            <option value="openai">OpenAI-compatible</option>
          </Select>
        </Field>
        <Field label="Embedding model">
          <Input
            value={embeddingModel}
            onChange={(event) => setEmbeddingModel(event.target.value)}
            placeholder="nomic-embed-text"
          />
        </Field>
      </div>

      {error && <div className="px-4 pb-3"><InlineError>{error}</InlineError></div>}

      {testResult && (
        <div
          className={cn(
            "mx-4 mb-3 flex items-start gap-2 rounded-md border px-2.5 py-2 text-2xs",
            testResult.ok
              ? "border-success/25 bg-success/5 text-success"
              : "border-danger/25 bg-danger/5 text-danger",
          )}
        >
          {testResult.ok ? <Check size={12} className="mt-0.5" /> : <TriangleAlert size={12} className="mt-0.5" />}
          {testResult.message}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-3">
        <p className="max-w-sm text-2xs leading-relaxed text-faint">
          Keys are stored in the local settings database and never returned to the browser.
        </p>
        <div className="flex gap-2">
          <Button
            size="sm"
            icon={<FlaskConical size={12} />}
            loading={testMutation.isPending}
            onClick={() => testMutation.mutate()}
          >
            Test provider
          </Button>
          <Button
            size="sm"
            variant="primary"
            icon={saved ? <Check size={12} /> : <Save size={12} />}
            loading={saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
          >
            {saved ? "Saved" : "Save AI settings"}
          </Button>
        </div>
      </div>
    </Panel>
  );
}

function AnalysisSettingsPanel({ settings }: { settings: Awaited<ReturnType<typeof getSettings>> }) {
  const queryClient = useQueryClient();
  const [patterns, setPatterns] = useState(settings.analysis.excludedPatterns.join("\n"));
  const [maxFileBytes, setMaxFileBytes] = useState(settings.analysis.maxFileBytes);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPatterns(settings.analysis.excludedPatterns.join("\n"));
    setMaxFileBytes(settings.analysis.maxFileBytes);
  }, [settings]);

  const mutation = useMutation({
    mutationFn: () =>
      updateAnalysisSettings({
        excludedPatterns: patterns
          .split("\n")
          .map((line) => line.trim())
          .filter(Boolean),
        maxFileBytes,
      }),
    onSuccess: () => {
      setSaved(true);
      setError(null);
      window.setTimeout(() => setSaved(false), 2000);
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (mutationError) =>
      setError(mutationError instanceof Error ? mutationError.message : "Unable to save analysis settings."),
  });

  return (
    <Panel>
      <PanelHeader
        title="Analysis"
        description="Global exclusions apply to future analysis runs. Re-analyze a repository to apply changes."
        icon={<Settings2 size={15} />}
      />
      <div className="grid gap-4 p-4 md:grid-cols-2">
        <Field
          label="Excluded patterns"
          hint="One glob/substring per line, for example *.min.js or vendor/."
          className="md:col-span-2"
        >
          <Textarea
            rows={4}
            value={patterns}
            onChange={(event) => setPatterns(event.target.value)}
            placeholder={"*.generated.ts\nvendor/\nnode_modules/"}
            className="mono text-xs"
          />
        </Field>
        <Field label="Max parsed file size" hint={`${formatBytes(maxFileBytes)} per file. Larger files are indexed but not parsed.`}>
          <Input
            type="number"
            min={1024}
            step={10240}
            value={maxFileBytes}
            onChange={(event) => setMaxFileBytes(Number(event.target.value))}
          />
        </Field>
        <div>
          <div className="mb-1.5 text-xs font-medium text-muted">Default excluded directories</div>
          <div className="flex flex-wrap gap-1">
            {settings.analysis.defaultExcludedDirs.slice(0, 12).map((directory) => (
              <span
                key={directory}
                className="mono rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-faint"
              >
                {directory}
              </span>
            ))}
            {settings.analysis.defaultExcludedDirs.length > 12 && (
              <span className="text-2xs text-faint">
                +{settings.analysis.defaultExcludedDirs.length - 12} more
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="border-t border-line px-4 py-3">
        <div className="mb-2 flex items-center gap-2 text-2xs uppercase tracking-wide text-faint">
          <Layers size={11} /> Supported languages · {settings.analysis.supportedLanguages.length}
        </div>
        <div className="flex flex-wrap gap-1">
          {settings.analysis.supportedLanguages.map((language) => (
            <span
              key={language.language}
              className="inline-flex items-center gap-1.5 rounded border border-line bg-canvas px-1.5 py-0.5 text-2xs text-muted"
              title={language.extensions.join(", ")}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-accent/60" />
              {language.display}
            </span>
          ))}
        </div>
      </div>

      {error && <div className="px-4 pb-3"><InlineError>{error}</InlineError></div>}

      <div className="flex items-center justify-between gap-2 border-t border-line px-4 py-3">
        <p className="text-2xs text-faint">Excluded patterns are capped at 100 entries.</p>
        <Button
          size="sm"
          variant="primary"
          icon={saved ? <Check size={12} /> : <Save size={12} />}
          loading={mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          {saved ? "Saved" : "Save analysis settings"}
        </Button>
      </div>
    </Panel>
  );
}

function SystemPanel() {
  const query = useQuery({ queryKey: ["system"], queryFn: getSystemInfo });
  return (
    <Panel>
      <PanelHeader title="System" description="Runtime and parser status" icon={<Server size={15} />} />
      {query.isLoading && (
        <div className="flex items-center justify-center gap-2 py-8 text-2xs text-faint">
          <RefreshCw size={12} className="animate-spin" /> Checking runtime…
        </div>
      )}
      {query.error && <div className="p-3"><ErrorState error={query.error} /></div>}
      {query.data && (
        <div className="divide-y divide-line/70 text-2xs">
          <SystemRow
            icon={<Database size={12} />}
            label="Database"
            value={query.data.database.url}
            ok={query.data.database.ok}
            detail={query.data.database.error ?? undefined}
          />
          <SystemRow
            icon={<Activity size={12} />}
            label="Queue"
            value={query.data.queue.mode}
            ok
            detail={query.data.queue.redisConfigured ? "Redis configured" : "In-process worker"}
          />
          <SystemRow
            icon={<Sparkles size={12} />}
            label="AI"
            value={query.data.ai.provider}
            ok={query.data.ai.configured || query.data.ai.provider === "none"}
            detail={query.data.ai.configured ? "Provider configured" : "Optional — offline mode"}
          />
          <SystemRow
            icon={<Cpu size={12} />}
            label="Runtime"
            value={`Python ${query.data.runtime.python}`}
            ok
            detail={query.data.runtime.platform}
          />
          <div className="px-3.5 py-2.5">
            <div className="flex items-center gap-2 text-faint">
              <Layers size={12} />
              <span className="uppercase tracking-wide">Parsers</span>
              <span className="ml-auto text-muted">{query.data.parsers.supportedLanguages.length} languages</span>
            </div>
            <div className="mt-1.5 flex flex-wrap gap-1">
              {query.data.parsers.supportedLanguages.map((language) => (
                <span key={language} className="rounded border border-line bg-canvas px-1 py-0.5 text-faint">
                  {language}
                </span>
              ))}
            </div>
            {query.data.parsers.problems.length > 0 && (
              <div className="mt-2 rounded border border-warning/25 bg-warning/5 px-2 py-1.5 text-warning">
                {query.data.parsers.problems.length} grammar problem
                {query.data.parsers.problems.length === 1 ? "" : "s"} detected
              </div>
            )}
          </div>
        </div>
      )}
    </Panel>
  );
}

function SystemRow({
  icon,
  label,
  value,
  ok,
  detail,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  ok: boolean;
  detail?: string;
}) {
  return (
    <div className="flex items-start gap-2.5 px-3.5 py-2.5">
      <span className="mt-0.5 text-faint">{icon}</span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="uppercase tracking-wide text-faint">{label}</span>
          <span className="mono truncate text-muted">{value}</span>
          <span className={cn("ml-auto h-1.5 w-1.5 shrink-0 rounded-full", ok ? "bg-success" : "bg-danger")} />
        </div>
        {detail && <div className="mt-0.5 truncate text-faint">{detail}</div>}
      </div>
    </div>
  );
}

function SecurityPanel() {
  return (
    <Panel>
      <PanelHeader title="Security & privacy" description="Defaults enforced by the backend" icon={<Shield size={15} />} />
      <div className="space-y-2.5 px-3.5 py-3">
        {[
          [<HardDrive key="disk" size={11} />, "Repositories are copied into managed storage and never executed."],
          [<Shield key="zip" size={11} />, "ZIP entries are validated against path traversal and size limits."],
          [<KeyRound key="secret" size={11} />, "Secret-like files are detected and excluded from parsing."],
          [<Database key="local" size={11} />, "SQLite runs locally by default; PostgreSQL and Redis are optional."],
          [<Bot key="ai" size={11} />, "AI is opt-in and answers are grounded in retrieved source evidence."],
          [<Info key="analysis" size={11} />, "Static analysis is heuristic and does not guarantee runtime behavior."],
        ].map(([icon, text], index) => (
          <div key={index} className="flex items-start gap-2 text-2xs leading-relaxed text-muted">
            <span className="mt-0.5 shrink-0 text-accent">{icon}</span>
            {text}
          </div>
        ))}
      </div>
    </Panel>
  );
}
