import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Boxes,
  Code2,
  Database,
  FileArchive,
  FileCode2,
  FolderGit2,
  GitBranch,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  TriangleAlert,
  Zap,
} from "lucide-react";
import { deleteRepository, listRepositories, triggerAnalysis } from "../lib/api";
import type { Repository } from "../lib/types";
import {
  cn,
  formatCompact,
  formatNumber,
  languageColor,
  percent,
  relativeTime,
  statusTone,
} from "../lib/utils";
import {
  Badge,
  Button,
  Dialog,
  ErrorState,
  IconButton,
  Input,
  LoadingState,
  ProgressBar,
  StatTile,
} from "../components/ui";
import { ImportRepositoryDialog, type ImportTab } from "../components/ImportRepositoryDialog";

export function RepositoriesPage() {
  const [importOpen, setImportOpen] = useState(false);
  const [importTab, setImportTab] = useState<ImportTab>("git");
  const [query, setQuery] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Repository | null>(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const repositoriesQuery = useQuery({
    queryKey: ["repositories"],
    queryFn: listRepositories,
    refetchInterval: (query) => {
      const data = query.state.data;
      return data?.some((repository) =>
        ["pending", "running", "queued"].includes(repository.status),
      )
        ? 1800
        : false;
    },
  });

  const repositories = repositoriesQuery.data ?? [];
  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return repositories;
    return repositories.filter(
      (repository) =>
        repository.name.toLowerCase().includes(term) ||
        (repository.primaryLanguage ?? "").toLowerCase().includes(term) ||
        repository.frameworks.some((framework) => framework.toLowerCase().includes(term)),
    );
  }, [repositories, query]);

  const totals = useMemo(
    () =>
      repositories.reduce(
        (accumulator, repository) => ({
          files: accumulator.files + repository.fileCount,
          symbols: accumulator.symbols + repository.symbolCount,
          endpoints: accumulator.endpoints + repository.endpointCount,
          dependencies: accumulator.dependencies + repository.dependencyCount,
        }),
        { files: 0, symbols: 0, endpoints: 0, dependencies: 0 },
      ),
    [repositories],
  );

  const removeMutation = useMutation({
    mutationFn: (repositoryId: string) => deleteRepository(repositoryId),
    onSuccess: () => {
      setDeleteTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
  });

  const analyzeMutation = useMutation({
    mutationFn: (repositoryId: string) => triggerAnalysis(repositoryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
  });

  const openImport = (tab: ImportTab) => {
    setImportTab(tab);
    setImportOpen(true);
  };

  return (
    <div className="mx-auto max-w-[1240px] px-5 py-7 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="mb-1.5 text-2xs font-semibold uppercase tracking-[0.16em] text-accent">
            Workspace
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Repositories</h1>
          <p className="mt-1 max-w-xl text-[13px] text-muted">
            Analyze a codebase once, then explore its structure, dependencies, API surface and
            change impact — all grounded in parsed source.
          </p>
        </div>
        <Button variant="primary" icon={<Plus size={14} />} onClick={() => openImport("git")}>
          Import repository
        </Button>
      </div>

      {repositories.length > 0 && (
        <div className="mt-6 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <StatTile label="Repositories" value={formatNumber(repositories.length)} icon={<Boxes size={14} />} />
          <StatTile label="Files indexed" value={formatCompact(totals.files)} icon={<FileCode2 size={14} />} />
          <StatTile label="Symbols" value={formatCompact(totals.symbols)} icon={<Code2 size={14} />} />
          <StatTile label="Endpoints" value={formatCompact(totals.endpoints)} icon={<Zap size={14} />} />
        </div>
      )}

      <div className="mt-7 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-ink">
            {repositories.length > 0 ? "All repositories" : "Recent imports"}
          </h2>
          {repositories.length > 0 && (
            <span className="rounded-full border border-line bg-raised px-1.5 py-0.5 text-2xs text-faint">
              {repositories.length}
            </span>
          )}
        </div>
        {repositories.length > 0 && (
          <div className="relative w-full sm:w-64">
            <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-faint" />
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Filter repositories…"
              className="pl-8"
            />
          </div>
        )}
      </div>

      {repositoriesQuery.isLoading && <LoadingState label="Loading workspace…" />}
      {repositoriesQuery.error && <ErrorState error={repositoriesQuery.error} />}

      {!repositoriesQuery.isLoading && !repositoriesQuery.error && repositories.length === 0 && (
        <EmptyWorkspace onImport={openImport} />
      )}

      {repositories.length > 0 && (
        <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((repository) => (
            <RepositoryCard
              key={repository.id}
              repository={repository}
              onDelete={() => setDeleteTarget(repository)}
              onAnalyze={() => analyzeMutation.mutate(repository.id)}
              analyzing={analyzeMutation.isPending && analyzeMutation.variables === repository.id}
            />
          ))}
          {filtered.length === 0 && (
            <div className="col-span-full rounded-lg border border-dashed border-line-strong px-6 py-10 text-center text-xs text-faint">
              No repositories match “{query}”.
            </div>
          )}
          {!query && (
            <button
              onClick={() => openImport("git")}
              className="group flex min-h-[196px] flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-line-strong bg-surface/40 px-6 text-center transition-colors hover:border-accent/40 hover:bg-accent/[0.03]"
            >
              <span className="flex h-10 w-10 items-center justify-center rounded-full border border-line-strong bg-raised text-faint transition-colors group-hover:border-accent/40 group-hover:text-accent">
                <Plus size={18} />
              </span>
              <span>
                <span className="block text-sm font-medium text-ink">Analyze another repository</span>
                <span className="mt-1 block text-2xs text-faint">Git URL, ZIP archive or local path</span>
              </span>
            </button>
          )}
        </div>
      )}

      <ImportRepositoryDialog
        open={importOpen}
        initialTab={importTab}
        onClose={() => setImportOpen(false)}
      />

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete repository?"
        description={`This removes ${deleteTarget?.name ?? "the repository"} and all analyzed data from the workspace.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={removeMutation.isPending}
              onClick={() => deleteTarget && removeMutation.mutate(deleteTarget.id)}
            >
              Delete repository
            </Button>
          </>
        }
      >
        <div className="rounded-md border border-danger/20 bg-danger/5 px-3 py-2.5 text-xs text-muted">
          <span className="font-medium text-danger">This cannot be undone.</span> The copied
          source tree, analysis runs, symbols, graphs and conversations for this repository will be
          permanently removed.
        </div>
        {removeMutation.error && (
          <div className="mt-3 text-xs text-danger">
            {removeMutation.error instanceof Error
              ? removeMutation.error.message
              : "Deletion failed."}
          </div>
        )}
      </Dialog>
    </div>
  );
}

function EmptyWorkspace({ onImport }: { onImport: (tab: ImportTab) => void }) {
  return (
    <div className="mt-8 overflow-hidden rounded-xl border border-line bg-surface">
      <div className="grid-bg relative border-b border-line px-6 py-10 sm:px-10">
        <div className="pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full bg-accent/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 left-1/3 h-64 w-64 rounded-full bg-violet/10 blur-3xl" />
        <div className="relative max-w-xl">
          <Badge tone="accent">Start analyzing</Badge>
          <h2 className="mt-3 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
            Your workspace is empty.
          </h2>
          <p className="mt-2 text-[13px] leading-relaxed text-muted">
            Import a Git repository, upload a ZIP archive, or point CodeAtlas at a local checkout.
            Parsing happens on the server without executing project code.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            <Button variant="primary" icon={<GitBranch size={14} />} onClick={() => onImport("git")}>
              Import from Git
            </Button>
            <Button icon={<FileArchive size={14} />} onClick={() => onImport("zip")}>
              Upload ZIP
            </Button>
            <Button icon={<FolderGit2 size={14} />} onClick={() => onImport("local")}>
              Local path
            </Button>
          </div>
        </div>
      </div>
      <div className="grid divide-y divide-line sm:grid-cols-3 sm:divide-x sm:divide-y-0">
        {[
          {
            icon: Code2,
            title: "Symbol graph",
            body: "Tree-sitter parses ten languages into files, classes, functions and imports.",
          },
          {
            icon: Database,
            title: "Architecture & data",
            body: "Detect frameworks, API routes, ORM models and layer boundaries with evidence.",
          },
          {
            icon: TriangleAlert,
            title: "Change impact",
            body: "Trace callers, dependents and related endpoints before changing code.",
          },
        ].map((item) => (
          <div key={item.title} className="px-5 py-4">
            <item.icon size={16} className="text-accent" />
            <div className="mt-2 text-xs font-semibold text-ink">{item.title}</div>
            <p className="mt-1 text-2xs leading-relaxed text-muted">{item.body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function RepositoryCard({
  repository,
  onDelete,
  onAnalyze,
  analyzing,
}: {
  repository: Repository;
  onDelete: () => void;
  onAnalyze: () => void;
  analyzing: boolean;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const active = ["pending", "running", "queued"].includes(repository.status);
  const tone = statusTone(repository.status);
  const languages = Object.entries(repository.languages ?? {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4);
  const totalLanguageFiles = languages.reduce((sum, [, count]) => sum + count, 0) || 1;

  return (
    <div className="group relative flex flex-col overflow-hidden rounded-xl border border-line bg-surface transition-all hover:border-line-strong hover:shadow-panel">
      <Link to={`/r/${repository.id}/overview`} className="flex flex-1 flex-col p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2.5">
            <div
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line-strong bg-raised text-[10px] font-semibold uppercase"
              style={{ color: languageColor(repository.primaryLanguage) }}
            >
              {repository.name.slice(0, 2)}
            </div>
            <div className="min-w-0">
              <div className="truncate text-[13px] font-semibold text-ink">{repository.name}</div>
              <div className="mt-0.5 flex items-center gap-1.5 text-2xs text-faint">
                {repository.sourceType === "git" ? (
                  <GitBranch size={10} />
                ) : repository.sourceType === "upload" ? (
                  <FileArchive size={10} />
                ) : (
                  <FolderGit2 size={10} />
                )}
                <span className="capitalize">{repository.sourceType === "upload" ? "zip" : repository.sourceType}</span>
                <span>·</span>
                <span>{relativeTime(repository.lastAnalyzedAt ?? repository.updatedAt)}</span>
              </div>
            </div>
          </div>
          <Badge tone={active ? "accent" : tone.label === "Failed" ? "danger" : "outline"} dot={tone.dot}>
            {active ? "Analyzing" : tone.label}
          </Badge>
        </div>

        {active && (
          <div className="mt-3 rounded-md border border-accent/20 bg-accent/5 px-2.5 py-2">
            <div className="flex items-center justify-between text-2xs">
              <span className="inline-flex items-center gap-1.5 text-accent">
                <RefreshCw size={10} className="animate-spin" />
                Analysis in progress
              </span>
              <span className="text-faint">{repository.fileCount || 0} files found</span>
            </div>
            <ProgressBar value={repository.fileCount ? 55 : 20} className="mt-2" />
          </div>
        )}

        {repository.frameworks.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1">
            {repository.frameworks.slice(0, 4).map((framework) => (
              <span
                key={framework}
                className="rounded border border-line bg-raised px-1.5 py-0.5 text-2xs text-muted"
              >
                {framework}
              </span>
            ))}
          </div>
        )}

        <div className="mt-auto pt-4">
          {languages.length > 0 && (
            <>
              <div className="flex h-1.5 overflow-hidden rounded-full bg-raised">
                {languages.map(([language, count]) => (
                  <div
                    key={language}
                    style={{
                      width: `${percent(count, totalLanguageFiles)}%`,
                      backgroundColor: languageColor(language),
                    }}
                    title={`${language}: ${count}`}
                  />
                ))}
              </div>
              <div className="mt-1.5 flex flex-wrap gap-x-2.5 gap-y-1">
                {languages.map(([language]) => (
                  <span key={language} className="inline-flex items-center gap-1 text-2xs text-faint">
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{ backgroundColor: languageColor(language) }}
                    />
                    {language}
                  </span>
                ))}
              </div>
            </>
          )}

          <div className="mt-3 flex items-center gap-3 border-t border-line pt-2.5 text-2xs text-faint">
            <span className="inline-flex items-center gap-1">
              <FileCode2 size={10} /> {formatCompact(repository.fileCount)}
            </span>
            <span className="inline-flex items-center gap-1">
              <Code2 size={10} /> {formatCompact(repository.symbolCount)}
            </span>
            <span className="inline-flex items-center gap-1">
              <Zap size={10} /> {formatCompact(repository.endpointCount)}
            </span>
            <span className="ml-auto inline-flex items-center gap-1 text-muted transition-colors group-hover:text-accent">
              Open <ArrowRight size={10} />
            </span>
          </div>
        </div>
      </Link>

      <div className="absolute right-2 top-9">
        <IconButton
          label="Repository actions"
          onClick={(event) => {
            event.preventDefault();
            event.stopPropagation();
            setMenuOpen((value) => !value);
          }}
          className="opacity-0 group-hover:opacity-100"
        >
          <MoreHorizontal size={14} />
        </IconButton>
        {menuOpen && (
          <>
            <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
            <div className="animate-rise absolute right-0 top-8 z-20 w-40 overflow-hidden rounded-lg border border-line-strong bg-overlay py-1 shadow-pop">
              <button
                onClick={() => {
                  setMenuOpen(false);
                  onAnalyze();
                }}
                disabled={active || analyzing}
                className="flex w-full items-center gap-2 px-2.5 py-1.5 text-xs text-muted transition-colors hover:bg-raised hover:text-ink disabled:opacity-40"
              >
                <RefreshCw size={12} /> Re-analyze
              </button>
              <button
                onClick={() => {
                  setMenuOpen(false);
                  onDelete();
                }}
                className="flex w-full items-center gap-2 px-2.5 py-1.5 text-xs text-danger transition-colors hover:bg-danger/10"
              >
                <Trash2 size={12} /> Delete
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
