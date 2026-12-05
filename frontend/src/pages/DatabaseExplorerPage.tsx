import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Database,
  FileCode2,
  KeyRound,
  Link2,
  Network,
  Table2,
  X,
} from "lucide-react";
import { getDatabaseSchema } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { cn, formatNumber, titleCase } from "../lib/utils";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  Panel,
  PanelHeader,
  SectionHeading,
} from "../components/ui";

export function DatabaseExplorerPage() {
  const { repositoryId } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedId = searchParams.get("model");
  const schemaQuery = useQuery({
    queryKey: ["database", repositoryId],
    queryFn: () => getDatabaseSchema(repositoryId),
  });

  const schema = schemaQuery.data;
  const models = schema?.models ?? [];
  const selected = useMemo(
    () => models.find((model) => model.id === selectedId) ?? models[0] ?? null,
    [models, selectedId],
  );

  const modelById = useMemo(
    () => new Map(models.map((model) => [model.id, model])),
    [models],
  );

  const selectModel = (id: string) => {
    const next = new URLSearchParams(searchParams);
    next.set("model", id);
    setSearchParams(next, { replace: true });
  };

  const relatedRelationships = useMemo(
    () =>
      (schema?.relationships ?? []).filter(
        (relationship) =>
          !selected ||
          relationship.sourceModelId === selected.id ||
          relationship.targetModelId === selected.id,
      ),
    [schema, selected],
  );

  return (
    <div className="mx-auto max-w-[1320px] px-5 py-6 lg:px-8">
      <SectionHeading
        eyebrow="Data model"
        title="Database entities"
        description="ORM models and table definitions detected from source, including fields, keys and relationships."
        actions={
          schema && (
            <div className="flex items-center gap-1.5">
              {schema.orms.map((orm) => (
                <Badge key={orm.name} tone="violet">
                  {orm.name} · {orm.count}
                </Badge>
              ))}
              <Badge tone="outline">{formatNumber(models.length)} models</Badge>
            </div>
          )
        }
      />

      {schemaQuery.isLoading && <LoadingState label="Loading data model…" />}
      {schemaQuery.error && <ErrorState error={schemaQuery.error} />}

      {schema && models.length === 0 && (
        <EmptyState
          icon={<Database size={20} />}
          title="No database models detected"
          description="No supported ORM declarations were found. Raw SQL schemas and dynamically defined models are not currently detected."
        />
      )}

      {schema && models.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[260px_1fr] xl:grid-cols-[280px_1fr_320px]">
          <Panel className="h-fit overflow-hidden">
            <div className="border-b border-line px-3 py-2 text-2xs uppercase tracking-wide text-faint">
              Models · {models.length}
            </div>
            <div className="max-h-[calc(100vh-260px)] overflow-y-auto p-1.5">
              {models.map((model) => (
                <button
                  key={model.id}
                  onClick={() => selectModel(model.id)}
                  className={cn(
                    "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors",
                    selected?.id === model.id ? "bg-accent/[0.08] text-ink" : "text-muted hover:bg-raised",
                  )}
                >
                  <Table2
                    size={12}
                    className={selected?.id === model.id ? "text-accent" : "text-faint"}
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs">{model.name}</span>
                    <span className="mono block truncate text-2xs text-faint">{model.tableName ?? "—"}</span>
                  </span>
                  <span className="text-2xs text-faint">{model.fields.length}</span>
                </button>
              ))}
            </div>
          </Panel>

          {selected ? (
            <Panel className="min-w-0 overflow-hidden">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line px-4 py-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Table2 size={14} className="text-accent" />
                    <h2 className="text-sm font-semibold text-ink">{selected.name}</h2>
                    <Badge tone={selected.confidence === "confirmed" ? "accent" : "warning"}>
                      {selected.orm}
                    </Badge>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-2xs text-faint">
                    <span className="mono">{selected.tableName ?? "unknown table"}</span>
                    <span>·</span>
                    <span>{selected.fields.length} fields</span>
                    <span>·</span>
                    <span>{selected.relationships.length} relationships</span>
                    <span>·</span>
                    <Link
                      to={`/r/${repositoryId}/files?file=${selected.fileId}`}
                      className="inline-flex items-center gap-1 text-muted hover:text-accent"
                    >
                      <FileCode2 size={10} /> {selected.filePath}:{selected.line}
                    </Link>
                  </div>
                </div>
                {selectedId && (
                  <button
                    onClick={() => {
                      const next = new URLSearchParams(searchParams);
                      next.delete("model");
                      setSearchParams(next, { replace: true });
                    }}
                    className="text-faint hover:text-ink"
                  >
                    <X size={14} />
                  </button>
                )}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-line bg-surface text-2xs uppercase tracking-wide text-faint">
                      <th className="px-3 py-2 font-medium">Field</th>
                      <th className="px-3 py-2 font-medium">Type</th>
                      <th className="px-3 py-2 font-medium">Key</th>
                      <th className="px-3 py-2 font-medium">Nullable</th>
                      <th className="px-3 py-2 font-medium">Default</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/70">
                    {selected.fields.map((field) => (
                      <tr key={field.name} className="transition-colors hover:bg-raised/40">
                        <td className="px-3 py-2">
                          <div className="flex items-center gap-1.5">
                            {field.primary_key ? (
                              <KeyRound size={11} className="text-warning" />
                            ) : field.foreign_key ? (
                              <Link2 size={11} className="text-violet" />
                            ) : (
                              <span className="w-[11px]" />
                            )}
                            <span className="mono text-[12px] text-ink">{field.name}</span>
                          </div>
                        </td>
                        <td className="px-3 py-2">
                          <span className="mono text-2xs text-muted">{field.type ?? "—"}</span>
                        </td>
                        <td className="px-3 py-2">
                          <div className="flex gap-1">
                            {field.primary_key && <Badge tone="warning">PK</Badge>}
                            {field.foreign_key && (
                              <Badge tone="violet">FK → {field.foreign_key.split(".")[0]}</Badge>
                            )}
                            {!field.primary_key && !field.foreign_key && <span className="text-2xs text-faint">—</span>}
                          </div>
                        </td>
                        <td className="px-3 py-2 text-2xs text-muted">
                          {field.nullable === null ? "—" : field.nullable ? "yes" : "no"}
                        </td>
                        <td className="max-w-[180px] px-3 py-2">
                          <span className="mono block truncate text-2xs text-faint">{field.default ?? "—"}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {selected.relationships.length > 0 && (
                <div className="border-t border-line px-4 py-3">
                  <div className="mb-2 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-faint">
                    <Network size={11} /> Relationships
                  </div>
                  <div className="space-y-1">
                    {selected.relationships.map((relationship, index) => (
                      <div
                        key={index}
                        className="flex flex-wrap items-center gap-2 rounded border border-line bg-canvas px-2.5 py-1.5 text-2xs"
                      >
                        <Badge tone="violet">{titleCase(relationship.type)}</Badge>
                        <span className="mono text-muted">{relationship.fieldName ?? "implicit"}</span>
                        <ArrowRight size={10} className="text-faint" />
                        {relationship.targetModelId && modelById.get(relationship.targetModelId) ? (
                          <button
                            onClick={() => selectModel(relationship.targetModelId!)}
                            className="font-medium text-accent hover:underline"
                          >
                            {modelById.get(relationship.targetModelId)?.name}
                          </button>
                        ) : (
                          <span className="text-muted">{relationship.targetName ?? "unknown target"}</span>
                        )}
                        <span className="ml-auto text-faint">{relationship.confidence}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Panel>
          ) : null}

          <div className="space-y-4 lg:col-span-2 xl:col-span-1">
            <Panel>
              <PanelHeader
                title="Relationships"
                description="Associations and foreign keys"
                icon={<Network size={14} />}
                actions={<span className="text-2xs text-faint">{schema.relationships.length}</span>}
              />
              {schema.relationships.length === 0 ? (
                <div className="px-4 py-6 text-center text-2xs text-faint">No relationships detected.</div>
              ) : (
                <div className="max-h-[420px] divide-y divide-line/70 overflow-y-auto">
                  {(relatedRelationships.length > 0 ? relatedRelationships : schema.relationships).map((relationship) => {
                    const source = modelById.get(relationship.sourceModelId);
                    const target = relationship.targetModelId
                      ? modelById.get(relationship.targetModelId)
                      : null;
                    return (
                      <div key={relationship.id} className="px-3.5 py-2 text-2xs">
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => selectModel(relationship.sourceModelId)}
                            className="truncate font-medium text-ink hover:text-accent"
                          >
                            {source?.name ?? "unknown"}
                          </button>
                          <ArrowRight size={10} className="shrink-0 text-faint" />
                          {target ? (
                            <button
                              onClick={() => selectModel(target.id)}
                              className="truncate font-medium text-ink hover:text-accent"
                            >
                              {target.name}
                            </button>
                          ) : (
                            <span className="truncate text-muted">{relationship.targetName ?? "—"}</span>
                          )}
                        </div>
                        <div className="mt-0.5 flex items-center justify-between text-faint">
                          <span>{titleCase(relationship.relationshipType)}</span>
                          <span className="mono">{relationship.fieldName ?? "implicit"}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Panel>

            {schema.notes.length > 0 && (
              <Panel>
                <PanelHeader title="Detection notes" icon={<Database size={14} />} />
                <ul className="space-y-2 px-4 py-3">
                  {schema.notes.map((note, index) => (
                    <li key={index} className="flex items-start gap-2 text-2xs leading-relaxed text-faint">
                      <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-faint" />
                      {note}
                    </li>
                  ))}
                </ul>
              </Panel>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
