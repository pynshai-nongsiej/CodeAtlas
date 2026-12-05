import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "0";
  if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}m`;
  if (Math.abs(value) >= 10_000) return `${(value / 1000).toFixed(1)}k`;
  return value.toLocaleString("en-US");
}

export function formatCompact(value: number | null | undefined): string {
  if (!value) return "0";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return String(value);
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const exponent = Math.min(
    Math.floor(Math.log(bytes) / Math.log(1024)),
    units.length - 1,
  );
  const value = bytes / Math.pow(1024, exponent);
  return `${value >= 10 || exponent === 0 ? Math.round(value) : value.toFixed(1)} ${units[exponent]}`;
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "—";
  if (ms < 1000) return `${Math.round(ms)}ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`;
  return `${(ms / 60_000).toFixed(1)}m`;
}

export function relativeTime(value: string | null | undefined): string {
  if (!value) return "never";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "unknown";
  const diff = Date.now() - date.getTime();
  const seconds = Math.round(diff / 1000);
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days}d ago`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "unknown";
  return date.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function percent(part: number, total: number): number {
  if (!total) return 0;
  return Math.round((part / total) * 1000) / 10;
}

export const LANGUAGE_COLORS: Record<string, string> = {
  python: "#4b8bbe",
  typescript: "#3178c6",
  javascript: "#e8d44d",
  tsx: "#61dafb",
  jsx: "#61dafb",
  java: "#e76f00",
  c: "#a8b9cc",
  cpp: "#00599c",
  "c++": "#00599c",
  csharp: "#68217a",
  go: "#00add8",
  php: "#777bb4",
  rust: "#dea584",
  ruby: "#cc342d",
  kotlin: "#7f52ff",
  swift: "#f05138",
  html: "#e34c26",
  css: "#563d7c",
  scss: "#c6538c",
  json: "#cbcb41",
  yaml: "#cb171e",
  markdown: "#519aba",
  sql: "#e38c00",
  shell: "#89e051",
  dockerfile: "#384d54",
  vue: "#41b883",
  svelte: "#ff3e00",
};

export function languageColor(language: string | null | undefined): string {
  if (!language) return "#5b6672";
  return LANGUAGE_COLORS[language.toLowerCase()] ?? "#5b6672";
}

export const SEVERITY_STYLES: Record<string, { label: string; className: string; dot: string }> = {
  error: {
    label: "Error",
    className: "border-danger/30 bg-danger/10 text-danger",
    dot: "bg-danger",
  },
  warning: {
    label: "Warning",
    className: "border-warning/30 bg-warning/10 text-warning",
    dot: "bg-warning",
  },
  info: {
    label: "Info",
    className: "border-accent/30 bg-accent/10 text-accent",
    dot: "bg-accent",
  },
  critical: {
    label: "Critical",
    className: "border-danger/30 bg-danger/10 text-danger",
    dot: "bg-danger",
  },
};

