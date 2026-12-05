import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Braces,
  Code2,
  Command,
  FileCode2,
  Globe,
  Search,
  Sparkles,
  Wand2,
  X,
  Zap,
} from "lucide-react";
import { getSearchSuggestions, search } from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import type { SearchResult } from "../lib/types";
import { cn, formatNumber, languageColor, titleCase } from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  Kbd,
  LoadingState,
  Panel,
  Segmented,
  Select,
  Spinner,
} from "../components/ui";

const RESULT_TYPES = [
  { value: "file", label: "Files", icon: FileCode2 },
  { value: "symbol", label: "Symbols", icon: Code2 },
  { value: "code", label: "Code", icon: Braces },
  { value: "endpoint", label: "Endpoints", icon: Globe },
];

export function SearchPage() {
  const { repositoryId, repository } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const initial = searchParams.get("q") ?? "";
  const [query, setQuery] = useState(initial);
  const [appliedQuery, setAppliedQuery] = useState(initial);
  const [mode, setMode] = useState<"structural" | "semantic">("structural");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [language, setLanguage] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setAppliedQuery(query.trim());
      const next = new URLSearchParams(searchParams);
      if (query.trim()) next.set("q", query.trim());
      else next.delete("q");
      setSearchParams(next, { replace: true });
    }, 320);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const searchQuery = useQuery({
    queryKey: ["search", repositoryId, appliedQuery, mode, typeFilter, language],
    queryFn: () =>
      search(repositoryId, {
        q: appliedQuery,
        mode,
        types: typeFilter || undefined,
        language: language || undefined,
        limit: 60,
      }),
    enabled: appliedQuery.length > 0,
  });

  const suggestionsQuery = useQuery({
    queryKey: ["search-suggestions", repositoryId, query],
    queryFn: () => getSearchSuggestions(repositoryId, query),
    enabled: query.trim().length >= 2 && appliedQuery !== query.trim(),
  });

  const response = searchQuery.data;
  const grouped = useMemo(() => {
    const map = new Map<string, SearchResult[]>();
    (response?.results ?? []).forEach((result) => {
      const list = map.get(result.resultType) ?? [];
      list.push(result);
      map.set(result.resultType, list);
    });
    return [...map.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }, [response]);

  return (
    <div className="mx-auto max-w-[1080px] px-5 py-8 lg:px-8">
      <div className="text-center">
        <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-2.5 py-1 text-2xs text-faint">
          <Search size={11} className="text-accent" />
          Searching {formatNumber(repository.fileCount)} files · {formatNumber(repository.symbolCount)} symbols
        </div>
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">
          Find anything in {repository.name}
        </h1>
        <p className="mt-1 text-[13px] text-muted">
          Structural search is exact and always available. Semantic mode falls back gracefully when
          embeddings are not configured.
        </p>
      </div>

      <div className="relative mx-auto mt-6 max-w-3xl">
        <div className="relative">
          <Search size={17} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-faint" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search files, symbols, code snippets or routes…"
            className="h-12 w-full rounded-xl border border-line-strong bg-surface pl-11 pr-28 text-sm text-ink shadow-panel placeholder:text-faint focus:border-accent/50 focus:outline-none focus:ring-2 focus:ring-accent/15"
            onKeyDown={(event) => {
              if (event.key === "Enter") setAppliedQuery(query.trim());
            }}
          />
          <div className="absolute right-2.5 top-1/2 flex -translate-y-1/2 items-center gap-1.5">
            {query && (
              <button
                onClick={() => {
                  setQuery("");
                  setAppliedQuery("");
                }}
                className="flex h-7 w-7 items-center justify-center rounded text-faint hover:bg-raised hover:text-ink"
                aria-label="Clear search"
              >
                <X size={14} />
              </button>
            )}
            <div className="hidden items-center gap-0.5 sm:flex">
              <Kbd>↵</Kbd>
            </div>
          </div>
        </div>

        {suggestionsQuery.data && suggestionsQuery.data.suggestions.length > 0 && (
          <div className="absolute left-0 right-0 top-[calc(100%+6px)] z-20 overflow-hidden rounded-lg border border-line-strong bg-overlay p-1 shadow-pop">
            {suggestionsQuery.data.suggestions.slice(0, 8).map((suggestion, index) => (
              <button
                key={`${suggestion.value}-${index}`}
                onClick={() => {
                  setQuery(suggestion.value);
                  setAppliedQuery(suggestion.value);
                }}
                className="flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left transition-colors hover:bg-raised"
              >
                <span className="text-faint">
                  {suggestion.kind === "file" ? <FileCode2 size={12} /> : <Code2 size={12} />}
                </span>
                <span className="mono min-w-0 flex-1 truncate text-xs text-muted">{suggestion.label}</span>
                <span className="text-2xs text-faint">{titleCase(suggestion.kind)}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        <Segmented
          value={mode}
          onChange={setMode}
          options={[
            {
              value: "structural",
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <Search size={11} /> Structural
                </span>
              ),
            },
            {
              value: "semantic",
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <Wand2 size={11} /> Semantic
                </span>
              ),
            },
          ]}
        />
        <Select
          value={typeFilter}
          onChange={(event) => setTypeFilter(event.target.value)}
          className="h-8 w-32 text-xs"
        >
          <option value="">All types</option>
          {RESULT_TYPES.map((type) => (
            <option key={type.value} value={type.value}>
              {type.label}
            </option>
          ))}
        </Select>
        <Select
          value={language}
          onChange={(event) => setLanguage(event.target.value)}
          className="h-8 w-36 text-xs"
        >
          <option value="">All languages</option>
          {Object.entries(repository.languages ?? {})
            .sort((a, b) => b[1] - a[1])
            .map(([item, count]) => (
              <option key={item} value={item}>
                {titleCase(item)} ({count})
              </option>
            ))}
        </Select>
      </div>

      {!appliedQuery && (
        <div className="mx-auto mt-10 max-w-3xl">
          <div className="rounded-xl border border-line bg-surface px-5 py-5">
            <div className="flex items-center gap-2 text-2xs uppercase tracking-[0.12em] text-faint">
              <Sparkles size={12} className="text-accent" /> Try
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {(response?.suggestions ?? ["authentication", "database model", "entry point", "API endpoint", "configuration"]).map(
                (suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => {
                      setQuery(suggestion);
                      setAppliedQuery(suggestion);
                    }}
                    className="rounded-md border border-line bg-raised px-2.5 py-1.5 text-xs text-muted transition-colors hover:border-accent/30 hover:text-ink"
                  >
                    {suggestion}
                  </button>
                ),
              )}
            </div>
            <div className="mt-5 grid gap-3 border-t border-line pt-4 sm:grid-cols-3">
              <Tip icon={<FileCode2 size={13} />} title="Files" body="Match indexed paths and languages." />
              <Tip icon={<Code2 size={13} />} title="Symbols" body="Jump directly to a declaration." />
              <Tip icon={<Zap size={13} />} title="Routes" body="Find API handlers by path or method." />
            </div>
          </div>
        </div>
      )}

      {searchQuery.isLoading && <LoadingState label="Searching…" className="mt-10" />}
      {searchQuery.error && <ErrorState error={searchQuery.error} className="mt-6" />}

      {response && appliedQuery && (
        <div className="mt-7">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-2xs text-faint">
              <span>
                <span className="text-muted">{formatNumber(response.total)}</span> results for{" "}
                <span className="mono text-ink">“{response.query}”</span>
              </span>
              <span>·</span>
              <span>{response.tookMs}ms</span>
              <Badge tone={response.mode === "semantic" ? "violet" : "outline"}>
                {response.mode}
              </Badge>
            </div>
            {response.notice && (
              <span className="flex items-center gap-1.5 text-2xs text-warning">
                <Sparkles size={11} /> {response.notice}
              </span>
            )}
          </div>

          {response.results.length === 0 ? (
            <EmptyState
              icon={<Search size={20} />}
              title="No results"
              description={`Nothing matched “${response.query}”. Try a shorter term, a different type filter, or semantic mode.`}
            />
          ) : (
            <div className="space-y-4">
              {grouped.map(([type, results]) => (
                <Panel key={type} className="overflow-hidden">
                  <div className="flex items-center justify-between border-b border-line px-4 py-2">
                    <div className="flex items-center gap-2 text-2xs font-medium uppercase tracking-wide text-muted">
                      {type === "file" ? (
                        <FileCode2 size={11} />
                      ) : type === "symbol" ? (
                        <Code2 size={11} />
                      ) : type === "endpoint" ? (
                        <Globe size={11} />
                      ) : (
                        <Braces size={11} />
                      )}
                      {titleCase(type)}
                    </div>
                    <span className="text-2xs text-faint">{results.length}</span>
                  </div>
                  <div className="divide-y divide-line/70">
                    {results.map((result, index) => (
                      <ResultRow
                        key={`${type}-${index}`}
                        result={result}
                        repositoryId={repositoryId}
                        query={appliedQuery}
                      />
                    ))}
                  </div>
                </Panel>
              ))}
            </div>
          )}

          <div className="mt-5 text-center text-2xs text-faint">
            <Command size={10} className="mr-1 inline" />
            Structural search matches paths, names, signatures and source text. Semantic mode
            requires an embedding provider and a built index.
          </div>
        </div>
      )}
    </div>
  );
}

function ResultRow({
  result,
  repositoryId,
  query,
}: {
  result: SearchResult;
  repositoryId: string;
  query: string;
}) {
  const target =
    result.resultType === "symbol" && result.symbolId
      ? `/r/${repositoryId}/symbols?symbol=${result.symbolId}`
      : result.fileId
        ? `/r/${repositoryId}/files?file=${result.fileId}${result.startLine ? `&line=${result.startLine}` : ""}`
        : null;

  const content = (
    <div className="flex items-start gap-3 px-4 py-2.5 transition-colors hover:bg-raised/50">
      <span
        className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
        style={{ backgroundColor: languageColor(result.language) }}
      />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="mono truncate text-xs font-medium text-ink">
            <Highlighted text={result.title} query={query} />
          </span>
          {result.symbolType && <Badge tone="outline">{result.symbolType}</Badge>}
          {result.language && <span className="text-2xs text-faint">{titleCase(result.language)}</span>}
        </div>
        {result.subtitle && (
          <div className="mono mt-0.5 truncate text-2xs text-faint">
            <Highlighted text={result.subtitle} query={query} />
          </div>
        )}
        {result.snippet && (
          <pre className="mono mt-1.5 max-h-24 overflow-hidden whitespace-pre-wrap break-words rounded border border-line bg-canvas px-2 py-1.5 text-[10.5px] leading-relaxed text-muted">
            <Highlighted text={result.snippet} query={query} />
          </pre>
        )}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1">
        {result.startLine && (
          <span className="text-2xs text-faint">
            L{result.startLine}
            {result.endLine && result.endLine !== result.startLine ? `–${result.endLine}` : ""}
          </span>
        )}
        {target && <ArrowUpRight size={12} className="text-faint" />}
      </div>
    </div>
  );

  return target ? <Link to={target}>{content}</Link> : content;
}

function Highlighted({ text, query }: { text: string; query: string }) {
  const term = query.trim();
  if (!term) return <>{text}</>;
  const parts = text.split(new RegExp(`(${escapeRegExp(term)})`, "ig"));
  return (
    <>
      {parts.map((part, index) =>
        part.toLowerCase() === term.toLowerCase() ? (
          <mark key={index} className="rounded-sm bg-accent/20 px-0.5 text-accent">
            {part}
          </mark>
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </>
  );
}

function escapeRegExp(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function Tip({ icon, title, body }: { icon: ReactNode; title: string; body: string }) {
  return (
    <div className="flex items-start gap-2">
      <span className="mt-0.5 text-accent">{icon}</span>
      <div>
        <div className="text-xs font-medium text-ink">{title}</div>
        <div className="mt-0.5 text-2xs leading-relaxed text-faint">{body}</div>
      </div>
    </div>
  );
}
