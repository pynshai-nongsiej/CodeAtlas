import { useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  CircleAlert,
  FileCode2,
  Info,
  Lightbulb,
  Search,
  ShieldAlert,
  Sparkles,
  TriangleAlert,
} from "lucide-react";
import { getInsights } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { cn, formatNumber, severityStyle, titleCase } from "../lib/utils";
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

export function InsightsPage() {
  const { repositoryId } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const focusedFinding = searchParams.get("finding");
  const [severity, setSeverity] = useState("all");
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");

  const insightsQuery = useQuery({
    queryKey: ["insights", repositoryId],
    queryFn: () => getInsights(repositoryId),
  });

  const insights = insightsQuery.data;
  const findings = useMemo(() => {
    const term = query.trim().toLowerCase();
    return (insights?.findings ?? []).filter((finding) => {
      if (severity !== "all" && finding.severity !== severity) return false;
      if (category !== "all" && finding.findingType !== category) return false;
      if (term) {
        return (
          finding.title.toLowerCase().includes(term) ||
          (finding.description ?? "").toLowerCase().includes(term) ||
          (finding.filePath ?? "").toLowerCase().includes(term)
        );
      }
      return true;
    });
  }, [insights, severity, category, query]);

  return (
    <div className="mx-auto max-w-[1200px] px-5 py-6 lg:px-8">
      <SectionHeading
        eyebrow="Insights"
        title="Codebase health & findings"
        description="Heuristic findings from resolved dependencies and parser output. Every finding includes its evidence and limitations."
        actions={
          insights && (
            <div className="flex items-center gap-1.5">
              {insights.severityCounts.map((item) => (
                <Badge
                  key={item.name}
                  tone={item.name === "warning" ? "warning" : item.name === "error" ? "danger" : "accent"}
                >
                  {titleCase(item.name)} · {item.count}
                </Badge>
              ))}
            </div>
          )
        }
      />

      {insightsQuery.isLoading && <LoadingState label="Analyzing findings…" />}
      {insightsQuery.error && <ErrorState error={insightsQuery.error} />}

      {insights && (
        <>
          <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4 xl:grid-cols-7">
            <SummaryTile label="Total" value={insights.summary.totalFindings} icon={<Sparkles size={13} />} />
            <SummaryTile label="Warnings" value={insights.summary.warnings} icon={<TriangleAlert size={13} />} tone="warning" />
            <SummaryTile label="Info" value={insights.summary.info} icon={<Info size={13} />} />
            <SummaryTile label="Cycles" value={insights.summary.circularDependencies} icon={<CircleAlert size={13} />} tone={insights.summary.circularDependencies ? "warning" : undefined} />
            <SummaryTile label="Unresolved calls" value={insights.summary.unresolvedCalls} icon={<Search size={13} />} />
            <SummaryTile label="Unused imports" value={insights.summary.unusedImports} icon={<FileCode2 size={13} />} />
            <SummaryTile label="Complex functions" value={insights.summary.complexFunctions} icon={<ShieldAlert size={13} />} tone={insights.summary.complexFunctions ? "warning" : undefined} />
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_320px]">
            <div>
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <Segmented
                  size="sm"
                  value={severity}
                  onChange={setSeverity}
                  options={[
                    { value: "all", label: "All" },
                    { value: "warning", label: "Warnings" },
                    { value: "info", label: "Info" },
                  ]}
                />
                <select
                  value={category}
                  onChange={(event) => setCategory(event.target.value)}
                  className="h-7 rounded-md border border-line bg-canvas px-2 text-2xs text-muted focus:border-accent/50 focus:outline-none"
                >
                  <option value="all">All categories</option>
                  {insights.categoryCounts.map((item) => (
                    <option key={item.name} value={item.name}>
                      {titleCase(item.name)} ({item.count})
                    </option>
                  ))}
                </select>
                <div className="relative ml-auto w-full sm:w-56">
                  <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
                  <Input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="Filter findings…"
                    className="h-7 pl-8 text-xs"
                  />
                </div>
              </div>

              {findings.length === 0 ? (
                <EmptyState
                  icon={<CheckCircle2 size={22} className="text-success" />}
                  title={insights.findings.length === 0 ? "No findings" : "No findings match the filters"}
                  description={
                    insights.findings.length === 0
                      ? "The analysis did not flag any issues in the indexed code."
                      : "Adjust the severity, category or text filter."
                  }
                />
              ) : (
                <div className="space-y-2">
                  {findings.map((finding) => {
                    const style = severityStyle(finding.severity);
                    const focused = focusedFinding === finding.id;
                    return (
                      <Panel
                        key={finding.id}
                        className={cn(
                          "overflow-hidden transition-colors",
                          focused && "border-accent/40",
                        )}
                      >
                        <button
                          onClick={() => {
                            const next = new URLSearchParams(searchParams);
                            if (focused) next.delete("finding");
                            else next.set("finding", finding.id);
                            setSearchParams(next, { replace: true });
                          }}
                          className="flex w-full items-start gap-3 px-4 py-3 text-left"
                        >
                          <span className={cn("mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-md border", style.className)}>
                            {finding.severity === "warning" ? (
                              <AlertTriangle size={12} />
                            ) : (
                              <Info size={12} />
                            )}
                          </span>
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-medium text-ink">{finding.title}</span>
                              <Badge tone={finding.severity === "warning" ? "warning" : "accent"}>
                                {finding.findingType.replace(/_/g, " ")}
                              </Badge>
                            </div>
                            <div className="mt-0.5 flex flex-wrap items-center gap-2 text-2xs text-faint">
                              {finding.filePath && (
                                <span className="mono">
                                  {finding.filePath}
                                  {finding.line ? `:${finding.line}` : ""}
                                </span>
                              )}
                              {finding.metric !== null && finding.metric !== undefined && (
                                <span>· metric: {finding.metric}</span>
                              )}
                            </div>
                            {focused && (
                              <div className="mt-2.5 space-y-2.5">
                                {finding.description && (
                                  <p className="text-xs leading-relaxed text-muted">{finding.description}</p>
                                )}
                                {Object.keys(finding.evidence ?? {}).length > 0 && (
                                  <div className="overflow-hidden rounded-md border border-line bg-canvas">
                                    <div className="border-b border-line px-2.5 py-1.5 text-2xs uppercase tracking-wide text-faint">
                                      Evidence
                                    </div>
                                    <pre className="mono overflow-x-auto px-2.5 py-2 text-[10.5px] leading-relaxed text-muted">
                                      {JSON.stringify(finding.evidence, null, 2)}
                                    </pre>
                                  </div>
                                )}
                                <div className="flex flex-wrap gap-2">
                                  {finding.fileId && (
                                    <Link
                                      to={`/r/${repositoryId}/files?file=${finding.fileId}${finding.line ? `&line=${finding.line}` : ""}`}
                                      className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                                    >
                                      <FileCode2 size={11} /> Open file
                                    </Link>
                                  )}
                                  {finding.symbolId && (
                                    <Link
                                      to={`/r/${repositoryId}/symbols?symbol=${finding.symbolId}`}
                                      className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                                    >
                                      <ArrowUpRight size={11} /> Open symbol
                                    </Link>
                                  )}
                                </div>
                              </div>
                            )}
                          </div>
                          <span className="mt-0.5 shrink-0 text-2xs text-faint">
                            {focused ? "Hide" : "Details"}
                          </span>
                        </button>
                      </Panel>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="space-y-4">
              <Panel>
                <PanelHeader title="Categories" icon={<ShieldAlert size={14} />} />
                <div className="space-y-1.5 p-3">
                  <button
                    onClick={() => setCategory("all")}
                    className={cn(
                      "flex w-full items-center justify-between rounded px-2 py-1.5 text-2xs transition-colors",
                      category === "all" ? "bg-raised text-ink" : "text-muted hover:bg-raised/60",
                    )}
                  >
                    <span>All findings</span>
                    <span className="text-faint">{insights.summary.totalFindings}</span>
                  </button>
                  {insights.categoryCounts.map((item) => (
                    <button
                      key={item.name}
                      onClick={() => setCategory(item.name)}
                      className={cn(
                        "flex w-full items-center justify-between rounded px-2 py-1.5 text-2xs transition-colors",
                        category === item.name ? "bg-raised text-ink" : "text-muted hover:bg-raised/60",
                      )}
                    >
                      <span>{titleCase(item.name)}</span>
                      <span className="text-faint">{item.count}</span>
                    </button>
                  ))}
                  {insights.categoryCounts.length === 0 && (
                    <div className="py-3 text-center text-2xs text-faint">No categories.</div>
                  )}
                </div>
              </Panel>

              <Panel>
                <PanelHeader title="How to read findings" icon={<Lightbulb size={14} />} />
                <div className="space-y-2.5 px-3.5 py-3">
                  <p className="text-2xs leading-relaxed text-muted">
                    Findings are deterministic heuristics derived from parsed structure and resolved
                    imports. They are starting points for review, not correctness guarantees.
                  </p>
                  <div className="rounded-md border border-warning/20 bg-warning/[0.04] px-2.5 py-2 text-2xs leading-relaxed text-warning/90">
                    <span className="font-medium">Limitations</span>
                    <ul className="mt-1 space-y-1">
                      {insights.limitations.map((limitation, index) => (
                        <li key={index} className="flex items-start gap-1.5">
                          <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-warning/60" />
                          {limitation}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Panel>

              <Panel>
                <div className="flex items-center gap-2 px-3.5 py-2.5">
                  <CheckCircle2 size={13} className="text-success" />
                  <span className="text-2xs text-muted">
                    {formatNumber(insights.summary.totalFindings)} findings from{" "}
                    {formatNumber(insights.summary.unresolvedCalls + insights.summary.unusedImports)} heuristics
                  </span>
                </div>
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function SummaryTile({
  label,
  value,
  icon,
  tone,
}: {
  label: string;
  value: number;
  icon: ReactNode;
  tone?: "warning";
}) {
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2.5">
      <div className="flex items-center justify-between">
        <span className="text-2xs uppercase tracking-wide text-faint">{label}</span>
        <span className={tone === "warning" ? "text-warning" : "text-faint"}>{icon}</span>
      </div>
      <div className={cn("mt-1 text-lg font-semibold tabular-nums", tone === "warning" ? "text-warning" : "text-ink")}>
        {formatNumber(value)}
      </div>
    </div>
  );
}
