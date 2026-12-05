import { Link, Navigate, Outlet, Route, Routes, useParams } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppShell } from "./components/AppShell";
import { RepositoryProvider } from "./context/RepositoryContext";
import { RepositoriesPage } from "./pages/RepositoriesPage";
import { OverviewPage } from "./pages/OverviewPage";
import { FilesPage } from "./pages/FilesPage";
import { SymbolsPage } from "./pages/SymbolsPage";
import { DependencyGraphPage } from "./pages/DependencyGraphPage";
import { CallGraphPage } from "./pages/CallGraphPage";
import { ArchitecturePage } from "./pages/ArchitecturePage";
import { ApiExplorerPage } from "./pages/ApiExplorerPage";
import { DatabaseExplorerPage } from "./pages/DatabaseExplorerPage";
import { SearchPage } from "./pages/SearchPage";
import { AssistantPage } from "./pages/AssistantPage";
import { ImpactAnalysisPage } from "./pages/ImpactAnalysisPage";
import { InsightsPage } from "./pages/InsightsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { Button } from "./components/ui";
import { ArrowLeft, Compass } from "lucide-react";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

function RepositoryLayout() {
  const { repositoryId } = useParams();
  if (!repositoryId) return <Navigate to="/" replace />;
  return (
    <RepositoryProvider key={repositoryId} repositoryId={repositoryId}>
      <RepositoryOutlet />
    </RepositoryProvider>
  );
}

function RepositoryOutlet() {
  return <Outlet />;
}

function NotFoundPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-8">
      <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-line-strong bg-surface">
        <Compass size={20} className="text-accent" />
      </div>
      <h1 className="text-lg font-semibold text-ink">Page not found</h1>
      <p className="max-w-sm text-center text-xs text-muted">
        The page you requested does not exist. Return to the workspace to pick a repository.
      </p>
      <Link to="/">
        <Button size="sm" icon={<ArrowLeft size={13} />}>
          Back to workspace
        </Button>
      </Link>
    </div>
  );
}


export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<RepositoriesPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="r/:repositoryId" element={<RepositoryLayout />}>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<OverviewPage />} />
            <Route path="files" element={<FilesPage />} />
            <Route path="symbols" element={<SymbolsPage />} />
            <Route path="graph" element={<DependencyGraphPage />} />
            <Route path="calls" element={<CallGraphPage />} />
            <Route path="architecture" element={<ArchitecturePage />} />
            <Route path="api" element={<ApiExplorerPage />} />
            <Route path="database" element={<DatabaseExplorerPage />} />
            <Route path="search" element={<SearchPage />} />
            <Route path="assistant" element={<AssistantPage />} />
            <Route path="impact" element={<ImpactAnalysisPage />} />
            <Route path="insights" element={<InsightsPage />} />
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </QueryClientProvider>
  );
}
