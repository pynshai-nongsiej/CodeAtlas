import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  CircleAlert,
  Code2,
  Crosshair,
  FunctionSquare,
  GitBranch,
  RotateCcw,
  Search,
  Share2,
  Waypoints,
  X,
} from "lucide-react";
import { getCallGraph, listSymbols } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { GraphCanvas } from "../components/GraphCanvas";
import { cn, formatNumber, languageColor, titleCase } from "../lib/utils";
import {
  Badge,
  Button,
  ErrorState,
  Input,
  LoadingState,
  Segmented,
  Select,
  Spinner,
} from "../components/ui";

export function CallGraphPage() {
  const { repositoryId } = useRepository();
  const [rootSymbolId, setRootSymbolId] = useState<string | null>(null);
  const [rootLabel, setRootLabel] = useState<string | null>(null);
  const [depth, setDepth] = useState(2);
  const [direction, setDirection] = useState<"both" | "outgoing" | "incoming">("both");

  const callGraphQuery = useQuery({
    queryKey: ["call-graph", repositoryId, rootSymbolId, depth, direction],
    queryFn: () =>
      getCallGraph(repositoryId, {
        rootSymbolId: rootSymbolId || undefined,
        depth,
        direction,
      }),
  });

  const graph = callGraphQuery.data;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="border-b border-line px-5 py-3 lg:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Waypoints size={15} className="text-accent" />
              Call graph
              {graph && (
                <span className="rounded-full border border-line bg-raised px-1.5 py-0.5 text-2xs font-normal text-faint">
                  {formatNumber(graph.nodes.length)} symbols
                </span>
              )}
            </div>
            <div className="mt-0.5 text-2xs text-faint">
              Resolved call relationships between functions and methods, with unresolved calls listed as evidence.
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <SymbolPicker
              repositoryId={repositoryId}
              value={rootSymbolId}
              label={rootLabel}
              onSelect={(id, label) => {
                setRootSymbolId(id);
                setRootLabel(label);
              }}
            />
            {(rootSymbolId || depth !== 2 || direction !== "both") && (
              <Button
                size="sm"
                variant="ghost"
                icon={<RotateCcw size={12} />}
                onClick={() => {
                  setRootSymbolId(null);
                  setRootLabel(null);
                  setDepth(2);
                  setDirection("both");
                }}
              >
                Reset
              </Button>
            )}
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
          <div className="flex items-center gap-2">
            <span className="text-2xs uppercase tracking-wide text-faint">Direction</span>
            <Segmented
              size="sm"
              value={direction}
              onChange={(value) => setDirection(value)}
              options={[
                { value: "both", label: "Both" },
                { value: "outgoing", label: "Callees" },
                { value: "incoming", label: "Callers" },
              ]}
            />
          </div>
          <div className="flex items-center gap-2">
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
          {graph && (
            <div className="ml-auto flex flex-wrap items-center gap-3 text-2xs text-faint">
              <span>
                <span className="text-muted">{graph.nodes.length}</span> nodes
              </span>
              <span>
                <span className="text-muted">{graph.edges.length}</span> edges
              </span>
              <span className={cn(graph.unresolved.length > 0 && "text-warning")}>
                <span>{graph.unresolved.length}</span> unresolved
              </span>
              {graph.truncated && (
                <span className="inline-flex items-center gap-1 text-warning">
                  <CircleAlert size={10} /> truncated
                </span>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="flex min-h-0 flex-1">
        <div className="min-w-0 flex-1 p-3 lg:p-4">
          {callGraphQuery.isLoading && <LoadingState label="Tracing calls…" />}
          {callGraphQuery.error && <ErrorState error={callGraphQuery.error} />}
          {graph && (
            <GraphCanvas
              nodes={graph.nodes}
              edges={graph.edges}
              height="calc(100vh - 196px)"
              selectedId={rootSymbolId}
              onNodeClick={(node) => {
                if (node?.symbolId) {
                  setRootSymbolId(node.symbolId);
                  setRootLabel(node.label);
                }
              }}
              className="h-full"
            />
          )}
        </div>

        <aside className="hidden w-[320px] shrink-0 overflow-y-auto border-l border-line bg-[#0a0c0f] lg:block">
          <div className="border-b border-line px-3.5 py-2.5">
            <div className="flex items-center gap-2 text-2xs uppercase tracking-wide text-faint">
              <Share2 size={11} /> Graph summary
            </div>
          </div>
          <div className="p-3.5">
            <div className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line">
              <div className="bg-surface px-2.5 py-2">
                <div className="text-2xs text-faint">Nodes</div>
                <div className="text-lg font-semibold text-ink">{graph?.nodes.length ?? 0}</div>
              </div>
              <div className="bg-surface px-2.5 py-2">
                <div className="text-2xs text-faint">Edges</div>
                <div className="text-lg font-semibold text-ink">{graph?.edges.length ?? 0}</div>
              </div>
            </div>
            {rootSymbolId && rootLabel && (
              <div className="mt-3 rounded-md border border-accent/20 bg-accent/5 px-2.5 py-2">
                <div className="text-2xs uppercase tracking-wide text-accent">Root symbol</div>
                <div className="mono mt-1 truncate text-xs text-ink">{rootLabel}</div>
                <div className="mt-1 flex gap-2">
                  <Link
                    to={`/r/${repositoryId}/symbols?symbol=${rootSymbolId}`}
                    className="text-2xs text-accent hover:underline"
                  >
                    Open symbol
                  </Link>
                  <Link
                    to={`/r/${repositoryId}/impact?symbol=${rootSymbolId}`}
                    className="text-2xs text-accent hover:underline"
                  >
                    Impact
                  </Link>
                </div>
              </div>
            )}

            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between text-2xs uppercase tracking-wide text-faint">
                <span>Unresolved calls</span>
                <span>{graph?.unresolved.length ?? 0}</span>
              </div>
              {graph && graph.unresolved.length === 0 ? (
                <div className="rounded-md border border-dashed border-line px-2.5 py-4 text-center text-2xs text-faint">
                  All calls in this view resolved.
                </div>
              ) : (
                <div className="space-y-1">
                  {graph?.unresolved.slice(0, 40).map((call, index) => (
                    <div
                      key={`${call.callerId}-${index}`}
                      className="rounded border border-line bg-surface px-2 py-1.5"
                    >
                      <div className="mono truncate text-2xs text-muted">{call.name}</div>
                      <div className="mt-0.5 flex items-center justify-between text-2xs text-faint">
                        <span>line {call.line}</span>
                        <span className="mono truncate text-faint/70">{call.fileId?.slice(0, 8)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="mt-4 rounded-md border border-line bg-surface px-2.5 py-2 text-2xs leading-relaxed text-faint">
              <div className="mb-1 flex items-center gap-1.5 text-muted">
                <GitBranch size={11} /> How calls resolve
              </div>
              Calls are matched to declarations using local scope, imports and class ownership.
              Unresolved calls are shown rather than silently dropped. Click any function node to
              re-root the graph.
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

function SymbolPicker({
  repositoryId,
  value,
  label,
  onSelect,
}: {
  repositoryId: string;
  value: string | null;
  label: string | null;
  onSelect: (id: string | null, label: string | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");

  const resultsQuery = useQuery({
    queryKey: ["symbol-picker", repositoryId, query],
    queryFn: () =>
      listSymbols(repositoryId, {
        q: query || undefined,
        pageSize: 12,
        types: "function,method",
        sort: "complexity",
      }),
    enabled: open,
  });

  if (value && !open) {
    return (
      <div className="flex h-8 items-center gap-2 rounded-md border border-accent/25 bg-accent/5 px-2.5">
        <FunctionSquare size={12} className="text-accent" />
        <span className="mono max-w-[160px] truncate text-2xs text-ink">{label ?? value}</span>
        <button
          onClick={() => {
            onSelect(null, null);
            setQuery("");
          }}
          aria-label="Clear root symbol"
          className="text-faint hover:text-ink"
        >
          <X size={11} />
        </button>
      </div>
    );
  }

  return (
    <div className="relative">
      <div className="relative">
        <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
        <Input
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          placeholder="Root symbol…"
          className="h-8 w-52 pl-8 text-xs"
        />
        {open && (
          <button
            onClick={() => setOpen(false)}
            className="absolute right-2 top-1/2 -translate-y-1/2 text-faint hover:text-ink"
            aria-label="Close symbol picker"
          >
            <X size={12} />
          </button>
        )}
      </div>
      {open && (
        <>
          <div className="fixed inset-0 z-20" onClick={() => setOpen(false)} />
          <div className="animate-rise absolute right-0 top-[calc(100%+5px)] z-30 max-h-72 w-[330px] overflow-y-auto rounded-lg border border-line-strong bg-overlay p-1 shadow-pop">
            {resultsQuery.isLoading && (
              <div className="flex items-center justify-center gap-2 py-4 text-2xs text-faint">
                <Spinner /> Searching…
              </div>
            )}
            {resultsQuery.data?.items.length === 0 && (
              <div className="py-4 text-center text-2xs text-faint">No matching functions.</div>
            )}
            {resultsQuery.data?.items.map((symbol) => (
              <button
                key={symbol.id}
                onClick={() => {
                  onSelect(symbol.id, symbol.name);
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
                <span className="text-2xs text-faint">:{symbol.startLine}</span>
              </button>
            ))}
            {resultsQuery.data && resultsQuery.data.items.length > 0 && (
              <div className="mt-1 border-t border-line px-2 py-1 text-2xs text-faint">
                {formatNumber(resultsQuery.data.meta.total)} functions · sorted by size
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
