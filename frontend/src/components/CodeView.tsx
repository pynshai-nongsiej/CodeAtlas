import { useMemo, useState } from "react";
import { Highlight, themes } from "prism-react-renderer";
import { Check, Copy, WrapText } from "lucide-react";
import { cn } from "../lib/utils";
import { CopyButton } from "./ui";

const LANGUAGE_MAP: Record<string, string> = {
  typescript: "tsx",
  javascript: "jsx",
  jsx: "jsx",
  tsx: "tsx",
  python: "python",
  java: "java",
  c: "cpp",
  cpp: "cpp",
  csharp: "csharp",
  go: "go",
  php: "php",
  rust: "rust",
  ruby: "ruby",
  kotlin: "kotlin",
  swift: "swift",
  html: "markup",
  css: "css",
  scss: "css",
  json: "json",
  yaml: "yaml",
  yml: "yaml",
  markdown: "markdown",
  sql: "sql",
  shell: "bash",
  bash: "bash",
  dockerfile: "docker",
};

const syntaxTheme: typeof themes.vsDark = {
  ...themes.vsDark,
  plain: {
    color: "#c9d3df",
    backgroundColor: "transparent",
  },
  styles: [
    ...themes.vsDark.styles,
    { types: ["comment", "prolog", "doctype", "cdata"], style: { color: "#5c6a7a", fontStyle: "italic" as const } },
    { types: ["punctuation"], style: { color: "#8492a6" } },
    { types: ["keyword", "selector", "important", "atrule"], style: { color: "#b3a1f7" } },
    { types: ["function", "class-name"], style: { color: "#6fd3c7" } },
    { types: ["string", "char", "attr-value", "regex"], style: { color: "#a8d98a" } },
    { types: ["number", "boolean", "constant", "symbol"], style: { color: "#e7b87a" } },
    { types: ["operator", "entity", "url"], style: { color: "#8fb7d9" } },
    { types: ["tag", "attr-name", "property"], style: { color: "#7fb7e8" } },
  ],
};

export function CodeView({
  code,
  language,
  startLine = 1,
  highlight,
  className,
  maxHeight,
  showHeader = true,
  path,
  lineCount,
}: {
  code: string;
  language?: string | null;
  startLine?: number;
  highlight?: { start: number; end: number } | null;
  className?: string;
  maxHeight?: number | string;
  showHeader?: boolean;
  path?: string;
  lineCount?: number;
}) {
  const [wrap, setWrap] = useState(false);
  const [copied, setCopied] = useState(false);
  const prismLanguage = LANGUAGE_MAP[(language ?? "").toLowerCase()] ?? "plain";

  const lines = useMemo(() => code.replace(/\n$/, "").split("\n"), [code]);

  return (
    <div className={cn("overflow-hidden rounded-lg border border-line bg-[#0b0e12]", className)}>
      {showHeader && (
        <div className="flex items-center justify-between gap-2 border-b border-line bg-surface/60 px-3 py-1.5">
          <div className="flex min-w-0 items-center gap-2">
            <span className="mono truncate text-2xs text-muted">{path ?? language ?? "code"}</span>
            {lineCount !== undefined && (
              <span className="shrink-0 text-2xs text-faint">{lineCount} lines</span>
            )}
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setWrap((value) => !value)}
              title={wrap ? "Disable wrapping" : "Wrap lines"}
              className={cn(
                "inline-flex h-6 w-6 items-center justify-center rounded text-faint transition-colors hover:bg-raised hover:text-ink",
                wrap && "bg-raised text-accent",
              )}
            >
              <WrapText size={12} />
            </button>
            <button
              type="button"
              onClick={() => {
                void navigator.clipboard?.writeText(code);
                setCopied(true);
                window.setTimeout(() => setCopied(false), 1400);
              }}
              title="Copy code"
              className="inline-flex h-6 w-6 items-center justify-center rounded text-faint transition-colors hover:bg-raised hover:text-ink"
            >
              {copied ? <Check size={12} className="text-success" /> : <Copy size={12} />}
            </button>
          </div>
        </div>
      )}
      <div
        className="scrollbar-thin overflow-auto"
        style={{ maxHeight: maxHeight ?? "62vh" }}
      >
        <Highlight theme={syntaxTheme} code={code.replace(/\n$/, "")} language={prismLanguage}>
          {({ className: prismClass, style, tokens, getLineProps, getTokenProps }) => (
            <pre
              className={cn(prismClass, "mono min-w-full py-2 text-[12.5px] leading-[1.65]")}
              style={{ ...style, background: "transparent" }}
            >
              {tokens.map((line, index) => {
                const lineNumber = startLine + index;
                const isHighlighted =
                  highlight && lineNumber >= highlight.start && lineNumber <= highlight.end;
                return (
                  <div
                    key={index}
                    {...getLineProps({ line })}
                    className={cn(
                      "flex",
                      isHighlighted && "bg-accent/[0.07] shadow-[inset_2px_0_0_rgb(var(--accent))]",
                    )}
                  >
                    <span
                      className="sticky left-0 w-11 shrink-0 select-none bg-[#0b0e12] pr-3 text-right text-[11px] text-faint/70"
                      aria-hidden
                    >
                      {lineNumber}
                    </span>
                    <span className={cn("flex-1 px-3", wrap ? "whitespace-pre-wrap break-words" : "whitespace-pre")}>
                      {line.length === 0 ? "\u00a0" : line.map((token, tokenIndex) => (
                        <span key={tokenIndex} {...getTokenProps({ token })} />
                      ))}
                    </span>
                  </div>
                );
              })}
              <div className="h-1" />
            </pre>
          )}
        </Highlight>
      </div>
    </div>
  );
}

export function MiniCode({ code, maxLines = 6 }: { code: string; maxLines?: number }) {
  const lines = code.replace(/\n$/, "").split("\n").slice(0, maxLines);
  return (
    <pre className="mono overflow-hidden whitespace-pre-wrap break-words rounded-md bg-canvas px-3 py-2 text-[11px] leading-relaxed text-muted">
      {lines.join("\n")}
      {code.split("\n").length > maxLines ? "\n…" : ""}
    </pre>
  );
}

export { CopyButton };
