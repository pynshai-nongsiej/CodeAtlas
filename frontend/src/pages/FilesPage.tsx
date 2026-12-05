import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Braces,
  ChevronRight,
  Code2,
  FileCode2,
  FileText,
  GitBranch,
  Info,
  Lock,
  Network,
  Search,
  Terminal,
  TriangleAlert,
  X,
} from "lucide-react";
import { getFile, getFileContent, getFileTree } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { FileExplorer, filterTree } from "../components/FileExplorer";
import { CodeView } from "../components/CodeView";
import {
  cn,
  formatBytes,
  formatNumber,
  languageColor,
  relativeTime,
  titleCase,
} from "../lib/utils";
import {
  Badge,
  CopyButton,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Panel,
  Segmented,
  Spinner,
} from "../components/ui";

type DetailTab = "symbols" | "imports" | "meta";

export function FilesPage() {
  const { repositoryId, repository } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFileId = searchParams.get("file");
  const targetLine = Number(searchParams.get("line") ?? 0) || 0;
  const directoryFilter = searchParams.get("directory") ?? "";
  const [filter, setFilter] = useState("");
  const [tab, setTab] = useState<DetailTab>("symbols");

  const treeQuery = useQuery({
    queryKey: ["file-tree", repositoryId],
    queryFn: () => getFileTree(repositoryId),
  });

  const filteredTree = useMemo(
    () => (treeQuery.data ? filterTree(treeQuery.data.nodes, filter) : []),
    [treeQuery.data, filter],
  );

  const fileQuery = useQuery({
    queryKey: ["file", repositoryId, selectedFileId],
    queryFn: () => getFile(repositoryId, selectedFileId!),
    enabled: Boolean(selectedFileId),
  });

  const contentQuery = useQuery({
    queryKey: ["file-content", repositoryId, selectedFileId],
    queryFn: () => getFileContent(repositoryId, selectedFileId!),
    enabled: Boolean(selectedFileId),
  });

  const selectFile = (fileId: string) => {
    const next = new URLSearchParams(searchParams);
    next.set("file", fileId);
    next.delete("directory");
    setSearchParams(next, { replace: true });
    setTab("symbols");
  };

  const clearFile = () => {
    const next = new URLSearchParams(searchParams);
    next.delete("file");
    setSearchParams(next, { replace: true });
  };

  const file = fileQuery.data;
  const content = contentQuery.data;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-3 lg:px-6">
        <div>
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <FileCode2 size={15} className="text-accent" />
            Files
            <span className="rounded-full border border-line bg-raised px-1.5 py-0.5 text-2xs font-normal text-faint">
              {formatNumber(repository.fileCount)}
            </span>
          </div>
          <div className="mt-0.5 text-2xs text-faint">
            Sources copied into the workspace. Binary and secret-like files are excluded from parsing.
          </div>
        </div>
        {directoryFilter && (
          <Badge tone="accent">
            dir: {directoryFilter || "root"}
            <button onClick={() => {
              const next = new URLSearchParams(searchParams);
              next.delete("directory");
              setSearchParams(next, { replace: true });
            }}>
              <X size={10} />
            </button>
          </Badge>
        )}
      </div>

      <div className="flex min-h-0 flex-1">
        <aside className="flex w-[286px] shrink-0 flex-col border-r border-line bg-[#0a0c0f]">
          <div className="border-b border-line p-2.5">
            <div className="relative">
              <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
              <Input
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                placeholder="Filter files…"
                className="h-8 pl-8 text-xs"
              />
            </div>
            <div className="mt-2 flex gap-1 overflow-x-auto pb-0.5">
              {Object.entries(repository.languages ?? {})
                .sort((a, b) => b[1] - a[1])
                .slice(0, 4)
                .map(([language, count]) => (
                  <span
                    key={language}
                    className="inline-flex shrink-0 items-center gap-1 rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-faint"
                  >
                    <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: languageColor(language) }} />
                    {language} · {count}
                  </span>
                ))}
            </div>
          </div>
          <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-1.5 py-1">
            {treeQuery.isLoading && <LoadingState label="Building tree…" className="py-10" />}
            {treeQuery.error && <ErrorState error={treeQuery.error} className="m-2" />}
            {treeQuery.data && (
              <FileExplorer
                nodes={filteredTree}
                selectedFileId={selectedFileId}
                onSelect={(node) => node.fileId && selectFile(node.fileId)}
                emptyLabel={filter ? "No files match the filter." : "No source files indexed."}
              />
            )}
          </div>
          <div className="border-t border-line px-3 py-2 text-2xs text-faint">
            {treeQuery.data
              ? `${formatNumber(treeQuery.data.totalFiles)} files · ${formatNumber(treeQuery.data.totalDirectories)} directories`
              : "—"}
          </div>
        </aside>

        <section className="min-w-0 flex-1 overflow-y-auto">
          {!selectedFileId && (
            <div className="flex h-full items-center justify-center p-8">
              <div className="max-w-md text-center">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-line-strong bg-surface text-faint">
                  <Terminal size={20} />
                </div>
                <h2 className="mt-3 text-sm font-semibold text-ink">Select a file to inspect</h2>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  Browse the tree to read highlighted source, extracted symbols, imports and reverse
                  dependencies. File contents are served from the copied repository, never executed.
                </p>
                {repository.importMetadata && typeof repository.importMetadata === "object" && (
                  <div className="mt-4 inline-flex items-center gap-2 rounded-md border border-line bg-surface px-3 py-2 text-2xs text-faint">
                    <Info size={11} /> Analysis {relativeTime(repository.lastAnalyzedAt)}
                  </div>
                )}
              </div>
            </div>
          )}

          {selectedFileId && (
            <div className="p-4 lg:p-5">
              <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="mono truncate text-[13px] font-medium text-ink">
                      {file?.path ?? content?.path ?? "Loading file…"}
                    </h1>
                    {file && (
                      <>
                        <Badge tone="outline">
                          <span
                            className="h-1.5 w-1.5 rounded-full"
                            style={{ backgroundColor: languageColor(file.language) }}
                          />
                          {titleCase(file.language ?? file.extension)}
                        </Badge>
                        <Badge tone={file.parseStatus === "parsed" ? "neutral" : "warning"}>
                          {file.parseStatus}
                        </Badge>
                      </>
                    )}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-2xs text-faint">
                    {file && (
                      <>
                        <span>{formatNumber(file.lineCount)} lines</span>
                        <span>{formatBytes(file.sizeBytes)}</span>
                        <span className="mono text-faint/80">{file.directory || "/"}</span>
                      </>
                    )}
                    {(file?.path ?? content?.path) && (
                      <CopyButton value={file?.path ?? content?.path ?? ""} label="Copy path" />
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  {file && (
                    <>
                      <Link
                        to={`/r/${repositoryId}/impact?file=${file.id}`}
                        className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
                      >
                        <Network size={11} /> Impact
                      </Link>
                      <button
                        onClick={clearFile}
                        className="inline-flex h-7 w-7 items-center justify-center rounded-md text-faint hover:bg-raised hover:text-ink"
                        title="Close file"
                      >
                        <X size={14} />
                      </button>
                    </>
                  )}
                </div>
              </div>

              {contentQuery.isLoading && (
                <div className="flex items-center justify-center gap-2 rounded-lg border border-line bg-surface py-16 text-xs text-muted">
                  <Spinner /> Loading source…
                </div>
              )}
              {contentQuery.error && (
                <ErrorState error={contentQuery.error} />
              )}
              {content && (
                <>
                  {content.isBinary ? (
                    <EmptyState
                      icon={<FileText size={20} />}
                      title="Binary file"
                      description="CodeAtlas does not render binary content. This file is listed for completeness but excluded from parsing."
                    />
                  ) : content.content.trim().length === 0 ? (
                    <EmptyState
                      icon={<FileText size={20} />}
                      title="Empty file"
                      description="This file contains no readable content."
                    />
                  ) : (
                    <CodeView
                      code={content.content}
                      language={content.language}
                      path={content.path}
                      lineCount={content.lineCount}
                      maxHeight="calc(100vh - 330px)"
                      className="min-h-[320px]"
                      highlight={
                        targetLine
                          ? { start: Math.max(1, targetLine - 2), end: targetLine + 2 }
                          : null
                      }
                    />
                  )}
                  {content.truncated && (
                    <div className="mt-2 flex items-center gap-2 rounded-md border border-warning/25 bg-warning/5 px-2.5 py-1.5 text-2xs text-warning">
                      <TriangleAlert size={11} /> Content is truncated for display. Parsing also
                      skipped files above the configured size limit.
                    </div>
                  )}
                </>
              )}

              {file && (
                <div className="mt-4">
                  <div className="mb-2.5 flex items-center justify-between gap-2">
                    <Segmented
                      value={tab}
                      onChange={setTab}
                      options={[
                        { value: "symbols", label: `Symbols · ${file.symbols.length}` },
                        { value: "imports", label: `Imports · ${file.imports.length}` },
                        { value: "meta", label: "Details" },
                      ]}
                    />
                    <span className="text-2xs text-faint">
                      {file.importedBy.length} importer{file.importedBy.length === 1 ? "" : "s"} ·{" "}
                      {file.endpointCount} endpoint{file.endpointCount === 1 ? "" : "s"}
                    </span>
                  </div>

                  {tab === "symbols" && <SymbolList file={file} repositoryId={repositoryId} />}
                  {tab === "imports" && <ImportList file={file} repositoryId={repositoryId} />}
                  {tab === "meta" && <FileMeta file={file} />}
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

type FileDetail = Awaited<ReturnType<typeof getFile>>;

function SymbolList({ file, repositoryId }: { file: FileDetail; repositoryId: string }) {
  if (file.symbols.length === 0) {
    return (
      <EmptyState
        icon={<Code2 size={18} />}
        title="No symbols extracted"
        description="This file may be configuration, markup or an unsupported language."
        className="py-8"
      />
    );
  }
  return (
    <div className="overflow-hidden rounded-lg border border-line">
      <table className="w-full text-left text-xs">
        <thead>
          <tr className="border-b border-line bg-surface text-2xs uppercase tracking-wide text-faint">
            <th className="px-3 py-2 font-medium">Symbol</th>
            <th className="px-3 py-2 font-medium">Kind</th>
            <th className="px-3 py-2 text-right font-medium">Lines</th>
            <th className="px-3 py-2" />
          </tr>
        </thead>
        <tbody className="divide-y divide-line/70 bg-surface/40">
          {file.symbols.map((symbol) => (
            <tr key={symbol.id} className="transition-colors hover:bg-raised/60">
              <td className="px-3 py-2">
                <div className="mono text-[12px] text-ink">{symbol.name}</div>
                <div className="mono truncate text-2xs text-faint">{symbol.qualifiedName}</div>
              </td>
              <td className="px-3 py-2">
                <span className="rounded border border-line bg-raised px-1.5 py-0.5 text-2xs capitalize text-muted">
                  {symbol.symbolType}
                </span>
              </td>
              <td className="px-3 py-2 text-right tabular-nums text-2xs text-muted">
                {symbol.startLine}–{symbol.endLine}
              </td>
              <td className="px-3 py-2 text-right">
                <Link
                  to={`/r/${repositoryId}/symbols?symbol=${symbol.id}`}
                  className="inline-flex items-center gap-1 text-2xs text-accent hover:underline"
                >
                  Open <ArrowUpRight size={10} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ImportList({ file, repositoryId }: { file: FileDetail; repositoryId: string }) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <div className="overflow-hidden rounded-lg border border-line">
        <div className="flex items-center gap-2 border-b border-line bg-surface px-3 py-2 text-2xs uppercase tracking-wide text-faint">
          <ChevronRight size={11} /> Imports · {file.imports.length}
        </div>
        {file.imports.length === 0 ? (
          <div className="px-3 py-5 text-center text-2xs text-faint">No imports detected.</div>
        ) : (
          <div className="divide-y divide-line/70">
            {file.imports.map((item, index) => (
              <div key={`${item.module}-${index}`} className="flex items-center gap-2 px-3 py-2">
                <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", item.external ? "bg-faint/60" : "bg-accent")} />
                <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">
                  {item.module ?? item.path}
                </span>
                {item.line && <span className="text-2xs text-faint">:{item.line}</span>}
                {item.fileId ? (
                  <Link
                    to={`/r/${repositoryId}/files?file=${item.fileId}`}
                    className="text-2xs text-accent hover:underline"
                  >
                    open
                  </Link>
                ) : (
                  <span className="rounded bg-raised px-1 py-0.5 text-[9px] uppercase text-faint">
                    external
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="overflow-hidden rounded-lg border border-line">
        <div className="flex items-center gap-2 border-b border-line bg-surface px-3 py-2 text-2xs uppercase tracking-wide text-faint">
          <GitBranch size={11} /> Imported by · {file.importedBy.length}
        </div>
        {file.importedBy.length === 0 ? (
          <div className="px-3 py-5 text-center text-2xs text-faint">No internal importers resolved.</div>
        ) : (
          <div className="divide-y divide-line/70">
            {file.importedBy.map((item) => (
              <div key={item.path} className="flex items-center gap-2 px-3 py-2">
                <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-violet" />
                <span className="mono min-w-0 flex-1 truncate text-2xs text-muted">{item.path}</span>
                {item.fileId && (
                  <Link
                    to={`/r/${repositoryId}/files?file=${item.fileId}`}
                    className="text-2xs text-accent hover:underline"
                  >
                    open
                  </Link>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function FileMeta({ file }: { file: FileDetail }) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <div className="rounded-lg border border-line bg-surface">
        <div className="border-b border-line px-3 py-2 text-2xs uppercase tracking-wide text-faint">Metadata</div>
        <dl className="divide-y divide-line/70 text-xs">
          {[
            ["Path", file.path],
            ["Directory", file.directory || "/"],
            ["Language", titleCase(file.language ?? "unsupported")],
            ["Extension", file.extension || "—"],
            ["Size", formatBytes(file.sizeBytes)],
            ["Lines", formatNumber(file.lineCount)],
            ["Parse status", file.parseStatus],
            ["Binary", file.isBinary ? "Yes" : "No"],
            ["Secret-like", file.isSecret ? "Yes" : "No"],
          ].map(([label, value]) => (
            <div key={label} className="flex items-center justify-between gap-3 px-3 py-1.5">
              <dt className="text-faint">{label}</dt>
              <dd className="mono truncate text-muted">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="rounded-lg border border-line bg-surface">
        <div className="border-b border-line px-3 py-2 text-2xs uppercase tracking-wide text-faint">Findings</div>
        {file.findings.length === 0 ? (
          <div className="px-3 py-5 text-center text-2xs text-faint">No findings for this file.</div>
        ) : (
          <div className="divide-y divide-line/70">
            {file.findings.map((finding, index) => (
              <div key={index} className="px-3 py-2 text-2xs">
                <div className="text-muted">{String(finding.title ?? finding.type ?? "Finding")}</div>
                {finding.line ? <div className="mt-0.5 text-faint">line {String(finding.line)}</div> : null}
              </div>
            ))}
          </div>
        )}
        {file.isSecret && (
          <div className="m-3 flex items-start gap-2 rounded border border-warning/25 bg-warning/5 px-2 py-1.5 text-2xs text-warning">
            <Lock size={11} className="mt-0.5" /> Secret-like file excluded from analysis.
          </div>
        )}
      </div>
    </div>
  );
}
