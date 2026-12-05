import { useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  ChevronRight,
  CircleDot,
  Crosshair,
  Database,
  FileCode2,
  GitBranch,
  Network,
  Search,
  Sparkles,
  Waypoints,
  X,
} from "lucide-react";
import { getImpact, listFiles, listSymbols } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { GraphCanvas } from "../components/GraphCanvas";
import type { GraphEdge, GraphNode } from "../lib/types";
import { cn, formatNumber, languageColor, titleCase } from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Panel,
  PanelHeader,
  Segmented,
  Spinner,
} from "../components/ui";

export function ImpactAnalysisPage() {
  const { repositoryId } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const symbolId = searchParams.get("symbol");
  const fileId = searchParams.get("file");
  const [depth, setDepth] = useState(3);
  const [targetType, setTargetType] = useState<"symbol" | "file">(symbolId ? "symbol" : "file");

  const impactQuery = useQuery({
    queryKey: ["impact", repositoryId, symbolId, fileId, depth],
    queryFn: () =>
      getImpact(repositoryId, {
        symbolId: symbolId ?? undefined,
        fileId: fileId ?? undefined,
        depth,
      }),
    enabled: Boolean(symbolId || fileId),
  });

  const impact = impactQuery.data;
  const targetLabel = impact?.target
    ? impact.targetType === "symbol"
      ? String(impact.target.name ?? impact.target.qualifiedName ?? "")
      : String(impact.target.path ?? "")
    : null;

  const setTarget = (next: { symbol?: string | null; file?: string | null }) => {
    const params = new URLSearchParams(searchParams);
    params.delete("symbol");
    params.delete("file");
    if (next.symbol) params.set("symbol", next.symbol);
    if (next.file) params.set("file", next.file);
    setSearchParams(params, { replace: true });
  };

  const graphNodes: GraphNode[] = useMemo(
    () =>
      (impact?.nodes ?? []).map((node) => ({
        id: String(node.id),
        label: String(node.label ?? node.id),
        type: String(node.type ?? "file"),
        language: node.language ? String(node.language) : null,
        path: node.path ? String(node.path) : null,
        fileId: node.file_id ? String(node.file_id) : node.fileId ? String(node.fileId) : null,
        symbolId: node.symbol_id ? String(node.symbol_id) : node.symbolId ? String(node.symbolId) : null,
        degree: Number(node.degree ?? 0),
        metadata: (node.metadata as Record<string, unknown>) ?? {},
      })),
    [impact],
  );

  const graphEdges: GraphEdge[] = useMemo(
    () =>
      (impact?.edges ?? []).map((edge, index) => ({
        id: String(edge.id ?? `edge-${index}`),
        source: String(edge.source),
        target: String(edge.target),
        type: String(edge.type ?? "call"),
        confidence: String(edge.confidence ?? "inferred"),
        weight: Number(edge.weight ?? 1),
        label: edge.label ? String(edge.label) : null,
      })),
    [impact],
  );

  return (
    <div className="mx-auto max-w-[1320px] px-5 py-6 lg:px-8">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="mb-1.5 text-2xs font-semibold uppercase tracking-[0.14em] text-accent">
            Impact analysis
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">Trace change blast radius</h1>
          <p className="mt-1 max-w-2xl text-[13px] text-muted">
            Find callers, dependent files, endpoints and models connected to a symbol or file.
            Static results are evidence, not a runtime guarantee.
          </p>
        </div>
        <Segmented
          value={targetType}
          onChange={(value) => {
            setTargetType(value);
            setTarget({});
          }}
          options={[
            { value: "symbol", label: "Symbol" },
            { value: "file", label: "File" },
          ]}
        />
      </div>

      <Panel className="mb-4">
        <div className="flex flex-wrap items-center gap-3 px-4 py-3">
          {targetType === "symbol" ? (
            <TargetPicker
              repositoryId={repositoryId}
              mode="symbol"
              selectedId={symbolId}
              label={targetLabel}
              onSelect={(id) => setTarget({ symbol: id })}
            />
          ) : (
            <TargetPicker
              repositoryId={repositoryId}
              mode="file"
              selectedId={fileId}
              label={targetLabel}
              onSelect={(id) => setTarget({ file: id })}
            />
          )}
          <div className="flex items-center gap-2 border-l border-line pl-3">
            <span className="text-2xs uppercase tracking-wide text-faint">Depth</span>
            <input
              type="range"
              min={1}
              max={5}
              value={depth}
              onChange={(event) => setDepth(Number(event.target.value))}
              className="w-24 accent-[rgb(var(--accent))]"
            />
            <span className="w-3 text-2xs text-muted">{depth}</span>
          </div>
          {(symbolId || fileId) && (
            <button
              onClick={() => setTarget({})}
              className="inline-flex items-center gap-1 text-2xs text-faint hover:text-ink"
            >
              <X size={11} /> Clear
            </button>
          )}
        </div>
      </Panel>

      {!symbolId && !fileId && (
        <EmptyState
          icon={<Crosshair size={22} />}
          title="Choose a symbol or file"
          description="Search for a function, class or path above to compute downstream callers and dependent files."
          className="py-16"
        />
      )}

      {impactQuery.isLoading && <LoadingState label="Walking dependencies…" />}
      {impactQuery.error && <ErrorState error={impactQuery.error} />}

      {impact && (
        <>
          <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
            <ImpactStat
              label="Total affected"
              value={formatNumber(impact.totalAffected)}
              icon={<Network size={14} />}
              accent
            />
            <ImpactStat
              label="Direct callers"
              value={formatNumber(impact.directCallers.length)}
              icon={<Waypoints size={14} />}
            />
            <ImpactStat
              label="Indirect callers"
              value={formatNumber(impact.indirectCallers.length)}
              icon={<GitBranch size={14} />}
            />
            <ImpactStat
              label="Impacted files"
              value={formatNumber(impact.impactedFiles.length)}
              icon={<FileCode2 size={14} />}
            />
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_360px]">
            <div className="space-y-4">
              <Panel className="overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <Crosshair size={13} className="text-accent" />
                    <span className="text-xs font-semibold text-ink">
                      {impact.targetType === "symbol"
                        ? String(impact.target.name ?? impact.target.qualifiedName ?? "Symbol")
                        : String(impact.target.path ?? "File")}
                    </span>
                    <Badge tone="accent">{impact.targetType}</Badge>
                  </div>
                  <div className="flex gap-2 text-2xs">
                    {impact.targetType === "symbol" && (
                      <Link
                        to={`/r/${repositoryId}/symbols?symbol=${String(impact.target.id)}`}
                        className="text-accent hover:underline"
                      >
                        Open symbol
                      </Link>
                    )}
                    {impact.targetType === "file" && (
                      <Link
                        to={`/r/${repositoryId}/files?file=${String(impact.target.fileId)}`}
                        className="text-accent hover:underline"
                      >
                        Open file
                      </Link>
                    )}
                    {impact.targetType === "symbol" && Boolean(impact.target.fileId) && (
                      <Link
                        to={`/r/${repositoryId}/files?file=${String(impact.target.fileId)}`}
                        className="text-accent hover:underline"
                      >
                        Open file
                      </Link>
                    )}
                  </div>
                </div>
                <div className="p-3">
                  {graphNodes.length > 0 ? (
                    <GraphCanvas
                      nodes={graphNodes}
                      edges={graphEdges}
                      height={440}
                      className="border-0"
                      selectedId={String(impact.target.id ?? impact.target.fileId ?? "")}
                    />
                  ) : (
                    <div className="py-12 text-center text-2xs text-faint">
                      No dependency nodes to visualize.
                    </div>
                  )}
                </div>
              </Panel>

              <div className="grid gap-4 md:grid-cols-2">
                <CallerPanel
                  title="Direct callers"
                  repositoryId={repositoryId}
                  callers={impact.directCallers}
                  empty="No direct callers resolved."
                />
                <CallerPanel
                  title="Indirect callers"
                  repositoryId={repositoryId}
                  callers={impact.indirectCallers}
                  empty="No indirect callers resolved."
                />
              </div>
            </div>

            <div className="space-y-4">
              <Panel>
                <PanelHeader
                  title="Impacted files"
                  description="Reverse dependencies and caller files"
                  icon={<FileCode2 size={14} />}
                  actions={<span className="text-2xs text-faint">{impact.impactedFiles.length}</span>}
                />
                {impact.impactedFiles.length === 0 ? (
                  <div className="px-4 py-6 text-center text-2xs text-faint">No dependent files.</div>
                ) : (
                  <div className="max-h-64 divide-y divide-line/70 overflow-y-auto">
                    {impact.impactedFiles.map((file) => (
                      <Link
                        key={file.id}
                        to={`/r/${repositoryId}/files?file=${file.id}`}
                        className="flex items-center gap-2 px-3.5 py-2 transition-colors hover:bg-raised/50"
                      >
                        <span
                          className="h-1.5 w-1.5 shrink-0 rounded-full"
                          style={{ backgroundColor: languageColor(file.language) }}
                        />
                        <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">{file.path}</span>
                        <ChevronRight size={10} className="text-faint" />
                      </Link>
                    ))}
                  </div>
                )}
              </Panel>

              {impact.relatedEndpoints.length > 0 && (
                <Panel>
                  <PanelHeader title="Related endpoints" icon={<ZapIcon />} />
                  <div className="divide-y divide-line/70">
                    {impact.relatedEndpoints.map((endpoint, index) => (
                      <Link
                        key={String(endpoint.id ?? index)}
                        to={`/r/${repositoryId}/api?endpoint=${String(endpoint.id ?? "")}`}
                        className="flex items-center gap-2 px-3.5 py-2 text-2xs transition-colors hover:bg-raised/50"
                      >
                        <span className="mono rounded border border-line bg-raised px-1 py-0.5 text-[9px] text-muted">
                          {String(endpoint.method ?? "?")}
                        </span>
                        <span className="mono min-w-0 flex-1 truncate text-ink">{String(endpoint.path ?? "")}</span>
                        <ArrowRight size={10} className="text-faint" />
                      </Link>
                    ))}
                  </div>
                </Panel>
              )}

              {impact.relatedModels.length > 0 && (
                <Panel>
                  <PanelHeader title="Related models" icon={<Database size={14} />} />
                  <div className="divide-y divide-line/70">
                    {impact.relatedModels.map((model, index) => (
                      <Link
                        key={String(model.id ?? index)}
                        to={`/r/${repositoryId}/database?model=${String(model.id ?? "")}`}
                        className="flex items-center gap-2 px-3.5 py-2 text-2xs transition-colors hover:bg-raised/50"
                      >
                        <Database size={11} className="text-violet" />
                        <span className="min-w-0 flex-1 truncate text-ink">{String(model.name ?? "")}</span>
                        <span className="mono text-faint">{String(model.tableName ?? "")}</span>
                      </Link>
                    ))}
                  </div>
                </Panel>
              )}

              {impact.connectedComponents.length > 0 && (
                <Panel>
                  <PanelHeader title="Architecture components" icon={<Boxes size={14} />} />
                  <div className="divide-y divide-line/70">
                    {impact.connectedComponents.map((component, index) => (
                      <div key={String(component.id ?? index)} className="flex items-center gap-2 px-3.5 py-2 text-2xs">
                        <CircleDot size={10} className="text-accent" />
                        <span className="min-w-0 flex-1 truncate text-muted">{String(component.name ?? "")}</span>
                        <span className="text-faint">{String(component.fileCount ?? "")} files</span>
                      </div>
                    ))}
                  </div>
                </Panel>
              )}

              <Panel>
                <div className="flex items-start gap-2.5 px-3.5 py-3">
                  <AlertTriangle size={14} className="mt-0.5 shrink-0 text-warning" />
                  <p className="text-2xs leading-relaxed text-muted">{impact.disclaimer}</p>
                </div>
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function ZapIcon() {
  return <Sparkles size={14} />;
}

function ImpactStat({
  label,
  value,
  icon,
  accent,
}: {
  label: string;
  value: string;
  icon: ReactNode;
  accent?: boolean;
}) {
  return (
    <div
      className={cn(
        "rounded-lg border px-3.5 py-3",
        accent ? "border-accent/25 bg-accent/[0.04]" : "border-line bg-surface",
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-2xs uppercase tracking-wide text-faint">{label}</span>
        <span className={accent ? "text-accent" : "text-faint"}>{icon}</span>
      </div>
      <div className={cn("mt-1.5 text-xl font-semibold", accent ? "text-accent" : "text-ink")}>{value}</div>
    </div>
  );
}

function CallerPanel({
  title,
  callers,
  repositoryId,
  empty,
}: {
  title: string;
  callers: Array<{
    symbol: {
      id: string;
      name: string;
      qualifiedName: string;
      fileId: string;
      filePath: string | null;
      startLine: number;
    };
    depth: number;
    resolved: boolean;
    confidence: string;
  }>;
  repositoryId: string;
  empty: string;
}) {
  return (
    <Panel>
      <PanelHeader title={title} description={`${callers.length} symbols`} icon={<Waypoints size={14} />} />
      {callers.length === 0 ? (
        <div className="px-4 py-6 text-center text-2xs text-faint">{empty}</div>
      ) : (
        <div className="max-h-72 divide-y divide-line/70 overflow-y-auto">
          {callers.map((caller) => (
            <Link
              key={`${caller.symbol.id}-${caller.depth}`}
              to={`/r/${repositoryId}/symbols?symbol=${caller.symbol.id}`}
              className="flex items-center gap-2 px-3.5 py-2 transition-colors hover:bg-raised/50"
            >
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-raised text-[9px] text-faint">
                {caller.depth}
              </span>
              <div className="min-w-0 flex-1">
                <div className="mono truncate text-2xs text-ink">{caller.symbol.name}</div>
                <div className="mono truncate text-2xs text-faint">{caller.symbol.filePath}</div>
              </div>
              <span className="text-2xs text-faint">:{caller.symbol.startLine}</span>
            </Link>
          ))}
        </div>
      )}
    </Panel>
  );
}

function TargetPicker({
  repositoryId,
  mode,
  selectedId,
  label,
  onSelect,
}: {
  repositoryId: string;
  mode: "symbol" | "file";
  selectedId: string | null;
  label: string | null;
  onSelect: (id: string | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");

  const symbolsQuery = useQuery({
    queryKey: ["impact-symbols", repositoryId, query],
    queryFn: () => listSymbols(repositoryId, { q: query || undefined, pageSize: 14, sort: "complexity" }),
    enabled: open && mode === "symbol",
  });

  const filesQuery = useQuery({
    queryKey: ["impact-files", repositoryId, query],
    queryFn: () => listFiles(repositoryId, { q: query || undefined, pageSize: 14 }),
    enabled: open && mode === "file",
  });

  const selectedLabel = label ?? (selectedId ? selectedId.slice(0, 8) : null);

  return (
    <div className="relative min-w-[260px] flex-1 sm:max-w-md">
      <div className="relative">
        <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
        <Input
          value={selectedId && !open ? selectedLabel ?? "" : query}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") setOpen(false);
          }}
          placeholder={mode === "symbol" ? "Search functions, classes, methods…" : "Search files by path…"}
          className="h-9 pl-8 pr-8 text-xs"
        />
        {selectedId && !open && (
          <button
            onClick={() => onSelect(null)}
            className="absolute right-2 top-1/2 -translate-y-1/2 text-faint hover:text-ink"
            aria-label="Clear target"
          >
            <X size={12} />
          </button>
        )}
        {open && (
          <button
            onClick={() => setOpen(false)}
            className="absolute right-2 top-1/2 -translate-y-1/2 text-faint hover:text-ink"
            aria-label="Close picker"
          >
            <X size={12} />
          </button>
        )}
      </div>
      {open && (
        <>
          <div className="fixed inset-0 z-20" onClick={() => setOpen(false)} />
          <div className="animate-rise absolute left-0 right-0 top-[calc(100%+5px)] z-30 max-h-72 overflow-y-auto rounded-lg border border-line-strong bg-overlay p-1 shadow-pop">
            {mode === "symbol" && (
              <>
                {symbolsQuery.isLoading && <PickerSpinner />}
                {symbolsQuery.data?.items.length === 0 && <PickerEmpty label="No matching symbols." />}
                {symbolsQuery.data?.items.map((symbol) => (
                  <button
                    key={symbol.id}
                    onClick={() => {
                      onSelect(symbol.id);
                      setOpen(false);
                      setQuery("");
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-raised"
                  >
                    <span
                      className="h-1.5 w-1.5 shrink-0 rounded-full"
                      style={{ backgroundColor: languageColor(symbol.language) }}
                    />
                    <span className="min-w-0 flex-1">
                      <span className="mono block truncate text-xs text-ink">{symbol.name}</span>
                      <span className="mono block truncate text-2xs text-faint">{symbol.filePath}</span>
                    </span>
                    <span className="rounded bg-raised px-1 py-0.5 text-[9px] uppercase text-faint">
                      {symbol.symbolType}
                    </span>
                  </button>
                ))}
              </>
            )}
            {mode === "file" && (
              <>
                {filesQuery.isLoading && <PickerSpinner />}
                {filesQuery.data?.items.length === 0 && <PickerEmpty label="No matching files." />}
                {filesQuery.data?.items.map((file) => (
                  <button
                    key={file.id}
                    onClick={() => {
                      onSelect(file.id);
                      setOpen(false);
                      setQuery("");
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-raised"
                  >
                    <FileCode2 size={12} className="shrink-0 text-faint" />
                    <span className="mono min-w-0 flex-1 truncate text-xs text-ink">{file.path}</span>
                    <span className="text-2xs text-faint">{file.lineCount} lines</span>
                  </button>
                ))}
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function PickerSpinner() {
  return (
    <div className="flex items-center justify-center gap-2 py-4 text-2xs text-faint">
      <Spinner /> Searching…
    </div>
  );
}

function PickerEmpty({ label }: { label: string }) {
  return <div className="py-4 text-center text-2xs text-faint">{label}</div>;
}
