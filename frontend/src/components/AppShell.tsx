import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Atom,
  Boxes,
  BrainCircuit,
  ChevronsUpDown,
  Code2,
  Database,
  FileCode2,
  GitBranch,
  LayoutDashboard,
  Menu,
  Network,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Sparkles,
  TriangleAlert,
  Waypoints,
  X,
  Zap,
} from "lucide-react";
import {
  getAnalysis,
  getRepository,
  listRepositories,
  triggerAnalysis,
} from "../lib/api";
import { cn, formatCompact, relativeTime, statusTone } from "../lib/utils";
import { Badge, Button, Dialog, Kbd, ProgressBar } from "./ui";
import type { AnalysisRun, Repository, RepositoryDetail } from "../lib/types";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { to: "overview", label: "Overview", icon: LayoutDashboard },
      { to: "files", label: "Files", icon: FileCode2 },
      { to: "symbols", label: "Symbols", icon: Code2 },
    ],
  },
  {
    label: "Structure",
    items: [
      { to: "graph", label: "Dependencies", icon: Network },
      { to: "calls", label: "Call graph", icon: Waypoints },
      { to: "architecture", label: "Architecture", icon: Boxes },
      { to: "api", label: "API surface", icon: Zap },
      { to: "database", label: "Data model", icon: Database },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { to: "search", label: "Search", icon: Search },
      { to: "assistant", label: "Assistant", icon: Sparkles },
      { to: "impact", label: "Impact analysis", icon: GitBranch },
      { to: "insights", label: "Insights", icon: TriangleAlert },
    ],
  },
] as const;

const ALL_DESTINATIONS = [
  ...NAV_GROUPS.flatMap((group) => group.items.map((item) => ({ ...item, group: group.label }))),
  { to: "settings", label: "Settings", icon: Settings, group: "Workspace" },
] as const;

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-canvas text-ink">
      <aside className="hidden w-[248px] shrink-0 flex-col border-r border-line bg-[#0a0c0f] lg:flex">
        <SidebarContent onNavigate={() => setMobileOpen(false)} />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-[270px] flex-col border-r border-line bg-[#0a0c0f] shadow-pop">
            <SidebarContent onNavigate={() => setMobileOpen(false)} onClose={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          onMenu={() => setMobileOpen(true)}
          onSearch={() => setPaletteOpen(true)}
        />
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}

function SidebarContent({
  onNavigate,
  onClose,
}: {
  onNavigate: () => void;
  onClose?: () => void;
}) {
  const { repositoryId } = useParams();
  const location = useLocation();
  const repoActive = Boolean(repositoryId) && location.pathname.startsWith("/r/");
  const repositoriesQuery = useQuery({ queryKey: ["repositories"], queryFn: listRepositories });

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-14 items-center justify-between px-4">
        <Link to="/" className="group flex items-center gap-2.5" onClick={onNavigate}>
          <div className="relative flex h-7 w-7 items-center justify-center rounded-lg border border-accent/30 bg-gradient-to-br from-accent/25 to-violet/15 shadow-[0_0_18px_-4px_rgba(56,214,190,0.45)]">
            <Atom size={15} className="text-accent" />
          </div>
          <div className="leading-none">
            <div className="text-[13px] font-semibold tracking-tight text-ink">CodeAtlas</div>
            <div className="mt-1 text-[9px] font-medium uppercase tracking-[0.16em] text-faint">
              Codebase intelligence
            </div>
          </div>
        </Link>
        {onClose && (
          <button aria-label="Close menu" onClick={onClose} className="text-muted hover:text-ink">
            <X size={16} />
          </button>
        )}
      </div>

      <div className="px-2.5">
        <RepoSwitcher
          activeId={repoActive ? repositoryId : undefined}
          repositories={repositoriesQuery.data ?? []}
          loading={repositoriesQuery.isLoading}
          onNavigate={onNavigate}
        />
      </div>

      <nav className="scrollbar-thin mt-4 min-h-0 flex-1 overflow-y-auto px-2.5 pb-3">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="mb-4">
            <div className="mb-1 px-2.5 text-[9px] font-semibold uppercase tracking-[0.16em] text-faint/80">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const disabled = !repoActive;
                const target = repoActive ? `/r/${repositoryId}/${item.to}` : "/";
                return (
                  <SidebarLink
                    key={item.to}
                    to={target}
                    disabled={disabled}
                    icon={<item.icon size={15} />}
                    label={item.label}
                    onClick={onNavigate}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-line px-2.5 py-2.5">
        <SidebarLink
          to="/settings"
          icon={<Settings size={15} />}
          label="Settings"
          onClick={onNavigate}
        />
        <div className="mt-2 flex items-center justify-between rounded-md px-2.5 py-1.5 text-2xs text-faint">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-success" />
            Local workspace
          </span>
          <span className="mono">v1.0</span>
        </div>
      </div>
    </div>
  );
}

function SidebarLink({
  to,
  icon,
  label,
  disabled,
  onClick,
}: {
  to: string;
  icon: ReactNode;
  label: string;
  disabled?: boolean;
  onClick?: () => void;
}) {
  if (disabled) {
    return (
      <div
        title="Select a repository first"
        className="flex cursor-not-allowed items-center gap-2.5 rounded-md px-2.5 py-[7px] text-[13px] text-faint/60"
      >
        {icon}
        {label}
      </div>
    );
  }
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        cn(
          "group flex items-center gap-2.5 rounded-md px-2.5 py-[7px] text-[13px] font-medium transition-colors",
          isActive
            ? "bg-raised text-ink shadow-[inset_0_0_0_1px_rgba(255,255,255,0.04)]"
            : "text-muted hover:bg-surface hover:text-ink",
        )
      }
    >
      {({ isActive }) => (
        <>
          <span className={cn("transition-colors", isActive ? "text-accent" : "text-faint group-hover:text-muted")}>
            {icon}
          </span>
          {label}
          {isActive && <span className="ml-auto h-1 w-1 rounded-full bg-accent" />}
        </>
      )}
    </NavLink>
  );
}

