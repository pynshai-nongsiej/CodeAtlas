import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowUpRight,
  Boxes,
  Braces,
  ChevronLeft,
  ChevronRight,
  Code2,
  FileCode2,
  FunctionSquare,
  GitBranch,
  Network,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { getSymbol, getSymbolFilters, listSymbols } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import { CodeView } from "../components/CodeView";
import { cn, formatNumber, languageColor, titleCase } from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  LoadingState,
  Panel,
  Select,
  Spinner,
} from "../components/ui";

const PAGE_SIZE = 40;

export function SymbolsPage() {
  const { repositoryId } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedSymbolId = searchParams.get("symbol");
  const [query, setQuery] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [type, setType] = useState("");
  const [language, setLanguage] = useState("");
  const [sort, setSort] = useState("name");
  const [page, setPage] = useState(1);

  const filtersQuery = useQuery({
    queryKey: ["symbol-filters", repositoryId],
    queryFn: () => getSymbolFilters(repositoryId),
  });

  const symbolsQuery = useQuery({
    queryKey: ["symbols", repositoryId, appliedQuery, type, language, sort, page],
    queryFn: () =>
      listSymbols(repositoryId, {
        q: appliedQuery || undefined,
        types: type || undefined,
        language: language || undefined,
        sort,
        page,
        pageSize: PAGE_SIZE,
      }),
  });

  const detailQuery = useQuery({
    queryKey: ["symbol", repositoryId, selectedSymbolId],
    queryFn: () => getSymbol(repositoryId, selectedSymbolId!),
    enabled: Boolean(selectedSymbolId),
  });

  const total = symbolsQuery.data?.meta.total ?? 0;
  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const symbols = symbolsQuery.data?.items ?? [];

  const selectSymbol = (symbolId: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (symbolId) next.set("symbol", symbolId);
    else next.delete("symbol");
    setSearchParams(next, { replace: true });
  };

  const applySearch = () => {
    setAppliedQuery(query.trim());
    setPage(1);
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="border-b border-line px-5 py-3 lg:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Code2 size={15} className="text-accent" />
              Symbols
              <span className="rounded-full border border-line bg-raised px-1.5 py-0.5 text-2xs font-normal text-faint">
                {formatNumber(filtersQuery.data?.total ?? 0)}
              </span>
            </div>
            <div className="mt-0.5 text-2xs text-faint">
              Functions, classes, methods, interfaces and variables extracted by Tree-sitter.
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <div className="relative">
              <Search size={12} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && applySearch()}
                placeholder="Find symbol…"
                className="h-8 w-48 pl-8 text-xs"
              />
            </div>
            <Select
              value={type}
              onChange={(event) => {
                setType(event.target.value);
                setPage(1);
              }}
              className="h-8 w-32 text-xs"
            >
              <option value="">All kinds</option>
              {filtersQuery.data?.types.map((item) => (
                <option key={item.name} value={item.name}>
                  {titleCase(item.name)} ({item.count})
                </option>
              ))}
            </Select>
            <Select
              value={language}
              onChange={(event) => {
                setLanguage(event.target.value);
                setPage(1);
              }}
              className="h-8 w-32 text-xs"
            >
              <option value="">All languages</option>
              {filtersQuery.data?.languages.map((item) => (
                <option key={item.name} value={item.name}>
                  {titleCase(item.name)} ({item.count})
                </option>
              ))}
            </Select>
            <Select
              value={sort}
              onChange={(event) => {
                setSort(event.target.value);
                setPage(1);
              }}
              className="h-8 w-28 text-xs"
            >
              <option value="name">Name</option>
              <option value="line">Source order</option>
              <option value="complexity">Size</option>
            </Select>
          </div>
        </div>
      </div>

      <div className="flex min-h-0 flex-1">
        <div className={cn("min-w-0 flex-1 overflow-y-auto p-4 lg:p-5", selectedSymbolId && "hidden xl:block")}>
          {symbolsQuery.isLoading && <LoadingState label="Loading symbols…" />}
          {symbolsQuery.error && <ErrorState error={symbolsQuery.error} />}
          {!symbolsQuery.isLoading && symbols.length === 0 && (
            <EmptyState
              icon={<Code2 size={20} />}
              title="No symbols found"
              description={appliedQuery ? `Nothing matched “${appliedQuery}”. Try another term or clear filters.` : "The analysis has not extracted symbols yet."}
              action={
                appliedQuery ? (
                  <Button
                    size="sm"
                    onClick={() => {
                      setQuery("");
                      setAppliedQuery("");
                    }}
                  >
                    Clear search
                  </Button>
                ) : undefined
              }
            />
          )}

          {symbols.length > 0 && (
            <div className="overflow-hidden rounded-lg border border-line bg-surface">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-line bg-surface text-2xs uppercase tracking-wide text-faint">
                    <th className="px-3 py-2 font-medium">Symbol</th>
                    <th className="px-3 py-2 font-medium">Kind</th>
                    <th className="px-3 py-2 font-medium">Location</th>
                    <th className="px-3 py-2 text-right font-medium">Lines</th>
                    <th className="px-3 py-2 text-right font-medium">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/70">
                  {symbols.map((symbol) => (
                    <tr
                      key={symbol.id}
                      onClick={() => selectSymbol(symbol.id)}
                      className={cn(
                        "cursor-pointer transition-colors hover:bg-raised/60",
                        symbol.id === selectedSymbolId && "bg-accent/[0.06]",
                      )}
                    >
                      <td className="max-w-[320px] px-3 py-2">
                        <div className="mono truncate text-[12px] text-ink">{symbol.name}</div>
                        <div className="mono truncate text-2xs text-faint">{symbol.qualifiedName}</div>
                      </td>
                      <td className="px-3 py-2">
                        <span className="inline-flex items-center gap-1.5 rounded border border-line bg-raised px-1.5 py-0.5 text-2xs capitalize text-muted">
                          <span
                            className="h-1.5 w-1.5 rounded-full"
                            style={{ backgroundColor: languageColor(symbol.language) }}
                          />
                          {symbol.symbolType}
                        </span>
                      </td>
                      <td className="max-w-[280px] px-3 py-2">
                        <div className="mono truncate text-2xs text-muted">{symbol.filePath}</div>
                        <div className="text-2xs text-faint">line {symbol.startLine}</div>
                      </td>
                      <td className="px-3 py-2 text-right tabular-nums text-2xs text-muted">
                        {symbol.endLine - symbol.startLine + 1}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Badge tone={symbol.confidence === "confirmed" ? "outline" : "warning"}>
                          {symbol.confidence}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {total > PAGE_SIZE && (
            <div className="mt-3 flex items-center justify-between text-2xs text-faint">
              <span>
                {formatNumber((page - 1) * PAGE_SIZE + 1)}–
                {formatNumber(Math.min(page * PAGE_SIZE, total))} of {formatNumber(total)}
              </span>
              <div className="flex items-center gap-1">
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={page <= 1}
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                  icon={<ChevronLeft size={13} />}
                >
                  Prev
                </Button>
                <span className="px-2">
                  {page} / {lastPage}
                </span>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={page >= lastPage}
                  onClick={() => setPage((value) => Math.min(lastPage, value + 1))}
                >
                  Next <ChevronRight size={13} />
                </Button>
              </div>
            </div>
          )}
        </div>

        {selectedSymbolId && (
          <aside className="flex w-full min-w-0 shrink-0 flex-col overflow-y-auto border-l border-line bg-[#0a0c0f] xl:w-[480px]">
            {detailQuery.isLoading && (
              <div className="flex items-center justify-center gap-2 py-20 text-xs text-muted">
                <Spinner /> Loading symbol…
              </div>
            )}
            {detailQuery.error && <ErrorState error={detailQuery.error} className="m-4" />}
            {detailQuery.data && (
              <SymbolDetailPanel
                symbol={detailQuery.data}
                repositoryId={repositoryId}
                onClose={() => selectSymbol(null)}
              />
            )}
          </aside>
        )}
      </div>
    </div>
  );
}

function SymbolDetailPanel({
  symbol,
  repositoryId,
  onClose,
}: {
  symbol: Awaited<ReturnType<typeof getSymbol>>;
  repositoryId: string;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<"overview" | "calls" | "references">("overview");

  return (
    <div className="animate-in flex min-h-full flex-col">
      <div className="sticky top-0 z-10 border-b border-line bg-[#0a0c0f]/95 px-4 py-3 backdrop-blur">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <FunctionSquare size={14} className="shrink-0 text-accent" />
              <h2 className="mono truncate text-[13px] font-semibold text-ink">{symbol.name}</h2>
              <Badge tone="outline">{symbol.symbolType}</Badge>
            </div>
            <div className="mono mt-1 truncate text-2xs text-faint">{symbol.qualifiedName}</div>
          </div>
          <button onClick={onClose} className="text-faint hover:text-ink" aria-label="Close symbol detail">
            <X size={15} />
          </button>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-2xs text-faint">
          <Link
            to={`/r/${repositoryId}/files?file=${symbol.fileId}`}
            className="inline-flex items-center gap-1 text-muted hover:text-accent"
          >
            <FileCode2 size={11} /> {symbol.filePath}
          </Link>
          <span>·</span>
          <span>lines {symbol.startLine}–{symbol.endLine}</span>
          <span>·</span>
          <span>{titleCase(symbol.language)}</span>
        </div>
        <div className="mt-2.5 flex gap-1">
          <Link
            to={`/r/${repositoryId}/impact?symbol=${symbol.id}`}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
          >
            <Network size={11} /> Impact
          </Link>
          <Link
            to={`/r/${repositoryId}/calls?root=${symbol.id}`}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
          >
            <GitBranch size={11} /> Call graph
          </Link>
          <Link
            to={`/r/${repositoryId}/assistant?symbol=${symbol.id}`}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-raised px-2 py-1 text-2xs text-muted transition-colors hover:border-line-strong hover:text-ink"
          >
            <Sparkles size={11} /> Ask
          </Link>
        </div>
      </div>

      <div className="flex border-b border-line px-3">
        {[
          { key: "overview", label: "Overview" },
          { key: "calls", label: `Calls · ${symbol.calls.length}` },
          { key: "references", label: `Called by · ${symbol.calledBy.length}` },
        ].map((item) => (
          <button
            key={item.key}
            onClick={() => setTab(item.key as typeof tab)}
            className={cn(
              "border-b-2 px-2.5 py-2 text-2xs font-medium transition-colors",
              tab === item.key
                ? "border-accent text-ink"
                : "border-transparent text-faint hover:text-muted",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="flex-1 px-4 py-3.5">
        {tab === "overview" && (
          <div className="space-y-3.5">
            {symbol.code && (
              <CodeView
                code={symbol.code.content}
                language={symbol.language}
                startLine={symbol.code.startLine}
                maxHeight={320}
                showHeader={false}
              />
            )}
            {symbol.signature && (
              <div className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="text-2xs uppercase tracking-wide text-faint">Signature</div>
                <div className="mono mt-1 break-all text-[11px] text-muted">{symbol.signature}</div>
              </div>
            )}
            {symbol.docstring && (
              <div className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="text-2xs uppercase tracking-wide text-faint">Documentation</div>
                <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-muted">{symbol.docstring}</p>
              </div>
            )}
            <dl className="divide-y divide-line/70 overflow-hidden rounded-md border border-line bg-surface text-xs">
              {[
                ["Kind", titleCase(symbol.symbolType)],
                ["Language", titleCase(symbol.language)],
                ["Confidence", titleCase(symbol.confidence)],
                ["Return type", symbol.returnType ?? "—"],
                ["Parent", symbol.parentName ?? "—"],
                ["Decorators", symbol.decorators.length ? symbol.decorators.join(", ") : "—"],
                ["Modifiers", symbol.modifiers.length ? symbol.modifiers.join(", ") : "—"],
                ["Bases", symbol.bases.length ? symbol.bases.join(", ") : "—"],
                ["Parameters", symbol.parameters.length ? `${symbol.parameters.length}` : "—"],
              ].map(([label, value]) => (
                <div key={label} className="flex items-start justify-between gap-3 px-2.5 py-1.5">
                  <dt className="shrink-0 text-faint">{label}</dt>
                  <dd className="mono min-w-0 truncate text-right text-muted">{value}</dd>
                </div>
              ))}
            </dl>
            {symbol.parameters.length > 0 && (
              <div className="overflow-hidden rounded-md border border-line bg-surface">
                <div className="border-b border-line px-2.5 py-1.5 text-2xs uppercase tracking-wide text-faint">
                  Parameters
                </div>
                <div className="divide-y divide-line/70">
                  {symbol.parameters.map((parameter, index) => {
                    const name = String(parameter.name ?? `arg${index}`);
                    const type = parameter.type ? String(parameter.type) : "";
                    const optional = Boolean(parameter.optional);
                    return (
                      <div key={index} className="flex items-center justify-between gap-2 px-2.5 py-1.5 text-2xs">
                        <span className="mono text-ink">{name}</span>
                        <span className="mono text-faint">
                          {type || "unknown"}
                          {optional ? "?" : ""}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
            {symbol.parent && (
              <Link
                to={`/r/${repositoryId}/symbols?symbol=${symbol.parent.id}`}
                className="flex w-full items-center gap-2 rounded-md border border-line bg-surface px-2.5 py-2 text-left text-2xs text-muted hover:border-line-strong"
              >
                <Boxes size={12} className="text-faint" />
                Parent: <span className="mono text-ink">{symbol.parent.name}</span>
              </Link>
            )}
            {symbol.children.length > 0 && (
              <div className="overflow-hidden rounded-md border border-line bg-surface">
                <div className="border-b border-line px-2.5 py-1.5 text-2xs uppercase tracking-wide text-faint">
                  Children · {symbol.children.length}
                </div>
                <div className="divide-y divide-line/70">
                  {symbol.children.map((child) => (
                    <Link
                      key={child.id}
                      to={`/r/${repositoryId}/symbols?symbol=${child.id}`}
                      className="flex items-center gap-2 px-2.5 py-1.5 text-2xs text-muted hover:bg-raised/60 hover:text-ink"
                    >
                      <Braces size={11} className="text-faint" />
                      <span className="mono flex-1 truncate">{child.name}</span>
                      <span className="text-faint">:{child.startLine}</span>
                    </Link>
                  ))}
                </div>
              </div>
            )}
            {symbol.endpoint && (
              <Link
                to={`/r/${repositoryId}/api?endpoint=${symbol.endpoint.id}`}
                className="flex items-center gap-2 rounded-md border border-accent/20 bg-accent/5 px-2.5 py-2 text-2xs text-accent hover:bg-accent/10"
              >
                <ArrowUpRight size={12} />
                {symbol.endpoint.method} {symbol.endpoint.path}
              </Link>
            )}
            {symbol.databaseModel && (
              <Link
                to={`/r/${repositoryId}/database?model=${symbol.databaseModel.id}`}
                className="flex items-center gap-2 rounded-md border border-violet/20 bg-violet/5 px-2.5 py-2 text-2xs text-violet hover:bg-violet/10"
              >
                <ArrowUpRight size={12} />
                Database model: {symbol.databaseModel.name}
              </Link>
            )}
          </div>
        )}

        {tab === "calls" && (
          <div className="space-y-1.5">
            {symbol.calls.length === 0 && (
              <div className="py-10 text-center text-2xs text-faint">No outgoing calls resolved.</div>
            )}
            {symbol.calls.map((call, index) => (
              <div key={index} className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="flex items-center gap-2">
                  <span className="mono flex-1 truncate text-xs text-ink">{call.calleeName}</span>
                  <Badge tone={call.resolved ? "accent" : "warning"}>
                    {call.resolved ? "resolved" : "unresolved"}
                  </Badge>
                </div>
                <div className="mt-1 flex items-center gap-2 text-2xs text-faint">
                  <span>line {call.line}</span>
                  {call.strategy && <span className="mono">· {call.strategy}</span>}
                  {call.callee && (
                    <Link
                      to={`/r/${repositoryId}/symbols?symbol=${call.callee.id}`}
                      className="ml-auto inline-flex items-center gap-1 text-accent hover:underline"
                    >
                      {call.callee.name} <ArrowUpRight size={10} />
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "references" && (
          <div className="space-y-1.5">
            {symbol.calledBy.length === 0 && (
              <div className="py-10 text-center text-2xs text-faint">No resolved callers.</div>
            )}
            {symbol.calledBy.map((call, index) => (
              <div key={index} className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="flex items-center gap-2">
                  <span className="mono flex-1 truncate text-xs text-ink">
                    {call.caller?.qualifiedName ?? call.calleeName}
                  </span>
                  <span className="text-2xs text-faint">line {call.line}</span>
                </div>
                {call.caller && (
                  <div className="mt-1 flex items-center justify-between text-2xs text-faint">
                    <span className="mono truncate">{call.filePath}</span>
                    <Link
                      to={`/r/${repositoryId}/symbols?symbol=${call.caller.id}`}
                      className="inline-flex items-center gap-1 text-accent hover:underline"
                    >
                      Open <ArrowUpRight size={10} />
                    </Link>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
