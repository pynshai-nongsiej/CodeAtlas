import { useMemo, useState } from "react";
import {
  ChevronRight,
  File,
  FileCode2,
  FileJson,
  FileText,
  Folder,
  FolderOpen,
  Image,
  Lock,
  Settings2,
} from "lucide-react";
import type { FileNode } from "../lib/types";
import { cn, formatCompact, languageColor } from "../lib/utils";

function fileIcon(node: FileNode) {
  if (node.name.startsWith(".") || node.name.includes("lock")) return Lock;
  if (node.extension === "json") return FileJson;
  if (["md", "mdx", "txt", "rst"].includes(node.extension ?? "")) return FileText;
  if (["png", "jpg", "jpeg", "svg", "gif", "webp", "ico"].includes(node.extension ?? "")) return Image;
  if (["yml", "yaml", "toml", "ini", "cfg", "env"].includes(node.extension ?? "")) return Settings2;
  return FileCode2;
}

export function filterTree(nodes: FileNode[], query: string): FileNode[] {
  const term = query.trim().toLowerCase();
  if (!term) return nodes;
  const walk = (node: FileNode): FileNode | null => {
    if (node.type === "file") {
      return node.path.toLowerCase().includes(term) ? node : null;
    }
    const children = node.children.map(walk).filter((child): child is FileNode => Boolean(child));
    return children.length > 0 ? { ...node, children } : null;
  };
  return nodes.map(walk).filter((node): node is FileNode => Boolean(node));
}

export function FileExplorer({
  nodes,
  selectedFileId,
  onSelect,
  className,
  emptyLabel = "No files",
}: {
  nodes: FileNode[];
  selectedFileId?: string | null;
  onSelect: (node: FileNode) => void;
  className?: string;
  emptyLabel?: string;
}) {
  if (nodes.length === 0) {
    return <div className="px-3 py-6 text-center text-xs text-faint">{emptyLabel}</div>;
  }
  return (
    <div className={cn("select-none py-1", className)}>
      {nodes.map((node) => (
        <TreeNode
          key={node.path}
          node={node}
          depth={0}
          selectedFileId={selectedFileId}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}

function TreeNode({
  node,
  depth,
  selectedFileId,
  onSelect,
}: {
  node: FileNode;
  depth: number;
  selectedFileId?: string | null;
  onSelect: (node: FileNode) => void;
}) {
  const [open, setOpen] = useState(depth < 1);
  const isDirectory = node.type === "directory";
  const Icon = isDirectory ? (open ? FolderOpen : Folder) : fileIcon(node);
  const color = isDirectory ? undefined : languageColor(node.language);
  const selected = !isDirectory && node.fileId === selectedFileId;

  return (
    <div>
      <button
        type="button"
        onClick={() => (isDirectory ? setOpen((value) => !value) : onSelect(node))}
        className={cn(
          "group flex w-full items-center gap-1.5 rounded-md py-[3px] pr-2 text-left text-xs transition-colors",
          selected ? "bg-accent/10 text-ink" : "text-muted hover:bg-raised hover:text-ink",
        )}
        style={{ paddingLeft: 8 + depth * 12 }}
      >
        {isDirectory ? (
          <ChevronRight
            size={12}
            className={cn("shrink-0 text-faint transition-transform", open && "rotate-90")}
          />
        ) : (
          <span className="w-3 shrink-0" />
        )}
        <Icon size={13} className="shrink-0" style={color ? { color } : undefined} />
        <span className="truncate">{node.name}</span>
        {selected && <span className="ml-auto h-1 w-1 shrink-0 rounded-full bg-accent" />}
        {!isDirectory && node.lineCount ? (
          <span
            className={cn(
              "ml-auto shrink-0 text-2xs tabular-nums text-faint/70",
              selected && "hidden",
            )}
          >
            {formatCompact(node.lineCount)}
          </span>
        ) : null}
      </button>
      {isDirectory && open && (
        <div>
          {node.children.map((child) => (
            <TreeNode
              key={child.path}
              node={child}
              depth={depth + 1}
              selectedFileId={selectedFileId}
              onSelect={onSelect}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function useFilteredTree(nodes: FileNode[], query: string) {
  return useMemo(() => filterTree(nodes, query), [nodes, query]);
}
