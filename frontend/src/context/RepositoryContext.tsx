import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getRepository, getAnalysis, triggerAnalysis, deleteRepository } from "../lib/api";
import type { AnalysisRun, RepositoryDetail } from "../lib/types";
import { useNavigate } from "react-router-dom";

interface RepositoryContextValue {
  repositoryId: string;
  repository: RepositoryDetail;
  analysis: AnalysisRun | null;
  analysisStatus: string;
  isAnalyzing: boolean;
  error: unknown;
  isLoading: boolean;
  refresh: () => void;
  reanalyze: () => void;
  reanalyzing: boolean;
  remove: () => void;
  removing: boolean;
}

const RepositoryContext = createContext<RepositoryContextValue | null>(null);

const ACTIVE_STATUSES = new Set(["pending", "running", "queued"]);

export function RepositoryProvider({
  repositoryId,
  children,
}: {
  repositoryId: string;
  children: ReactNode;
}) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const previousStatus = useRef<string | null>(null);

  const repositoryQuery = useQuery({
    queryKey: ["repository", repositoryId],
    queryFn: () => getRepository(repositoryId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && ACTIVE_STATUSES.has(status) ? 1500 : false;
    },
  });

  const analysisQuery = useQuery({
    queryKey: ["analysis", repositoryId],
    queryFn: () => getAnalysis(repositoryId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && ACTIVE_STATUSES.has(status) ? 1200 : false;
    },
    initialData: repositoryQuery.data?.latestAnalysis ?? undefined,
    enabled: Boolean(repositoryQuery.data),
  });

  const analysis = analysisQuery.data ?? repositoryQuery.data?.latestAnalysis ?? null;
  const analysisStatus = analysis?.status ?? repositoryQuery.data?.status ?? "pending";
  const isAnalyzing = ACTIVE_STATUSES.has(analysisStatus);

  useEffect(() => {
    if (!analysis) return;
    const previous = previousStatus.current;
    previousStatus.current = analysis.status;
    if (previous && ACTIVE_STATUSES.has(previous) && !ACTIVE_STATUSES.has(analysis.status)) {
      void queryClient.invalidateQueries({ queryKey: ["repository", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["overview", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["file-tree", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["files", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["symbols", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["dependency-graph", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["call-graph", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["architecture", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["endpoints", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["database", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["insights", repositoryId] });
    }
  }, [analysis, analysis?.status, queryClient, repositoryId]);

  const reanalyzeMutation = useMutation({
    mutationFn: () => triggerAnalysis(repositoryId),
    onSuccess: () => {
      previousStatus.current = "running";
      void queryClient.invalidateQueries({ queryKey: ["analysis", repositoryId] });
      void queryClient.invalidateQueries({ queryKey: ["repository", repositoryId] });
    },
  });

  const removeMutation = useMutation({
    mutationFn: () => deleteRepository(repositoryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["repositories"] });
      navigate("/");
    },
  });

  const refresh = useCallback(() => {
    void repositoryQuery.refetch();
    void analysisQuery.refetch();
  }, [repositoryQuery, analysisQuery]);

  const value = useMemo<RepositoryContextValue | null>(() => {
    if (!repositoryQuery.data) return null;
    return {
      repositoryId,
      repository: repositoryQuery.data,
      analysis,
      analysisStatus,
      isAnalyzing,
      error: repositoryQuery.error,
      isLoading: repositoryQuery.isLoading,
      refresh,
      reanalyze: () => reanalyzeMutation.mutate(),
      reanalyzing: reanalyzeMutation.isPending || isAnalyzing,
      remove: () => removeMutation.mutate(),
      removing: removeMutation.isPending,
    };
  }, [
    repositoryQuery.data,
    repositoryQuery.error,
    repositoryQuery.isLoading,
    analysis,
    analysisStatus,
    isAnalyzing,
    refresh,
    reanalyzeMutation.isPending,
    removeMutation.isPending,
    repositoryId,
  ]);

  if (repositoryQuery.isLoading) {
    return <RepositorySkeleton />;
  }

  if (repositoryQuery.error || !value) {
    return <RepositoryError error={repositoryQuery.error} />;
  }

  return <RepositoryContext.Provider value={value}>{children}</RepositoryContext.Provider>;
}

export function useRepository(): RepositoryContextValue {
  const context = useContext(RepositoryContext);
  if (!context) throw new Error("useRepository must be used inside RepositoryProvider");
  return context;
}

export function useRepositoryId(): string {
  const context = useContext(RepositoryContext);
  if (context) return context.repositoryId;
  // Fallback for components rendered outside a provider while a route is active.
  const [, setFallback] = useState("");
  useEffect(() => setFallback(""), []);
  return "";
}

function RepositorySkeleton() {
  return (
    <div className="animate-in space-y-4 p-6">
      <div className="h-6 w-52 animate-pulse rounded bg-raised" />
      <div className="grid grid-cols-4 gap-3">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="h-20 animate-pulse rounded-lg border border-line bg-surface" />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-xl border border-line bg-surface" />
    </div>
  );
}

function RepositoryError({ error }: { error: unknown }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-8">
      <div className="text-sm font-medium text-ink">Repository not found</div>
      <p className="max-w-md text-center text-xs text-muted">
        {error instanceof Error ? error.message : "This repository may have been deleted."}
      </p>
      <a
        href="/"
        className="rounded-md border border-line-strong bg-raised px-3 py-1.5 text-xs font-medium text-ink hover:bg-overlay"
      >
        Back to repositories
      </a>
    </div>
  );
}
