import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  ChevronRight,
  Code2,
  Database,
  FileCode2,
  Globe,
  Lock,
  Search,
  Shield,
  Sparkles,
  X,
  Zap,
} from "lucide-react";
import { getEndpoints } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { MethodBadge } from "./OverviewPage";
import { cn, formatNumber, titleCase } from "../lib/utils";
import {
  Badge,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Panel,
  PanelHeader,
  SectionHeading,
  Segmented,
} from "../components/ui";

const METHODS = ["", "GET", "POST", "PUT", "PATCH", "DELETE"] as const;

export function ApiExplorerPage() {
  const { repositoryId } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedId = searchParams.get("endpoint");
  const [query, setQuery] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [method, setMethod] = useState<string>("");

  const endpointsQuery = useQuery({
    queryKey: ["endpoints", repositoryId, appliedQuery, method],
    queryFn: () =>
      getEndpoints(repositoryId, {
        q: appliedQuery || undefined,
        method: method || undefined,
      }),
  });

  const endpoints = endpointsQuery.data?.endpoints ?? [];
  const selected = useMemo(
    () => endpoints.find((endpoint) => endpoint.id === selectedId) ?? null,
    [endpoints, selectedId],
  );

  const grouped = useMemo(() => {
    const map = new Map<string, typeof endpoints>();
    endpoints.forEach((endpoint) => {
      const base = endpoint.path.split("/").slice(0, 2).join("/") || "/";
      const list = map.get(base) ?? [];
      list.push(endpoint);
      map.set(base, list);
    });
    return [...map.entries()];
  }, [endpoints]);

  const selectEndpoint = (id: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (id) next.set("endpoint", id);
    else next.delete("endpoint");
    setSearchParams(next, { replace: true });
  };

  return (
    <div className="mx-auto max-w-[1320px] px-5 py-6 lg:px-8">
      <SectionHeading
        eyebrow="API surface"
        title="HTTP routes"
        description="Framework-aware endpoint detection for FastAPI, Flask, Django, Express, Spring and more."
        actions={
          endpointsQuery.data && (
            <Badge tone="outline">
              {formatNumber(endpointsQuery.data.summary.total)} endpoints
            </Badge>
          )
        }
      />

      {endpointsQuery.isLoading && <LoadingState label="Detecting routes…" />}
      {endpointsQuery.error && <ErrorState error={endpointsQuery.error} />}

      {endpointsQuery.data && (
        <>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-6">
            <SummaryCard label="Total" value={endpointsQuery.data.summary.total} active={!method} onClick={() => setMethod("")} />
            {endpointsQuery.data.summary.methods.map((item) => (
              <SummaryCard
                key={item.name}
                label={item.name}
                value={item.count}
                active={method === item.name}
                onClick={() => setMethod(method === item.name ? "" : item.name)}
              />
            ))}
            <div className="rounded-lg border border-line bg-surface px-3.5 py-3">
              <div className="text-2xs uppercase tracking-wide text-faint">Frameworks</div>
              <div className="mt-1 flex flex-wrap gap-1">
                {endpointsQuery.data.summary.frameworks.map((framework) => (
                  <span key={framework.name} className="rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-muted">
                    {framework.name}
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <Segmented
                value={method}
                onChange={setMethod}
                options={METHODS.map((value) => ({
                  value,
                  label: value || "All",
                }))}
              />
            </div>
            <div className="relative w-full sm:w-72">
              <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && setAppliedQuery(query.trim())}
                placeholder="Filter by path or handler…"
                className="h-8 pl-8 text-xs"
              />
            </div>
          </div>

          <div className={cn("mt-3 grid gap-4", selected && "xl:grid-cols-[1fr_420px]")}>
            <div className="min-w-0">
              {endpoints.length === 0 ? (
                <EmptyState
                  icon={<Globe size={20} />}
                  title="No endpoints detected"
                  description="Either this repository exposes no HTTP routes, or its framework is not recognized. Static detection may miss dynamically registered routes."
                />
              ) : (
                <div className="space-y-3">
                  {grouped.map(([group, items]) => (
                    <Panel key={group} className="overflow-hidden">
                      <div className="flex items-center gap-2 border-b border-line bg-surface px-3.5 py-2">
                        <ChevronRight size={11} className="text-faint" />
                        <span className="mono text-2xs text-muted">{group}</span>
                        <span className="rounded bg-raised px-1.5 py-0.5 text-2xs text-faint">{items.length}</span>
                      </div>
                      <div className="divide-y divide-line/70">
                        {items.map((endpoint) => (
                          <button
                            key={endpoint.id}
                            onClick={() => selectEndpoint(endpoint.id)}
                            className={cn(
                              "flex w-full items-center gap-3 px-3.5 py-2 text-left transition-colors hover:bg-raised/50",
                              endpoint.id === selectedId && "bg-accent/[0.06]",
                            )}
                          >
                            <MethodBadge method={endpoint.method} />
                            <span className="mono min-w-0 flex-1 truncate text-xs text-ink">{endpoint.path}</span>
                            <span className="hidden max-w-[200px] truncate text-2xs text-faint sm:block">
                              {endpoint.handlerName ?? "anonymous handler"}
                            </span>
                            <span className="hidden rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-faint md:inline">
                              {endpoint.framework}
                            </span>
                            {endpoint.authRequired !== null && (
                              <Shield size={11} className={endpoint.authRequired ? "text-warning" : "text-faint/50"} />
                            )}
                            <ArrowUpRight size={11} className="text-faint" />
                          </button>
                        ))}
                      </div>
                    </Panel>
                  ))}
                </div>
              )}
            </div>

            {selected && (
              <aside className="animate-in h-fit overflow-hidden rounded-xl border border-line bg-surface">
                <div className="flex items-start justify-between gap-2 border-b border-line px-4 py-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <MethodBadge method={selected.method} />
                      <span className="mono truncate text-xs font-medium text-ink">{selected.path}</span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-2xs text-faint">
                      <span>{selected.framework}</span>
                      {selected.handlerName && (
                        <>
                          <span>·</span>
                          <span className="mono">{selected.handlerName}</span>
                        </>
                      )}
                      <span>·</span>
                      <span>line {selected.line}</span>
                    </div>
                  </div>
                  <button onClick={() => selectEndpoint(null)} className="text-faint hover:text-ink">
                    <X size={14} />
                  </button>
                </div>

                <div className="space-y-3.5 p-4">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone={selected.confidence === "confirmed" ? "accent" : "warning"}>
                      {selected.confidence}
                    </Badge>
                    {selected.authRequired !== null && (
                      <Badge tone={selected.authRequired ? "warning" : "outline"}>
                        {selected.authRequired ? "auth required" : "public"}
                      </Badge>
                    )}
                    {selected.requestModel && <Badge tone="violet">request: {selected.requestModel}</Badge>}
                    {selected.responseModel && <Badge tone="violet">response: {selected.responseModel}</Badge>}
                  </div>

                  <Link
                    to={`/r/${repositoryId}/files?file=${selected.fileId}`}
                    className="flex items-center gap-2 rounded-md border border-line bg-canvas px-2.5 py-2 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                  >
                    <FileCode2 size={12} className="text-faint" />
                    <span className="mono min-w-0 flex-1 truncate">{selected.filePath}</span>
                    <span className="text-faint">:{selected.line}</span>
                  </Link>

                  {selected.summary && (
                    <p className="text-xs leading-relaxed text-muted">{selected.summary}</p>
                  )}

                  {selected.parameters.length > 0 && (
                    <div className="overflow-hidden rounded-md border border-line">
                      <div className="border-b border-line bg-surface px-2.5 py-1.5 text-2xs uppercase tracking-wide text-faint">
                        Parameters · {selected.parameters.length}
                      </div>
                      <div className="divide-y divide-line/70">
                        {selected.parameters.map((parameter, index) => {
                          const name = String(parameter.name ?? `param${index}`);
                          const type = parameter.type ? String(parameter.type) : "unknown";
                          const defaultValue = parameter.default ? String(parameter.default) : null;
                          const optional = Boolean(parameter.optional);
                          return (
                            <div key={index} className="px-2.5 py-1.5 text-2xs">
                              <div className="flex items-center gap-2">
                                <span className="mono text-ink">{name}</span>
                                <span className="mono text-faint">{type}{optional ? "?" : ""}</span>
                                {defaultValue && (
                                  <span className="ml-auto mono truncate text-faint/80">= {defaultValue}</span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {selected.relatedModels.length > 0 && (
                    <div>
                      <div className="mb-1.5 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-faint">
                        <Database size={11} /> Related models
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {selected.relatedModels.map((model) => (
                          <Link
                            key={model}
                            to={`/r/${repositoryId}/database`}
                            className="rounded border border-violet/25 bg-violet/10 px-1.5 py-0.5 text-2xs text-violet hover:bg-violet/20"
                          >
                            {model}
                          </Link>
                        ))}
                      </div>
                    </div>
                  )}

                  {selected.relatedServices.length > 0 && (
                    <div>
                      <div className="mb-1.5 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-faint">
                        <Code2 size={11} /> Related services
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {selected.relatedServices.map((service) => (
                          <span key={service} className="rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-muted">
                            {service}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-1.5 border-t border-line pt-3">
                    {selected.handlerSymbolId && (
                      <Link
                        to={`/r/${repositoryId}/symbols?symbol=${selected.handlerSymbolId}`}
                        className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                      >
                        <ArrowUpRight size={11} /> Open handler
                      </Link>
                    )}
                    <Link
                      to={`/r/${repositoryId}/assistant?endpoint=${selected.id}`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                    >
                      <Sparkles size={11} /> Ask about endpoint
                    </Link>
                  </div>
                </div>
              </aside>
            )}
          </div>

          <p className="mt-4 flex items-start gap-2 text-2xs leading-relaxed text-faint">
            <Zap size={11} className="mt-0.5 shrink-0" />
            {endpointsQuery.data.notes.join(" ")}
          </p>
        </>
      )}
    </div>
  );
}

function SummaryCard({
  label,
  value,
  active,
  onClick,
}: {
  label: string;
  value: number;
  active?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "rounded-lg border px-3.5 py-3 text-left transition-colors",
        active
          ? "border-accent/40 bg-accent/[0.06]"
          : "border-line bg-surface hover:border-line-strong",
      )}
    >
      <div className={cn("text-2xs uppercase tracking-wide", active ? "text-accent" : "text-faint")}>{label}</div>
      <div className="mt-1 text-xl font-semibold text-ink">{formatNumber(value)}</div>
    </button>
  );
}
