import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  CircleAlert,
  Crosshair,
  ExternalLink,
  FileCode2,
  Filter,
  GitBranch,
  Layers,
  Maximize2,
  Network,
  Package,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import { getDependencyGraph } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { GraphCanvas } from "../components/GraphCanvas";
import type { GraphNode } from "../lib/types";
import { cn, formatNumber, languageColor, titleCase } from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Panel,
  Segmented,
  Select,
  Toggle,
} from "../components/ui";

export function DependencyGraphPage() {
  const { repositoryId, repository } = useRepository();
  const [view, setView] = useState<"file" | "module" | "package">("file");
  const [includeExternal, setIncludeExternal] = useState(false);
  const [language, setLanguage] = useState("");
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [focus, setFocus] = useState<string | null>(null);
  const [depth, setDepth] = useState(2);
  const [selected, setSelected] = useState<GraphNode | null>(null);

  const graphQuery = useQuery({
    queryKey: ["dependency-graph", repositoryId, view, includeExternal, language, appliedSearch, focus, depth],
    queryFn: () =>
      getDependencyGraph(repositoryId, {
        view,
        includeExternal,
        language: language || undefined,
        q: appliedSearch || undefined,
        focus: focus || undefined,
        depth,
      }),
  });

  const graph = graphQuery.data;
  const nodes = graph?.nodes ?? [];
  const edges = graph?.edges ?? [];

  const neighbors = useMemo(() => {
    if (!selected || !graph) return [];
    const ids = new Set<string>();
    graph.edges.forEach((edge) => {
      if (edge.source === selected.id) ids.add(edge.target);
      if (edge.target === selected.id) ids.add(edge.source);
    });
    return nodes.filter((node) => ids.has(node.id));
  }, [selected, graph, nodes]);

  const selectedConnections = useMemo(() => {
    if (!selected || !graph) return { outgoing: 0, incoming: 0 };
    return {
      outgoing: graph.edges.filter((edge) => edge.source === selected.id).length,
      incoming: graph.edges.filter((edge) => edge.target === selected.id).length,
    };
  }, [selected, graph]);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="border-b border-line px-5 py-3 lg:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Network size={15} className="text-accent" />
              Dependency graph
              {graph && (
                <span className="rounded-full border border-line bg-raised px-1.5 py-0.5 text-2xs font-normal text-faint">
                  {formatNumber(graph.stats.nodeCount)} nodes
                </span>
              )}
            </div>
            <div className="mt-0.5 text-2xs text-faint">
              Internal imports resolved across files, modules or packages. External modules are optional.
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Segmented
              value={view}
              onChange={(value) => {
                setView(value);
                setFocus(null);
                setSelected(null);
              }}
              options={[
                { value: "file", label: "Files" },
                { value: "module", label: "Modules" },
                { value: "package", label: "Packages" },
              ]}
            />
            <div className="relative">
              <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
              <Input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && setAppliedSearch(search.trim())}
                placeholder="Filter nodes…"
                className="h-8 w-40 pl-8 text-xs"
              />
            </div>
            <Select value={language} onChange={(event) => setLanguage(event.target.value)} className="h-8 w-36 text-xs">
              <option value="">All languages</option>
              {Object.entries(repository.languages ?? {})
                .sort((a, b) => b[1] - a[1])
                .map(([item, count]) => (
                  <option key={item} value={item}>
                    {titleCase(item)} ({count})
                  </option>
                ))}
            </Select>
            <label className="flex h-8 cursor-pointer items-center gap-2 rounded-md border border-line bg-canvas px-2.5 text-2xs text-muted">
              <Toggle checked={includeExternal} onChange={setIncludeExternal} label="Include external modules" />
              External
            </label>
            {focus && (
              <Button
                size="sm"
                variant="ghost"
                icon={<RotateCcw size={12} />}
                onClick={() => {
                  setFocus(null);
                  setSelected(null);
                }}
              >
                Reset focus
              </Button>
            )}
          </div>
        </div>

        {graph && (
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-2xs text-faint">
            <span>
              <span className="text-muted">{formatNumber(graph.stats.nodeCount)}</span> nodes
            </span>
            <span>
              <span className="text-muted">{formatNumber(graph.stats.edgeCount)}</span> edges
            </span>
            <span>
              density <span className="text-muted">{graph.stats.density ?? "—"}</span>
            </span>
            <span className={cn(graph.stats.cycleCount > 0 && "text-warning")}>
              <span>{formatNumber(graph.stats.cycleCount)}</span> cycles
            </span>
            <span>
              <span className="text-muted">{formatNumber(graph.stats.externalCount)}</span> external modules
            </span>
            {graph.stats.truncated && (
              <span className="inline-flex items-center gap-1 text-warning">
                <CircleAlert size={10} /> Graph truncated for rendering
              </span>
            )}
            {focus && (
              <Badge tone="accent">
                Focused · depth {depth}
              </Badge>
            )}
            <span className="ml-auto hidden items-center gap-3 sm:flex">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-accent" /> file
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-faint" /> external
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-danger" /> cycle
              </span>
            </span>
          </div>
        )}
      </div>

      <div className="flex min-h-0 flex-1">
        <div className="min-w-0 flex-1 p-3 lg:p-4">
          {graphQuery.isLoading && <LoadingState label="Building dependency graph…" />}
          {graphQuery.error && <ErrorState error={graphQuery.error} />}
          {graph && (
            <GraphCanvas
              nodes={nodes}
              edges={edges}
              height="calc(100vh - 178px)"
              onNodeClick={(node) => setSelected(node)}
              selectedId={selected?.id}
              className="h-full"
            />
          )}
        </div>

        <aside className="hidden w-[310px] shrink-0 overflow-y-auto border-l border-line bg-[#0a0c0f] lg:block">
          {selected ? (
            <div className="animate-in">
              <div className="flex items-start justify-between gap-2 border-b border-line px-3.5 py-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-2 w-2 shrink-0 rounded-full"
                      style={{
                        backgroundColor:
                          selected.type === "external" ? "#6b7684" : languageColor(selected.language),
                      }}
                    />
                    <span className="mono truncate text-xs font-medium text-ink">{selected.label}</span>
                  </div>
                  <div className="mt-1 text-2xs text-faint">{selected.type}</div>
                </div>
                <button onClick={() => setSelected(null)} className="text-faint hover:text-ink">
                  <X size={14} />
                </button>
              </div>
              <div className="space-y-3 p-3.5">
                <div className="grid grid-cols-3 gap-px overflow-hidden rounded-md border border-line bg-line">
                  {[
                    ["Degree", selected.degree],
                    ["In", selectedConnections.incoming],
                    ["Out", selectedConnections.outgoing],
                  ].map(([label, value]) => (
                    <div key={label} className="bg-surface px-2 py-2 text-center">
                      <div className="text-2xs text-faint">{label}</div>
                      <div className="text-sm font-semibold text-ink">{value}</div>
                    </div>
                  ))}
                </div>

                {selected.path && (
                  <div>
                    <div className="text-2xs uppercase tracking-wide text-faint">Path</div>
                    <div className="mono mt-1 break-all text-2xs text-muted">{selected.path}</div>
                  </div>
                )}
                {selected.language && (
                  <div className="flex items-center gap-2 text-2xs text-faint">
                    <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: languageColor(selected.language) }} />
                    {titleCase(selected.language)}
                  </div>
                )}

                <div className="flex flex-wrap gap-1.5">
                  {selected.type !== "external" && (
                    <Button
                      size="sm"
                      icon={<Crosshair size={12} />}
                      onClick={() => setFocus(selected.id)}
                    >
                      Focus subgraph
                    </Button>
                  )}
                  {selected.fileId && (
                    <Link to={`/r/${repositoryId}/files?file=${selected.fileId}`}>
                      <Button size="sm" variant="ghost" icon={<FileCode2 size={12} />}>
                        Open file
                      </Button>
                    </Link>
                  )}
                  {selected.symbolId && (
                    <Link to={`/r/${repositoryId}/symbols?symbol=${selected.symbolId}`}>
                      <Button size="sm" variant="ghost" icon={<ArrowUpRight size={12} />}>
                        Symbol
                      </Button>
                    </Link>
                  )}
                </div>

                {focus && (
                  <div>
                    <div className="mb-1 flex items-center justify-between text-2xs text-faint">
                      <span>Focus depth</span>
                      <span>{depth}</span>
                    </div>
                    <input
                      type="range"
                      min={1}
                      max={5}
                      value={depth}
                      onChange={(event) => setDepth(Number(event.target.value))}
                      className="w-full accent-[rgb(var(--accent))]"
                    />
                  </div>
                )}

                <div>
                  <div className="mb-1.5 text-2xs uppercase tracking-wide text-faint">
                    Connections · {neighbors.length}
                  </div>
                  <div className="space-y-1">
                    {neighbors.slice(0, 30).map((node) => (
                      <button
                        key={node.id}
                        onClick={() => setSelected(node)}
                        className="flex w-full items-center gap-2 rounded px-1.5 py-1 text-left transition-colors hover:bg-raised"
                      >
                        <span
                          className="h-1.5 w-1.5 shrink-0 rounded-full"
                          style={{
                            backgroundColor: node.type === "external" ? "#6b7684" : languageColor(node.language),
                          }}
                        />
                        <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">{node.label}</span>
                        <span className="text-2xs text-faint">{node.degree}</span>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="p-3.5">
              <div className="mb-2 text-2xs uppercase tracking-wide text-faint">Graph summary</div>
              {graph?.stats.highestDegree.length ? (
                <div className="space-y-1">
                  {graph.stats.highestDegree.map((item) => (
                    <div key={item.id} className="flex items-center gap-2 rounded px-1.5 py-1 text-2xs">
                      <GitBranch size={11} className="text-faint" />
                      <span className="min-w-0 flex-1 truncate text-muted">{item.label}</span>
                      <span className="text-faint">{item.degree}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-2xs text-faint">No connections in the current view.</div>
              )}

              {graph?.cycles && graph.cycles.length > 0 && (
                <div className="mt-4">
                  <div className="mb-2 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-warning">
                    <CircleAlert size={11} /> Cycles · {graph.cycles.length}
                  </div>
                  <div className="space-y-1">
                    {graph.cycles.slice(0, 6).map((cycle, index) => (
                      <div key={index} className="rounded border border-warning/20 bg-warning/5 px-2 py-1.5 text-2xs text-muted">
                        {cycle.slice(0, 4).join(" → ")}
                        {cycle.length > 4 ? ` → ${cycle[0]}` : ""}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {graph?.external && graph.external.length > 0 && (
                <div className="mt-4">
                  <div className="mb-2 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-faint">
                    <Package size={11} /> External modules
                  </div>
                  <div className="space-y-1">
                    {graph.external.slice(0, 12).map((item) => (
                      <div key={item.name} className="flex items-center gap-2 rounded px-1.5 py-1 text-2xs">
                        <ExternalLink size={10} className="text-faint" />
                        <span className="mono min-w-0 flex-1 truncate text-muted">{item.name}</span>
                        <span className="text-faint">{item.count}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-5 rounded-md border border-line bg-surface px-2.5 py-2 text-2xs leading-relaxed text-faint">
                <div className="mb-1 flex items-center gap-1.5 text-muted">
                  <Layers size={11} /> Interaction
                </div>
                Click a node to inspect connections. Focus a node to limit the graph to its
                neighborhood. Drag nodes to rearrange; scroll to zoom.
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