export function severityStyle(severity: string | null | undefined) {
  return SEVERITY_STYLES[(severity ?? "info").toLowerCase()] ?? SEVERITY_STYLES.info;
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return "Unknown";
  return value
    .replace(/[_-]/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function pluralize(count: number, singular: string, plural?: string): string {
  return count === 1 ? singular : (plural ?? `${singular}s`);
}

export function truncate(value: string, length = 80): string {
  return value.length > length ? `${value.slice(0, length - 1)}…` : value;
}

export function dirname(path: string): string {
  const index = path.lastIndexOf("/");
  return index === -1 ? "" : path.slice(0, index);
}

export function basename(path: string): string {
  const index = path.lastIndexOf("/");
  return index === -1 ? path : path.slice(index + 1);
}

export function extensionOf(path: string): string {
  const name = basename(path);
  const index = name.lastIndexOf(".");
  return index === -1 ? "" : name.slice(index + 1);
}

export function copyToClipboard(text: string) {
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
  const textarea = document.createElement("textarea");
  textarea.value = text;
  document.body.appendChild(textarea);
  textarea.select();
  document.execCommand("copy");
  document.body.removeChild(textarea);
  return Promise.resolve();
}

export function statusTone(status: string | null | undefined): {
  label: string;
  className: string;
  dot: string;
} {
  switch (status) {
    case "completed":
      return {
        label: "Ready",
        className: "border-success/30 bg-success/10 text-success",
        dot: "bg-success",
      };
    case "completed_with_warnings":
      return {
        label: "Ready · warnings",
        className: "border-warning/30 bg-warning/10 text-warning",
        dot: "bg-warning",
      };
    case "running":
      return {
        label: "Analyzing",
        className: "border-accent/30 bg-accent/10 text-accent",
        dot: "bg-accent animate-pulse",
      };
    case "pending":
      return {
        label: "Queued",
        className: "border-line-strong bg-raised text-muted",
        dot: "bg-muted animate-pulse",
      };
    case "failed":
      return {
        label: "Failed",
        className: "border-danger/30 bg-danger/10 text-danger",
        dot: "bg-danger",
      };
    default:
      return {
        label: titleCase(status),
        className: "border-line bg-raised text-muted",
        dot: "bg-muted",
      };
  }
}

/** Deterministic layout for graph nodes. */
export interface PositionedNode {
  id: string;
  x: number;
  y: number;
  degree: number;
}

export function layoutGraph(
  nodes: Array<{ id: string; degree?: number; type?: string }>,
  edges: Array<{ source: string; target: string }>,
  width = 1200,
  height = 760,
): Map<string, PositionedNode> {
  const positions = new Map<string, PositionedNode>();
  if (nodes.length === 0) return positions;

  const degrees = new Map<string, number>();
  nodes.forEach((node) => degrees.set(node.id, node.degree ?? 0));

  const adjacency = new Map<string, string[]>();
  const add = (a: string, b: string) => {
    const list = adjacency.get(a) ?? [];
    list.push(b);
    adjacency.set(a, list);
  };
  edges.forEach((edge) => {
    if (degrees.has(edge.source) && degrees.has(edge.target)) {
      add(edge.source, edge.target);
      add(edge.target, edge.source);
    }
  });

  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) * 0.34;

  // Seed on a golden-angle spiral sorted by degree so hubs start central.
  const sorted = [...nodes].sort((a, b) => (b.degree ?? 0) - (a.degree ?? 0));
  sorted.forEach((node, index) => {
    const angle = index * 2.399963;
    const r = radius * Math.sqrt((index + 1) / sorted.length);
    positions.set(node.id, {
      id: node.id,
      x: cx + Math.cos(angle) * r,
      y: cy + Math.sin(angle) * r,
      degree: node.degree ?? 0,
    });
  });

  const nodeCount = nodes.length;
  const iterations = nodeCount > 160 ? 60 : nodeCount > 80 ? 110 : 170;
  const repulsion = nodeCount > 120 ? 5200 : 9000;
  const springLength = nodeCount > 120 ? 90 : 130;

  for (let step = 0; step < iterations; step += 1) {
    const alpha = 1 - step / iterations;
    const forces = new Map<string, { x: number; y: number }>();
    positions.forEach((_, id) => forces.set(id, { x: 0, y: 0 }));

    for (let i = 0; i < nodeCount; i += 1) {
      const a = positions.get(nodes[i].id)!;
      for (let j = i + 1; j < nodeCount; j += 1) {
        const b = positions.get(nodes[j].id)!;
        let dx = a.x - b.x;
        let dy = a.y - b.y;
        let distSq = dx * dx + dy * dy;
        if (distSq < 1) {
          dx = (i - j) * 0.5 + 0.1;
          dy = (j - i) * 0.3 + 0.1;
          distSq = dx * dx + dy * dy;
        }
        const dist = Math.sqrt(distSq);
        const force = repulsion / distSq;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        const fa = forces.get(nodes[i].id)!;
        const fb = forces.get(nodes[j].id)!;
        fa.x += fx;
        fa.y += fy;
        fb.x -= fx;
        fb.y -= fy;
      }
    }

    adjacency.forEach((neighbors, sourceId) => {
      const source = positions.get(sourceId);
      if (!source) return;
      neighbors.forEach((targetId) => {
        const target = positions.get(targetId);
        if (!target) return;
        const dx = target.x - source.x;
        const dy = target.y - source.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const force = (dist - springLength) * 0.012;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        const fs = forces.get(sourceId)!;
        const ft = forces.get(targetId)!;
        fs.x += fx;
        fs.y += fy;
        ft.x -= fx;
        ft.y -= fy;
      });
    });

    positions.forEach((node, id) => {
      const force = forces.get(id)!;
      const centerDx = cx - node.x;
      const centerDy = cy - node.y;
      node.x += (force.x + centerDx * 0.0022) * alpha;
      node.y += (force.y + centerDy * 0.0022) * alpha;
      const margin = 60;
      node.x = Math.max(margin, Math.min(width - margin, node.x));
      node.y = Math.max(margin, Math.min(height - margin, node.y));
    });
  }

  return positions;
}
