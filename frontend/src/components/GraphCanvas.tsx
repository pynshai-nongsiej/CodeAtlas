import { useMemo } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { ExternalLink } from "lucide-react";
import type { GraphEdge, GraphNode } from "../lib/types";
import { cn, languageColor, layoutGraph } from "../lib/utils";

interface AtlasNodeData extends Record<string, unknown> {
  label: string;
  type: string;
  language: string | null;
  path: string | null;
  degree: number;
  dimmed?: boolean;
}

function AtlasNode({ data, selected }: NodeProps) {
  const node = data as AtlasNodeData;
  const color =
    node.type === "external"
      ? "#6b7684"
      : node.type === "symbol" || node.type === "function"
        ? "#a78bfa"
        : languageColor(node.language);

  return (
    <div
      className={cn(
        "group flex max-w-[190px] items-center gap-2 rounded-lg border bg-surface px-2.5 py-1.5 shadow-[0_8px_24px_rgba(0,0,0,0.35)] transition-all",
        selected
          ? "border-accent/70 bg-overlay shadow-[0_0_0_1px_rgba(56,214,190,0.35),0_10px_28px_rgba(0,0,0,0.5)]"
          : "border-line-strong hover:border-[#4a5766]",
        node.dimmed && "opacity-30",
      )}
    >
      <span
        className="h-6 w-1 shrink-0 rounded-full"
        style={{ backgroundColor: color }}
      />
      <div className="min-w-0">
        <div className="truncate text-[11px] font-medium leading-tight text-ink">
          {node.label}
        </div>
        <div className="mt-0.5 flex items-center gap-1.5">
          <span className="truncate text-[9px] uppercase tracking-wide text-faint">
            {node.type === "file" && node.path ? node.path.split("/").slice(0, -1).join("/") || "root" : node.type}
          </span>
          {node.degree > 0 && (
            <span className="shrink-0 rounded bg-raised px-1 text-[8px] text-muted">
              {node.degree}
            </span>
          )}
        </div>
      </div>
      {node.type === "external" && <ExternalLink size={10} className="shrink-0 text-faint" />}
      <Handle type="target" position={Position.Top} className="!h-1 !w-1 !border-0 !bg-line-strong" />
      <Handle type="source" position={Position.Bottom} className="!h-1 !w-1 !border-0 !bg-line-strong" />
      <Handle type="source" position={Position.Left} id="left" className="!h-1 !w-1 !border-0 !bg-line-strong" />
      <Handle type="target" position={Position.Right} id="right" className="!h-1 !w-1 !border-0 !bg-line-strong" />
    </div>
  );
}

const nodeTypes = { atlas: AtlasNode };

export function GraphCanvas({
  nodes,
  edges,
  height = 620,
  onNodeClick,
  selectedId,
  className,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  height?: number | string;
  onNodeClick?: (node: GraphNode | null) => void;
  selectedId?: string | null;
  className?: string;
}) {
  const flowNodes = useMemo<Node[]>(() => {
    const width = 1400;
    const heightValue = 900;
    const positions = layoutGraph(nodes, edges, width, heightValue);
    return nodes.map((node) => {
      const position = positions.get(node.id);
      return {
        id: node.id,
        type: "atlas",
        position: {
          x: (position?.x ?? 0) - 75,
          y: (position?.y ?? 0) - 18,
        },
        data: {
          label: node.label,
          type: node.type,
          language: node.language,
          path: node.path,
          degree: node.degree,
          dimmed: Boolean(selectedId) && selectedId !== node.id && !edges.some(
            (edge) =>
              (edge.source === selectedId && edge.target === node.id) ||
              (edge.target === selectedId && edge.source === node.id),
          ),
        } satisfies AtlasNodeData,
      };
    });
  }, [nodes, edges, selectedId]);

  const flowEdges = useMemo<Edge[]>(() => {
    const seen = new Set<string>();
    return edges
      .filter((edge) => {
        const key = `${edge.source}->${edge.target}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })
      .map((edge) => {
        const isExternal = edge.type === "external";
        const isCycle = edge.type === "cycle";
        const highlighted = selectedId && (edge.source === selectedId || edge.target === selectedId);
        return {
          id: edge.id,
          source: edge.source,
          target: edge.target,
          label: edge.label ?? undefined,
          animated: false,
          style: {
            stroke: isCycle
              ? "rgba(244,113,120,0.55)"
              : highlighted
                ? "rgba(56,214,190,0.8)"
                : isExternal
                  ? "rgba(107,118,132,0.4)"
                  : "rgba(71,82,95,0.55)",
            strokeWidth: highlighted ? 1.8 : 1,
            strokeDasharray: isExternal ? "4 4" : undefined,
          },
          labelStyle: { fill: "#7d8a99", fontSize: 9 },
          labelBgStyle: { fill: "#0d1014", fillOpacity: 0.85 },
          labelBgPadding: [4, 2] as [number, number],
          markerEnd: {
            type: "arrowclosed" as const,
            color: isCycle ? "rgba(244,113,120,0.6)" : "rgba(91,102,114,0.7)",
            width: 12,
            height: 12,
          },
        };
      });
  }, [edges, selectedId]);

  return (
    <div
      className={cn("relative overflow-hidden rounded-xl border border-line bg-canvas", className)}
      style={{ height }}
    >
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.22, maxZoom: 1.1 }}
        minZoom={0.08}
        maxZoom={2}
        proOptions={{ hideAttribution: true }}
        onNodeClick={(_, node) => {
          const source = nodes.find((item) => item.id === node.id) ?? null;
          onNodeClick?.(source);
        }}
        onPaneClick={() => onNodeClick?.(null)}
        nodesDraggable
        nodesConnectable={false}
        edgesFocusable={false}
        elementsSelectable
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="#1b2027" />
        <Controls showInteractive={false} position="bottom-left" />
        {nodes.length < 260 && (
          <MiniMap
            pannable
            zoomable
            position="bottom-right"
            nodeColor={(node) => {
              const data = node.data as AtlasNodeData;
              return data.type === "external"
                ? "#3a424c"
                : languageColor(data.language);
            }}
            maskColor="rgba(9,11,14,0.82)"
            style={{ background: "#0d1014", width: 130, height: 90 }}
          />
        )}
      </ReactFlow>
      {nodes.length === 0 && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="rounded-lg border border-dashed border-line-strong bg-surface/80 px-5 py-3 text-xs text-faint">
            No nodes match the current filters.
          </div>
        </div>
      )}
    </div>
  );
}
