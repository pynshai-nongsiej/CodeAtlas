import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Boxes,
  ChevronDown,
  ChevronRight,
  CircleDot,
  Compass,
  FileCode2,
  Layers,
  Lightbulb,
  ListTree,
  Network,
  ShieldQuestion,
  Sparkles,
} from "lucide-react";
import { getArchitecture } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { GraphCanvas } from "../components/GraphCanvas";
import type { ArchitectureComponent, GraphEdge, GraphNode } from "../lib/types";
import { cn, formatNumber, titleCase } from "../lib/utils";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  Panel,
  PanelHeader,
  SectionHeading,
  Segmented,
} from "../components/ui";

export function ArchitecturePage() {
  const { repositoryId, repository } = useRepository();
  const [view, setView] = useState<"components" | "map">("components");
  const architectureQuery = useQuery({
    queryKey: ["architecture", repositoryId],
    queryFn: () => getArchitecture(repositoryId),
  });
  const architecture = architectureQuery.data;

  const layers = useMemo(() => {
    const grouped = new Map<string, ArchitectureComponent[]>();
    (architecture?.components ?? []).forEach((component) => {
      const list = grouped.get(component.layer) ?? [];
      list.push(component);
      grouped.set(component.layer, list);
    });
    return [...grouped.entries()].sort((a, b) => b[1].length - a[1].length);
  }, [architecture]);

  const graphNodes: GraphNode[] = useMemo(
    () =>
      (architecture?.components ?? []).map((component) => ({
        id: component.id,
        label: component.name,
        type: "component",
        language: null,
        path: null,
        fileId: null,
        symbolId: null,
        degree: component.fileCount,
        metadata: { layer: component.layer, type: component.componentType },
      })),
    [architecture],
  );

  const graphEdges: GraphEdge[] = useMemo(
    () =>
      (architecture?.edges ?? []).map((edge, index) => ({
        id: `arch-${index}`,
        source: edge.source,
        target: edge.target,
        type: "import",
        confidence: "inferred",
        weight: edge.weight,
        label: `${edge.weight}`,
      })),
    [architecture],
  );

  return (
    <div className="mx-auto max-w-[1320px] px-5 py-6 lg:px-8">
      <SectionHeading
        eyebrow="Architecture"
        title="System shape & boundaries"
        description="Components are grouped from path conventions and dependency evidence. Inferred classifications are labeled."
        actions={
          architecture && (
            <Segmented
              value={view}
              onChange={setView}
              options={[
                { value: "components", label: "Components" },
                { value: "map", label: "Relationship map" },
              ]}
            />
          )
        }
      />

      {architectureQuery.isLoading && <LoadingState label="Classifying components…" />}
      {architectureQuery.error && <ErrorState error={architectureQuery.error} />}

      {architecture && (
        <>
          <Panel className="overflow-hidden">
            <div className="grid-bg relative border-b border-line px-5 py-4">
              <div className="pointer-events-none absolute -right-10 -top-16 h-40 w-40 rounded-full bg-violet/10 blur-3xl" />
              <div className="relative flex flex-wrap items-start justify-between gap-4">
                <div className="max-w-3xl">
                  <div className="flex items-center gap-2 text-2xs uppercase tracking-[0.12em] text-accent">
                    <Compass size={12} /> Architecture brief
                  </div>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{architecture.summary}</p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {architecture.detectedPatterns.map((pattern) => (
                      <Badge key={pattern} tone="violet">
                        {pattern}
                      </Badge>
                    ))}
                    {architecture.detectedPatterns.length === 0 && (
                      <span className="text-2xs text-faint">No named patterns detected.</span>
                    )}
                  </div>
                </div>
                <div className="flex gap-2">
                  <MiniStat label="Components" value={architecture.components.length} />
                  <MiniStat label="Layers" value={layers.length} />
                  <MiniStat
                    label="Entry points"
                    value={architecture.entryPoints.length}
                  />
                </div>
              </div>
            </div>
            <div className="grid gap-px bg-line sm:grid-cols-3">
              <InfoCell
                icon={<Boxes size={13} />}
                label="Repository"
                value={`${repository.name} · ${repository.primaryLanguage ? titleCase(repository.primaryLanguage) : "mixed"}`}
              />
              <InfoCell
                icon={<ListTree size={13} />}
                label="Files in components"
                value={`${formatNumber(
                  architecture.components.reduce((sum, component) => sum + component.fileCount, 0),
                )} of ${formatNumber(repository.fileCount)}`}
              />
              <InfoCell
                icon={<Network size={13} />}
                label="Component edges"
                value={formatNumber(architecture.edges.length)}
              />
            </div>
          </Panel>

          {view === "map" ? (
            <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_300px]">
              <GraphCanvas nodes={graphNodes} edges={graphEdges} height="calc(100vh - 440px)" />
              <div className="space-y-4">
                <Panel>
                  <PanelHeader title="Layer legend" icon={<Layers size={14} />} />
                  <div className="space-y-1 p-3">
                    {layers.map(([layer, components]) => (
                      <div key={layer} className="flex items-center justify-between rounded px-2 py-1.5 text-xs">
                        <span className="flex items-center gap-2 text-muted">
                          <span className="h-1.5 w-1.5 rounded-full bg-accent/70" />
                          {titleCase(layer)}
                        </span>
                        <span className="text-2xs text-faint">{components.length}</span>
                      </div>
                    ))}
                  </div>
                </Panel>
                <Panel>
                  <PanelHeader title="Strongest links" icon={<Network size={14} />} />
                  <div className="space-y-1 p-3">
                    {architecture.edges
                      .slice()
                      .sort((a, b) => b.weight - a.weight)
                      .slice(0, 8)
                      .map((edge, index) => {
                        const source = architecture.components.find((component) => component.id === edge.source);
                        const target = architecture.components.find((component) => component.id === edge.target);
                        return (
                          <div key={index} className="flex items-center gap-1.5 rounded px-1 py-1 text-2xs">
                            <span className="min-w-0 flex-1 truncate text-muted">{source?.name ?? edge.source}</span>
                            <ArrowRight size={10} className="shrink-0 text-faint" />
                            <span className="min-w-0 flex-1 truncate text-muted">{target?.name ?? edge.target}</span>
                            <span className="shrink-0 text-faint">{edge.weight}</span>
                          </div>
                        );
                      })}
                  </div>
                </Panel>
              </div>
            </div>
          ) : (
            <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_320px]">
              <div className="space-y-3">
                {layers.length === 0 && (
                  <EmptyState title="No architecture components" description="No layer conventions were detected in this repository." />
                )}
                {layers.map(([layer, components]) => (
                  <Panel key={layer}>
                    <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <Layers size={13} className="text-accent" />
                        <span className="text-xs font-semibold uppercase tracking-wide text-ink">
                          {titleCase(layer)}
                        </span>
                        <span className="rounded bg-raised px-1.5 py-0.5 text-2xs text-faint">{components.length}</span>
                      </div>
                      <span className="text-2xs text-faint">
                        {formatNumber(components.reduce((sum, component) => sum + component.fileCount, 0))} files
                      </span>
                    </div>
                    <div className="grid gap-px bg-line md:grid-cols-2">
                      {components.map((component) => (
                        <ComponentCard key={component.id} component={component} repositoryId={repositoryId} />
                      ))}
                    </div>
                  </Panel>
                ))}
              </div>

              <div className="space-y-4">
                <Panel>
                  <PanelHeader title="Entry points" description="Likely executable or route roots" icon={<Sparkles size={14} />} />
                  {architecture.entryPoints.length === 0 ? (
                    <div className="px-4 py-6 text-center text-2xs text-faint">No entry points detected.</div>
                  ) : (
                    <div className="divide-y divide-line/70">
                      {architecture.entryPoints.map((entry) => (
                        <Link
                          key={`${entry.fileId}-${entry.type}`}
                          to={`/r/${repositoryId}/files?file=${entry.fileId}`}
                          className="flex items-start gap-2 px-4 py-2.5 transition-colors hover:bg-raised/50"
                        >
                          <CircleDot size={11} className="mt-1 shrink-0 text-accent" />
                          <div className="min-w-0">
                            <div className="mono truncate text-2xs text-ink">{entry.path}</div>
                            <div className="mt-0.5 text-2xs text-faint">
                              {titleCase(entry.type)} · {entry.reason}
                            </div>
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </Panel>

                <Panel>
                  <PanelHeader title="Relationships" description="Aggregated inter-component imports" icon={<Network size={14} />} />
                  {architecture.edges.length === 0 ? (
                    <div className="px-4 py-6 text-center text-2xs text-faint">No edges between components.</div>
                  ) : (
                    <div className="divide-y divide-line/70">
                      {architecture.edges
                        .slice()
                        .sort((a, b) => b.weight - a.weight)
                        .slice(0, 12)
                        .map((edge, index) => {
                          const source = architecture.components.find((component) => component.id === edge.source);
                          const target = architecture.components.find((component) => component.id === edge.target);
                          return (
                            <div key={index} className="flex items-center gap-1.5 px-4 py-2 text-2xs">
                              <span className="min-w-0 flex-1 truncate text-muted">{source?.name ?? edge.source}</span>
                              <ArrowRight size={10} className="shrink-0 text-faint" />
                              <span className="min-w-0 flex-1 truncate text-muted">{target?.name ?? edge.target}</span>
                              <span className="shrink-0 rounded bg-raised px-1 py-0.5 text-faint">{edge.weight}</span>
                            </div>
                          );
                        })}
                    </div>
                  )}
                </Panel>

                {architecture.confidenceNotes.length > 0 && (
                  <Panel>
                    <PanelHeader title="Confidence notes" icon={<ShieldQuestion size={14} />} />
                    <ul className="space-y-2 px-4 py-3">
                      {architecture.confidenceNotes.map((note, index) => (
                        <li key={index} className="flex items-start gap-2 text-2xs leading-relaxed text-muted">
                          <Lightbulb size={11} className="mt-0.5 shrink-0 text-warning" />
                          {note}
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-line bg-surface/80 px-3 py-2 text-center">
      <div className="text-base font-semibold text-ink">{value}</div>
      <div className="text-2xs text-faint">{label}</div>
    </div>
  );
}

function InfoCell({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2.5 bg-surface px-4 py-2.5">
      <span className="text-faint">{icon}</span>
      <div>
        <div className="text-2xs uppercase tracking-wide text-faint">{label}</div>
        <div className="mt-0.5 text-xs text-muted">{value}</div>
      </div>
    </div>
  );
}

function ComponentCard({
  component,
  repositoryId,
}: {
  component: ArchitectureComponent;
  repositoryId: string;
}) {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? component.files : component.files.slice(0, 4);

  return (
    <div className="bg-surface p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded border border-line bg-raised text-2xs font-semibold text-accent">
            {component.name.slice(0, 2).toUpperCase()}
          </span>
          <div className="min-w-0">
            <div className="truncate text-xs font-medium text-ink">{component.name}</div>
            <div className="text-2xs text-faint">
              {titleCase(component.componentType.replace(/_/g, " "))} · {component.fileCount} files ·{" "}
              {component.symbolCount} symbols
            </div>
          </div>
        </div>
        <Badge tone={component.confidence === "confirmed" ? "accent" : "warning"}>
          {component.confidence}
        </Badge>
      </div>
      {component.description && (
        <p className="mt-2 line-clamp-2 text-2xs leading-relaxed text-muted">{component.description}</p>
      )}
      <div className="mt-2.5 space-y-0.5">
        {shown.map((file) => (
          <Link
            key={file.id}
            to={`/r/${repositoryId}/files?file=${file.id}`}
            className="mono flex items-center gap-1.5 truncate rounded px-1 py-0.5 text-2xs text-faint transition-colors hover:bg-raised hover:text-muted"
          >
            <FileCode2 size={10} className="shrink-0" />
            {file.path}
          </Link>
        ))}
      </div>
      {component.files.length > 4 && (
        <button
          onClick={() => setExpanded((value) => !value)}
          className="mt-1.5 inline-flex items-center gap-1 text-2xs text-accent hover:underline"
        >
          {expanded ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
          {expanded ? "Show less" : `Show ${component.files.length - 4} more`}
        </button>
      )}
    </div>
  );
}