function RepoSwitcher({
  activeId,
  repositories,
  loading,
  onNavigate,
}: {
  activeId?: string;
  repositories: Repository[];
  loading: boolean;
  onNavigate: () => void;
}) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const active = repositories.find((repository) => repository.id === activeId);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-2.5 rounded-lg border border-line bg-surface px-2.5 py-2 text-left transition-colors hover:border-line-strong hover:bg-raised"
      >
        <div
          className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border text-[10px] font-semibold uppercase"
          style={{
            borderColor: active ? "rgba(56,214,190,0.25)" : "rgb(var(--line-strong))",
            background: active ? "rgba(56,214,190,0.08)" : "rgb(var(--raised))",
            color: active ? "rgb(var(--accent))" : "rgb(var(--muted))",
          }}
        >
          {active ? active.name.slice(0, 2) : <Boxes size={13} />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-xs font-medium text-ink">
            {active ? active.name : "Select repository"}
          </div>
          <div className="mt-0.5 truncate text-2xs text-faint">
            {active
              ? `${formatCompact(active.fileCount)} files · ${formatCompact(active.symbolCount)} symbols`
              : loading
                ? "Loading workspace…"
                : `${repositories.length} repositories`}
          </div>
        </div>
        <ChevronsUpDown size={13} className="shrink-0 text-faint" />
      </button>

      {open && (
        <div className="animate-rise absolute left-0 right-0 top-[calc(100%+6px)] z-30 overflow-hidden rounded-lg border border-line-strong bg-overlay shadow-pop">
          <div className="max-h-64 overflow-y-auto p-1">
            {repositories.length === 0 && (
              <div className="px-2.5 py-3 text-center text-2xs text-faint">No repositories yet</div>
            )}
            {repositories.map((repository) => (
              <button
                key={repository.id}
                onClick={() => {
                  setOpen(false);
                  onNavigate();
                  navigate(`/r/${repository.id}/overview`);
                }}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-raised",
                  repository.id === activeId && "bg-raised",
                )}
              >
                <span
                  className={cn("h-1.5 w-1.5 shrink-0 rounded-full", statusTone(repository.status).dot)}
                />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-xs text-ink">{repository.name}</span>
                  <span className="block truncate text-2xs text-faint">
                    {repository.primaryLanguage ?? repository.sourceType} ·{" "}
                    {relativeTime(repository.lastAnalyzedAt ?? repository.updatedAt)}
                  </span>
                </span>
              </button>
            ))}
          </div>
          <div className="border-t border-line p-1">
            <button
              onClick={() => {
                setOpen(false);
                onNavigate();
                navigate("/");
              }}
              className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs text-muted transition-colors hover:bg-raised hover:text-ink"
            >
              <Plus size={13} /> New repository
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function TopBar({ onMenu, onSearch }: { onMenu: () => void; onSearch: () => void }) {
  const { repositoryId } = useParams();
  const location = useLocation();
  const inRepo = Boolean(repositoryId) && location.pathname.startsWith("/r/");

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-[#0a0c0f]/85 px-4 backdrop-blur lg:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          onClick={onMenu}
          aria-label="Open menu"
          className="text-muted hover:text-ink lg:hidden"
        >
          <Menu size={18} />
        </button>
        {inRepo ? <RepoBreadcrumb repositoryId={repositoryId!} /> : <WorkspaceBreadcrumb />}
      </div>
      <div className="flex items-center gap-2">
        <button
          onClick={onSearch}
          className="hidden h-8 items-center gap-2 rounded-md border border-line bg-surface px-2.5 text-xs text-faint transition-colors hover:border-line-strong hover:text-muted sm:flex"
        >
          <Search size={13} />
          <span>Search workspace</span>
          <Kbd>⌘K</Kbd>
        </button>
        {inRepo && <AnalysisIndicator repositoryId={repositoryId!} />}
        {inRepo && <ReanalyzeButton repositoryId={repositoryId!} />}
      </div>
    </header>
  );
}

function WorkspaceBreadcrumb() {
  return (
    <div className="flex items-center gap-2 text-[13px]">
      <span className="text-muted">Workspace</span>
      <span className="text-faint">/</span>
      <span className="font-medium text-ink">Repositories</span>
    </div>
  );
}

function RepoBreadcrumb({ repositoryId }: { repositoryId: string }) {
  const location = useLocation();
  const { repository } = useRepositoryContextSafe(repositoryId);
  const segments = location.pathname.split("/").filter(Boolean);
  const page = segments[2] ?? "overview";
  const labelMap: Record<string, string> = {
    overview: "Overview",
    files: "Files",
    symbols: "Symbols",
    graph: "Dependencies",
    calls: "Call graph",
    architecture: "Architecture",
    api: "API surface",
    database: "Data model",
    search: "Search",
    assistant: "Assistant",
    impact: "Impact analysis",
    insights: "Insights",
  };

  return (
    <div className="flex min-w-0 items-center gap-2 text-[13px]">
      <Link to="/" className="shrink-0 text-muted transition-colors hover:text-ink">
        Workspace
      </Link>
      <span className="text-faint">/</span>
      <Link
        to={`/r/${repositoryId}/overview`}
        className="max-w-[160px] truncate font-medium text-ink transition-colors hover:text-accent"
      >
        {repository?.name ?? "Repository"}
      </Link>
      <span className="text-faint">/</span>
      <span className="truncate text-muted">{labelMap[page] ?? "Overview"}</span>
    </div>
  );
}

function useRepositoryContextSafe(repositoryId: string) {
  const queryClient = useQueryClient();
  const cached = queryClient.getQueryData<RepositoryDetail>(["repository", repositoryId]);
  const query = useQuery({
    queryKey: ["repository", repositoryId],
    queryFn: () => getRepository(repositoryId),
    enabled: !cached,
    staleTime: 10_000,
  });
  return { repository: cached ?? query.data };
}

function AnalysisIndicator({ repositoryId }: { repositoryId: string }) {
  const queryClient = useQueryClient();
  const analysis = queryClient.getQueryData<AnalysisRun>(["analysis", repositoryId]);
  const repository = queryClient.getQueryData<RepositoryDetail>([
    "repository",
    repositoryId,
  ]);
  const run = analysis ?? repository?.latestAnalysis;
  const tone = statusTone(run?.status ?? repository?.status);
  const active = run && ["pending", "running"].includes(run.status);

  return (
    <div className="hidden items-center gap-2 md:flex">
      {active ? (
        <div className="flex items-center gap-2 rounded-md border border-accent/20 bg-accent/5 px-2 py-1">
          <RefreshCw size={11} className="animate-spin text-accent" />
          <span className="text-2xs font-medium text-accent">
            {run.stage || "analyzing"} · {run.progress}%
          </span>
          <ProgressBar value={run.progress} className="h-0.5 w-16" />
        </div>
      ) : (
        <Badge tone="outline" className="hidden xl:inline-flex">
          <span className={cn("h-1.5 w-1.5 rounded-full", tone.dot)} />
          {tone.label}
          {run?.durationMs ? ` · ${Math.round(run.durationMs)}ms` : ""}
        </Badge>
      )}
    </div>
  );
}

function ReanalyzeButton({ repositoryId }: { repositoryId: string }) {
  const queryClient = useQueryClient();
  const analysis = queryClient.getQueryData<AnalysisRun>(["analysis", repositoryId]);
  const repository = queryClient.getQueryData<RepositoryDetail>([
    "repository",
    repositoryId,
  ]);
  const run = analysis ?? repository?.latestAnalysis;
  const active = run && ["pending", "running"].includes(run.status);

  return (
    <Button
      size="sm"
      variant="secondary"
      disabled={Boolean(active)}
      icon={<RefreshCw size={12} className={active ? "animate-spin" : ""} />}
      onClick={async () => {
        await triggerAnalysis(repositoryId);
        void queryClient.invalidateQueries({ queryKey: ["analysis", repositoryId] });
        void queryClient.invalidateQueries({ queryKey: ["repository", repositoryId] });
        setTimeout(() => {
          void queryClient.invalidateQueries({ queryKey: ["analysis", repositoryId] });
          void queryClient.invalidateQueries({ queryKey: ["repository", repositoryId] });
        }, 600);
      }}
    >
      <span className="hidden sm:inline">{active ? "Analyzing" : "Re-analyze"}</span>
    </Button>
  );
}

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [query, setQuery] = useState("");
  const { repositoryId } = useParams();
  const navigate = useNavigate();
  const repositoriesQuery = useQuery({
    queryKey: ["repositories"],
    queryFn: listRepositories,
    enabled: open,
  });

  const destinations = useMemo(() => {
    if (!repositoryId) {
      return [{ to: "/", label: "Repositories", icon: Boxes, group: "Workspace" }];
    }
    return [
      ...ALL_DESTINATIONS.map((item) => ({
        to: item.to === "settings" ? "/settings" : `/r/${repositoryId}/${item.to}`,
        label: item.label,
        icon: item.icon,
        group: item.group,
      })),
    ];
  }, [repositoryId]);

  const filtered = destinations.filter((item) =>
    item.label.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const repos = (repositoriesQuery.data ?? []).filter((repository) =>
    repository.name.toLowerCase().includes(query.trim().toLowerCase()),
  );

  useEffect(() => {
    if (open) setQuery("");
  }, [open]);

  return (
    <Dialog open={open} onClose={onClose} title="Quick navigation" width="max-w-xl">
      <input
        autoFocus
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Jump to a page or repository…"
        className="h-9 w-full rounded-md border border-line-strong bg-canvas px-3 text-[13px] text-ink placeholder:text-faint focus:border-accent/60 focus:outline-none"
        onKeyDown={(event) => {
          if (event.key === "Enter" && filtered[0]) {
            navigate(filtered[0].to);
            onClose();
          }
        }}
      />
      <div className="mt-3 max-h-80 overflow-y-auto">
        {filtered.length > 0 && (
          <div className="mb-2">
            <div className="px-1 pb-1 text-[9px] font-semibold uppercase tracking-[0.16em] text-faint">
              Navigate
            </div>
            {filtered.map((item) => (
              <button
                key={item.to + item.label}
                onClick={() => {
                  navigate(item.to);
                  onClose();
                }}
                className="flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left text-[13px] text-muted transition-colors hover:bg-raised hover:text-ink"
              >
                <item.icon size={14} className="text-faint" />
                {item.label}
                <span className="ml-auto text-2xs text-faint">{item.group}</span>
              </button>
            ))}
          </div>
        )}
        {repos.length > 0 && (
          <div>
            <div className="px-1 pb-1 text-[9px] font-semibold uppercase tracking-[0.16em] text-faint">
              Repositories
            </div>
            {repos.slice(0, 6).map((repository) => (
              <button
                key={repository.id}
                onClick={() => {
                  navigate(`/r/${repository.id}/overview`);
                  onClose();
                }}
                className="flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left text-[13px] text-muted transition-colors hover:bg-raised hover:text-ink"
              >
                <span className={cn("h-1.5 w-1.5 rounded-full", statusTone(repository.status).dot)} />
                {repository.name}
                <span className="ml-auto text-2xs text-faint">{repository.primaryLanguage}</span>
              </button>
            ))}
          </div>
        )}
        {filtered.length === 0 && repos.length === 0 && (
          <div className="py-8 text-center text-xs text-faint">No matches for “{query}”</div>
        )}
      </div>
      <div className="mt-3 flex items-center gap-3 border-t border-line pt-2.5 text-2xs text-faint">
        <span className="flex items-center gap-1">
          <Kbd>↵</Kbd> open
        </span>
        <span className="flex items-center gap-1">
          <Kbd>esc</Kbd> close
        </span>
        <span className="ml-auto flex items-center gap-1">
          <BrainCircuit size={11} /> CodeAtlas
        </span>
      </div>
    </Dialog>
  );
}
