import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import App from "../App";
import { RepositoriesPage } from "../pages/RepositoriesPage";
import type { Repository } from "../lib/types";

function mockFetchJson(payload: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => payload,
    }),
  );
}

describe("App routing and workspace shell", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the empty workspace state on root route", async () => {
    mockFetchJson([]);

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Your workspace is empty\./i)).toBeInTheDocument();
  });

  it("renders repository cards when repositories are returned", async () => {
    const sampleRepo: Repository = {
      id: "repo-1",
      name: "sample-api",
      sourceType: "local",
      sourceUrl: null,
      status: "completed",
      primaryLanguage: "python",
      languages: { python: 12 },
      frameworks: ["FastAPI"],
      fileCount: 12,
      directoryCount: 3,
      lineCount: 420,
      symbolCount: 48,
      endpointCount: 6,
      dependencyCount: 18,
      summary: "Sample FastAPI repository",
      description: null,
      excludedPatterns: [],
      importMetadata: {},
      lastAnalysisId: "run-1",
      lastAnalyzedAt: "2026-12-05T10:05:00Z",
      createdAt: "2026-12-05T10:00:00Z",
      updatedAt: "2026-12-05T10:05:00Z",
    };
    mockFetchJson([sampleRepo]);

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <RepositoriesPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("sample-api")).toBeInTheDocument();
    expect(screen.getByText("FastAPI")).toBeInTheDocument();
  });

  it("renders the 404 page for unknown routes", async () => {
    mockFetchJson([]);

    render(
      <MemoryRouter initialEntries={["/does-not-exist"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Page not found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Back to workspace/i })).toHaveAttribute("href", "/");
  });
});
