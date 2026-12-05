import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Boxes,
  Braces,
  CircleDot,
  Clock3,
  Code2,
  Database,
  ExternalLink,
  FileCode2,
  GitBranch,
  Layers,
  Network,
  RefreshCw,
  Sparkles,
  TriangleAlert,
  Zap,
} from "lucide-react";
import { getOverview } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import {
  cn,
  formatCompact,
  formatDuration,
  formatNumber,
  languageColor,
  percent,
  relativeTime,
  severityStyle,
  statusTone,
  titleCase,
} from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  LoadingState,
  Panel,
  PanelHeader,
  ProgressBar,
  SectionHeading,
  StatTile,
} from "../components/ui";

export function OverviewPage() {
  const { repositoryId, repository, analysis, isAnalyzing } = useRepository();
  const overviewQuery = useQuery({
    queryKey: ["overview", repositoryId],
    queryFn: () => getOverview(repositoryId),
  });

  const overview = overviewQuery.data;
  const stats = analysis?.stats ?? {};
  const languages = overview?.languageDistribution ?? [];
  const maxLanguage = languages[0]?.count ?? 1;
  const tone = statusTone(repository.status);

  return (
    <div className="mx-auto max-w-[1320px] px-5 py-6 lg:px-8">
      <SectionHeading
        eyebrow="Repository overview"
        title={
          <span className="flex flex-wrap items-center gap-2.5">
            {repository.name}
            <Badge tone="outline" dot={tone.dot}>
              {tone.label}
            </Badge>
            {repository.primaryLanguage && (
              <span className="inline-flex items-center gap-1.5 text-xs font-normal text-muted">
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: languageColor(repository.primaryLanguage) }}
                />
                {titleCase(repository.primaryLanguage)}
              </span>
            )}
          </span>
        }
        description={
          repository.description ||
          `Imported ${relativeTime(repository.createdAt)} · ${repository.sourceType === "git" ? "Git" : repository.sourceType === "upload" ? "ZIP archive" : "local path"}`
        }
        actions={
          <>
            <Link to={`/r/${repositoryId}/search`}>
              <Button size="sm" icon={<Braces size={13} />}>
                Search
              </Button>
            </Link>
            <Link to={`/r/${repositoryId}/assistant`}>
              <Button size="sm" variant="primary" icon={<Sparkles size={13} />}>
                Ask CodeAtlas
              </Button>
            </Link>
          </>
        }
      />

      {isAnalyzing && analysis && <AnalysisProgress analysis={analysis} />}
      {analysis?.status === "failed" && (
        <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-danger/25 bg-danger/5 px-4 py-3">
          <TriangleAlert size={15} className="mt-0.5 text-danger" />
          <div className="text-xs">
            <div className="font-medium text-danger">The last analysis failed</div>
            <div className="mt-0.5 text-muted">{analysis.error ?? "Unknown error."}</div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3 xl:grid-cols-6">
        <StatTile
          label="Files"
          value={formatCompact(repository.fileCount)}
          hint={`${formatCompact(repository.directoryCount)} dirs`}
          icon={<FileCode2 size={14} />}
        />
        <StatTile
          label="Symbols"
          value={formatCompact(repository.symbolCount)}
          hint={stats.symbolsByType ? `${Object.keys(stats.symbolsByType).length} kinds` : undefined}
          icon={<Code2 size={14} />}
        />
        <StatTile
          label="Lines"
          value={formatCompact(repository.lineCount)}
          icon={<Braces size={14} />}
        />
        <StatTile
          label="Endpoints"
          value={formatCompact(repository.endpointCount)}
          hint={stats.databaseModels ? `${stats.databaseModels} models` : undefined}
          icon={<Zap size={14} />}
        />
        <StatTile
          label="Dependencies"
          value={formatCompact(repository.dependencyCount)}
          hint={stats.externalModules ? `${stats.externalModules} external` : undefined}
          icon={<Network size={14} />}
        />
        <StatTile
          label="Analysis"
          value={analysis ? formatDuration(analysis.durationMs ?? stats.durationMs) : "—"}
          hint={analysis ? relativeTime(analysis.completedAt ?? analysis.updatedAt) : undefined}
          icon={<Clock3 size={14} />}
        />
      </div>

      {overviewQuery.isLoading && <LoadingState label="Loading repository intelligence…" className="py-12" />}
      {overviewQuery.error && <ErrorState error={overviewQuery.error} className="mt-4" />}

      {overview && (
        <>
          {overview.summary && (
            <div className="mt-4 rounded-xl border border-line bg-gradient-to-r from-surface to-surface/40 px-4 py-3.5">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-accent/25 bg-accent/10">
                  <CircleDot size={12} className="text-accent" />
                </div>
                <div>
                  <div className="text-2xs font-semibold uppercase tracking-[0.12em] text-faint">
                    Repository brief
                  </div>
                  <p className="mt-1 max-w-4xl text-[13px] leading-relaxed text-muted">
                    {overview.summary}
                  </p>
                </div>
              </div>
            </div>
          )}

          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <Panel className="xl:col-span-2">
              <PanelHeader
                title="Languages"
                description={`${languages.length} detected across ${formatNumber(repository.fileCount)} indexed files`}
                icon={<Layers size={14} />}
                actions={
                  <span className="text-2xs text-faint">
                    {stats.languages ? `${Object.keys(stats.languages).length} source languages` : ""}
                  </span>
                }
              />
              <div className="px-4 py-4">
                {languages.length === 0 ? (
                  <EmptyState title="No language data" description="Analysis has not indexed source files yet." />
                ) : (
                  <>
                    <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-raised">
                      {languages.map((language) => (
                        <div
                          key={language.name}
                          style={{
                            width: `${language.percentage}%`,
                            backgroundColor: languageColor(language.name),
                          }}
                          title={`${titleCase(language.name)} · ${language.percentage}%`}
                        />
                      ))}
                    </div>
                    <div className="mt-4 grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
                      {languages.slice(0, 8).map((language) => (
                        <div key={language.name} className="flex items-center gap-2.5">
                          <span
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{ backgroundColor: languageColor(language.name) }}
                          />
                          <span className="w-24 truncate text-xs text-ink">{titleCase(language.name)}</span>
                          <div className="h-1 flex-1 overflow-hidden rounded-full bg-raised">
                            <div
                              className="h-full rounded-full opacity-80"
                              style={{
                                width: `${percent(language.count, maxLanguage)}%`,
                                backgroundColor: languageColor(language.name),
                              }}
                            />
                          </div>
                          <span className="w-14 text-right text-2xs tabular-nums text-faint">
                            {formatNumber(language.count)} · {language.percentage}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </>
                )}
                {repository.frameworks.length > 0 && (
                  <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-line pt-3.5">
                    <span className="mr-1 text-2xs uppercase tracking-wide text-faint">Frameworks</span>
                    {repository.frameworks.map((framework) => (
                      <Badge key={framework} tone="violet">
                        {framework}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            </Panel>

            <Panel>
              <PanelHeader
                title="Dependency health"
                icon={<Network size={14} />}
                description="Resolved internal imports and external modules"
              />
              <div className="grid grid-cols-2 gap-px bg-line">
                <MetricCell label="Internal edges" value={formatNumber(overview.dependencySummary.internalEdges)} />
                <MetricCell label="External modules" value={formatNumber(overview.dependencySummary.externalModules)} />
                <MetricCell
                  label="Cycles"
                  value={formatNumber(overview.dependencySummary.cycles)}
                  tone={overview.dependencySummary.cycles > 0 ? "warning" : undefined}
                />
                <MetricCell label="Endpoints" value={formatNumber(repository.endpointCount)} />
              </div>
              <div className="px-4 py-3">
                <div className="mb-2 text-2xs uppercase tracking-wide text-faint">Most connected files</div>
                {overview.dependencySummary.highestDegree.length === 0 ? (
                  <div className="py-3 text-center text-xs text-faint">No internal dependencies resolved.</div>
                ) : (
                  <div className="space-y-1.5">
                    {overview.dependencySummary.highestDegree.map((item) => (
                      <div key={item.fileId} className="flex items-center gap-2">
                        <GitBranch size={11} className="shrink-0 text-faint" />
                        <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">
                          {item.path ?? item.fileId}
                        </span>
                        <span className="rounded bg-raised px-1.5 py-0.5 text-2xs text-faint">
                          {item.degree}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                <Link
                  to={`/r/${repositoryId}/graph`}
                  className="mt-3 inline-flex items-center gap-1 text-2xs font-medium text-accent hover:text-[#6fe8d2]"
                >
                  Open dependency graph <ArrowRight size={11} />
                </Link>
              </div>
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <Panel className="xl:col-span-2">
              <PanelHeader
                title="Top modules"
                description="Top-level directories ranked by indexed files"
                icon={<Boxes size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/files`} className="text-2xs text-muted hover:text-accent">
                    Browse files
                  </Link>
                }
              />
              {overview.topModules.length === 0 ? (
                <EmptyState title="No modules detected" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-line text-2xs uppercase tracking-wide text-faint">
                        <th className="px-4 py-2 font-medium">Module</th>
                        <th className="px-2 py-2 text-right font-medium">Files</th>
                        <th className="px-2 py-2 text-right font-medium">Symbols</th>
                        <th className="px-2 py-2 text-right font-medium">Lines</th>
                        <th className="px-2 py-2 text-right font-medium">Routes</th>
                        <th className="px-4 py-2 font-medium">Language</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line/70">
                      {overview.topModules.slice(0, 8).map((module) => (
                        <tr key={module.name} className="transition-colors hover:bg-raised/50">
                          <td className="px-4 py-2">
                            <Link
                              to={`/r/${repositoryId}/files?directory=${encodeURIComponent(module.name === "(root)" ? "" : module.name)}`}
                              className="flex items-center gap-1.5 font-medium text-ink hover:text-accent"
                            >
                              <Boxes size={12} className="text-faint" />
                              {module.name}
                            </Link>
                          </td>
                          <td className="px-2 py-2 text-right tabular-nums text-muted">{module.files}</td>
                          <td className="px-2 py-2 text-right tabular-nums text-muted">{module.symbols}</td>
                          <td className="px-2 py-2 text-right tabular-nums text-muted">{formatNumber(module.lines)}</td>
                          <td className="px-2 py-2 text-right tabular-nums text-muted">{module.endpoints}</td>
                          <td className="px-4 py-2">
                            {module.primaryLanguage && (
                              <span className="inline-flex items-center gap-1.5 text-2xs text-faint">
                                <span
                                  className="h-1.5 w-1.5 rounded-full"
                                  style={{ backgroundColor: languageColor(module.primaryLanguage) }}
                                />
                                {titleCase(module.primaryLanguage)}
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel>
              <PanelHeader
                title="Key symbols"
                description="Highest-called functions, classes and methods"
                icon={<Code2 size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/symbols`} className="text-2xs text-muted hover:text-accent">
                    All symbols
                  </Link>
                }
              />
              {overview.importantSymbols.length === 0 ? (
                <EmptyState title="No symbols indexed" />
              ) : (
                <div className="divide-y divide-line/70">
                  {overview.importantSymbols.slice(0, 7).map((symbol) => (
                    <Link
                      key={symbol.id}
                      to={`/r/${repositoryId}/symbols?symbol=${symbol.id}`}
                      className="flex items-center gap-2.5 px-4 py-2 transition-colors hover:bg-raised/60"
                    >
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded border border-line bg-raised text-[9px] font-medium uppercase text-faint">
                        {symbol.symbolType.slice(0, 2)}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-xs font-medium text-ink">{symbol.name}</div>
                        <div className="mono truncate text-2xs text-faint">
                          {symbol.filePath}:{symbol.startLine}
                        </div>
                      </div>
                      <span className="shrink-0 text-2xs text-faint">{symbol.reason}</span>
                    </Link>
                  ))}
                </div>
              )}
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <Panel>
              <PanelHeader
                title="Architecture"
                description="Detected components and layers"
                icon={<Boxes size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/architecture`} className="text-2xs text-muted hover:text-accent">
                    Explore
                  </Link>
                }
              />
              <div className="p-3">
                {overview.architecturePreview.length === 0 ? (
                  <EmptyState title="No components detected" />
                ) : (
                  <div className="space-y-1.5">
                    {overview.architecturePreview.map((component) => (
                      <div
                        key={component.id}
                        className="flex items-center gap-2 rounded-md border border-line bg-canvas/50 px-2.5 py-2"
                      >
                        <span className="h-1.5 w-1.5 rounded-full bg-accent/70" />
                        <span className="min-w-0 flex-1 truncate text-xs text-ink">{component.name}</span>
                        <span className="text-2xs capitalize text-faint">{component.type.replace(/_/g, " ")}</span>
                        <span className="rounded bg-raised px-1.5 py-0.5 text-2xs text-faint">
                          {component.fileCount}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </Panel>

            <Panel>
              <PanelHeader
                title="Findings"
                description="Actionable codebase observations"
                icon={<TriangleAlert size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/insights`} className="text-2xs text-muted hover:text-accent">
                    All insights
                  </Link>
                }
              />
              {overview.findings.length === 0 ? (
                <EmptyState title="No findings" description="Nothing worth flagging in this analysis." />
              ) : (
                <div className="divide-y divide-line/70">
                  {overview.findings.slice(0, 5).map((finding) => {
                    const style = severityStyle(finding.severity);
                    return (
                      <Link
                        key={finding.id}
                        to={`/r/${repositoryId}/insights?finding=${finding.id}`}
                        className="flex items-start gap-2.5 px-4 py-2.5 transition-colors hover:bg-raised/60"
                      >
                        <span className={cn("mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full", style.dot)} />
                        <div className="min-w-0">
                          <div className="truncate text-xs text-ink">{finding.title}</div>
                          <div className="mt-0.5 truncate text-2xs text-faint">
                            {finding.filePath ?? titleCase(finding.type)}
                            {finding.line ? `:${finding.line}` : ""}
                          </div>
                        </div>
                      </Link>
                    );
                  })}
                </div>
              )}
            </Panel>

            <Panel>
              <PanelHeader
                title="Largest files"
                description="Candidates for deeper review"
                icon={<FileCode2 size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/files`} className="text-2xs text-muted hover:text-accent">
                    Files
                  </Link>
                }
              />
              {overview.recentFiles.length === 0 ? (
                <EmptyState title="No files indexed" />
              ) : (
                <div className="divide-y divide-line/70">
                  {overview.recentFiles.slice(0, 6).map((file) => (
                    <Link
                      key={file.id}
                      to={`/r/${repositoryId}/files?file=${file.id}`}
                      className="flex items-center gap-2 px-4 py-2 transition-colors hover:bg-raised/60"
                    >
                      <span
                        className="h-1.5 w-1.5 shrink-0 rounded-full"
                        style={{ backgroundColor: languageColor(file.language) }}
                      />
                      <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">{file.path}</span>
                      <span className="shrink-0 text-2xs tabular-nums text-faint">
                        {formatNumber(file.lineCount)} lines
                      </span>
                    </Link>
                  ))}
                </div>
              )}
            </Panel>
          </div>

          {overview.endpointSummary.length > 0 && (
            <Panel className="mt-4">
              <PanelHeader
                title="API surface"
                description="HTTP routes detected by framework-aware parsers"
                icon={<Zap size={14} />}
                actions={
                  <Link to={`/r/${repositoryId}/api`} className="text-2xs text-muted hover:text-accent">
                    Explore endpoints
                  </Link>
                }
              />
              <div className="flex flex-wrap items-center gap-2 px-4 py-3">
                {overview.endpointSummary.map((item) => (
                  <span
                    key={item.name}
                    className="inline-flex items-center gap-2 rounded-md border border-line bg-canvas px-2.5 py-1.5"
                  >
                    <MethodBadge method={item.name} />
                    <span className="text-2xs text-faint">{item.count} routes</span>
                  </span>
                ))}
                <span className="ml-auto inline-flex items-center gap-1.5 text-2xs text-faint">
                  <Database size={11} />
                  {stats.databaseModels ?? 0} ORM models detected
                </span>
              </div>
            </Panel>
          )}
        </>
      )}
    </div>
  );
}

function MetricCell({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "warning";
}) {
  return (
    <div className="bg-surface px-4 py-3">
      <div className="text-2xs uppercase tracking-wide text-faint">{label}</div>
      <div className={cn("mt-1 text-lg font-semibold tabular-nums", tone === "warning" ? "text-warning" : "text-ink")}>
        {value}
      </div>
    </div>
  );
}

export function MethodBadge({ method, className }: { method: string; className?: string }) {
  const colors: Record<string, string> = {
    GET: "border-success/30 bg-success/10 text-success",
    POST: "border-accent/30 bg-accent/10 text-accent",
    PUT: "border-warning/30 bg-warning/10 text-warning",
    PATCH: "border-warning/30 bg-warning/10 text-warning",
    DELETE: "border-danger/30 bg-danger/10 text-danger",
    OPTIONS: "border-violet/30 bg-violet/10 text-violet",
    HEAD: "border-line-strong bg-raised text-muted",
  };
  return (
    <span
      className={cn(
        "mono inline-flex min-w-[44px] items-center justify-center rounded border px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide",
        colors[method?.toUpperCase()] ?? colors.HEAD,
        className,
      )}
    >
      {method}
    </span>
  );
}

function AnalysisProgress({ analysis }: { analysis: { stage: string; progress: number; stageProgress: Record<string, { status: string; progress: number }> } }) {
  const stages = ["scan", "parse", "resolve", "detect", "graph", "insights", "finalize"];
  const currentIndex = stages.findIndex((stage) => analysis.stage?.includes(stage));
  return (
    <div className="mb-4 rounded-xl border border-accent/20 bg-accent/[0.03] px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-medium text-accent">
          <RefreshCw size={13} className="animate-spin" />
          Analysis in progress · {titleCase(analysis.stage)}
        </div>
        <span className="text-2xs text-faint">{analysis.progress}% complete</span>
      </div>
      <ProgressBar value={analysis.progress} className="mt-2.5" />
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
        {stages.map((stage, index) => (
          <span
            key={stage}
            className={cn(
              "text-2xs capitalize",
              index < Math.max(0, currentIndex) ? "text-muted" : index === currentIndex ? "text-accent" : "text-faint/50",
            )}
          >
            {stage}
          </span>
        ))}
      </div>
    </div>
  );
}
