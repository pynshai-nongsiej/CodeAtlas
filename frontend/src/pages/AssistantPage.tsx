import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUp,
  Bot,
  BrainCircuit,
  ChevronRight,
  CircleDot,
  FileCode2,
  MessageSquare,
  Plus,
  Send,
  Settings,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import {
  deleteConversation,
  getAssistantStatus,
  getConversation,
  getFile,
  getSymbol,
  listConversations,
  sendChat,
} from "../lib/api";
import { useRepository } from "../context/RepositoryContext";
import type { Citation, ConversationMessage } from "../lib/types";
import { cn, formatNumber, relativeTime } from "../lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  IconButton,
  Kbd,
  LoadingState,
  Spinner,
  Textarea,
} from "../components/ui";

const STARTERS = [
  "What are the main entry points of this repository?",
  "How is the data layer organized?",
  "Which files depend on the API layer?",
  "Where is authentication or input validation handled?",
  "What would be affected by changing the user model?",
];

export function AssistantPage() {
  const { repositoryId, repository } = useRepository();
  const [searchParams, setSearchParams] = useSearchParams();
  const [conversationId, setConversationId] = useState<string | null>(
    searchParams.get("conversation"),
  );
  const [message, setMessage] = useState("");
  const [pendingMessage, setPendingMessage] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const contextSymbolId = searchParams.get("symbol");
  const contextFileId = searchParams.get("file");

  const statusQuery = useQuery({
    queryKey: ["assistant-status", repositoryId],
    queryFn: () => getAssistantStatus(repositoryId),
  });

  const conversationsQuery = useQuery({
    queryKey: ["conversations", repositoryId],
    queryFn: () => listConversations(repositoryId),
  });

  const detailQuery = useQuery({
    queryKey: ["conversation", repositoryId, conversationId],
    queryFn: () => getConversation(repositoryId, conversationId!),
    enabled: Boolean(conversationId),
  });

  const contextSymbolQuery = useQuery({
    queryKey: ["symbol", repositoryId, contextSymbolId],
    queryFn: () => getSymbol(repositoryId, contextSymbolId!),
    enabled: Boolean(contextSymbolId),
  });

  const contextFileQuery = useQuery({
    queryKey: ["file", repositoryId, contextFileId],
    queryFn: () => getFile(repositoryId, contextFileId!),
    enabled: Boolean(contextFileId),
  });

  const chatMutation = useMutation({
    mutationFn: (content: string) =>
      sendChat(repositoryId, {
        message: content,
        conversationId,
        context:
          contextSymbolId || contextFileId
            ? { symbolId: contextSymbolId, fileId: contextFileId }
            : null,
      }),
    onMutate: (content) => {
      setPendingMessage(content);
      setMessage("");
    },
    onSuccess: (response) => {
      setConversationId(response.conversationId);
      setPendingMessage(null);
      void queryClient.invalidateQueries({ queryKey: ["conversations", repositoryId] });
      void queryClient.invalidateQueries({
        queryKey: ["conversation", repositoryId, response.conversationId],
      });
      const next = new URLSearchParams(searchParams);
      next.set("conversation", response.conversationId);
      setSearchParams(next, { replace: true });
    },
    onError: () => setPendingMessage(null),
  });

  const removeMutation = useMutation({
    mutationFn: (id: string) => deleteConversation(repositoryId, id),
    onSuccess: (_, id) => {
      if (conversationId === id) {
        setConversationId(null);
        const next = new URLSearchParams(searchParams);
        next.delete("conversation");
        setSearchParams(next, { replace: true });
      }
      void queryClient.invalidateQueries({ queryKey: ["conversations", repositoryId] });
    },
  });

  const messages = detailQuery.data?.messages ?? [];
  const status = statusQuery.data;

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages.length, pendingMessage]);

  const startNewChat = () => {
    setConversationId(null);
    setPendingMessage(null);
    const next = new URLSearchParams(searchParams);
    next.delete("conversation");
    setSearchParams(next, { replace: true });
    textareaRef.current?.focus();
  };

  const submit = () => {
    const content = message.trim();
    if (!content || chatMutation.isPending) return;
    chatMutation.mutate(content);
  };

  return (
    <div className="flex h-full min-h-0">
      <aside className="hidden w-[260px] shrink-0 flex-col border-r border-line bg-[#0a0c0f] md:flex">
        <div className="border-b border-line p-3">
          <Button
            size="sm"
            variant="secondary"
            icon={<Plus size={13} />}
            className="w-full"
            onClick={startNewChat}
          >
            New conversation
          </Button>
        </div>
        <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto p-1.5">
          {conversationsQuery.isLoading && (
            <div className="flex justify-center py-6">
              <Spinner />
            </div>
          )}
          {conversationsQuery.data?.length === 0 && (
            <div className="px-3 py-6 text-center text-2xs text-faint">
              No conversations yet. Ask a question to start one.
            </div>
          )}
          {conversationsQuery.data?.map((conversation) => (
            <div
              key={conversation.id}
              className={cn(
                "group relative rounded-md transition-colors",
                conversation.id === conversationId ? "bg-raised" : "hover:bg-surface",
              )}
            >
              <button
                onClick={() => {
                  setConversationId(conversation.id);
                  setPendingMessage(null);
                  const next = new URLSearchParams(searchParams);
                  next.set("conversation", conversation.id);
                  setSearchParams(next, { replace: true });
                }}
                className="w-full px-2.5 py-2 text-left"
              >
                <div className="flex items-center gap-1.5">
                  <MessageSquare size={11} className="shrink-0 text-faint" />
                  <span className="truncate text-xs text-ink">{conversation.title}</span>
                </div>
                <div className="mt-1 flex items-center gap-1.5 pl-4 text-2xs text-faint">
                  <span>{conversation.messageCount} msgs</span>
                  <span>·</span>
                  <span>{relativeTime(conversation.updatedAt)}</span>
                </div>
              </button>
              <button
                onClick={() => removeMutation.mutate(conversation.id)}
                className="absolute right-1.5 top-1.5 hidden rounded p-1 text-faint hover:bg-danger/10 hover:text-danger group-hover:block"
                aria-label="Delete conversation"
              >
                <Trash2 size={11} />
              </button>
            </div>
          ))}
        </div>
        <div className="border-t border-line p-2.5">
          <Link
            to="/settings"
            className="flex items-center gap-2 rounded-md px-2 py-1.5 text-2xs text-faint transition-colors hover:bg-raised hover:text-muted"
          >
            <Settings size={12} /> AI provider settings
          </Link>
        </div>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Sparkles size={15} className="text-accent" />
              Repository assistant
              {status && (
                <Badge tone={status.configured ? "accent" : "outline"}>
                  {status.configured ? `${status.provider} · ${status.model ?? "default"}` : "grounded offline mode"}
                </Badge>
              )}
            </div>
            <div className="mt-0.5 text-2xs text-faint">
              Answers cite indexed files and symbols. AI synthesis is optional; evidence retrieval always works.
            </div>
          </div>
          <div className="flex items-center gap-2">
            {status && (
              <span className="hidden items-center gap-1.5 text-2xs text-faint sm:flex">
                <CircleDot size={10} className={status.configured ? "text-success" : "text-warning"} />
                {status.embeddingsConfigured
                  ? `${formatNumber(status.embeddingCount)} embeddings`
                  : "lexical retrieval"}
              </span>
            )}
            <IconButton label="New conversation" onClick={startNewChat} className="md:hidden">
              <Plus size={15} />
            </IconButton>
          </div>
        </div>

        {statusQuery.isLoading && <LoadingState className="flex-1" label="Checking assistant…" />}
        {statusQuery.error && <ErrorState error={statusQuery.error} className="m-5" />}

        <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-3xl px-4 py-5">
            {!status?.configured && (
              <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-warning/20 bg-warning/[0.04] px-3.5 py-2.5">
                <BrainCircuit size={15} className="mt-0.5 shrink-0 text-warning" />
                <div className="text-2xs leading-relaxed text-muted">
                  <span className="font-medium text-warning">No AI provider configured.</span>{" "}
                  CodeAtlas will retrieve relevant symbols and files and answer with grounded,
                  template-based summaries. To enable natural-language synthesis, configure Ollama or
                  OpenAI in <Link to="/settings" className="text-accent hover:underline">Settings</Link>.
                </div>
              </div>
            )}

            {(contextSymbolQuery.data || contextFileQuery.data) && (
              <div className="mb-4 flex flex-wrap items-center gap-2 rounded-lg border border-accent/20 bg-accent/[0.04] px-3 py-2 text-2xs text-accent">
                <CircleDot size={11} />
                Context attached:
                {contextSymbolQuery.data && (
                  <span className="mono rounded bg-accent/10 px-1.5 py-0.5">{contextSymbolQuery.data.name}</span>
                )}
                {contextFileQuery.data && (
                  <span className="mono rounded bg-accent/10 px-1.5 py-0.5">{contextFileQuery.data.path}</span>
                )}
                <button
                  onClick={() => {
                    const next = new URLSearchParams(searchParams);
                    next.delete("symbol");
                    next.delete("file");
                    setSearchParams(next, { replace: true });
                  }}
                  className="ml-auto text-accent/70 hover:text-accent"
                  aria-label="Remove context"
                >
                  <X size={12} />
                </button>
              </div>
            )}

            {messages.length === 0 && !pendingMessage && (
              <div className="py-6 text-center">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-accent/25 bg-gradient-to-br from-accent/15 to-violet/10">
                  <Sparkles size={20} className="text-accent" />
                </div>
                <h2 className="mt-3 text-base font-semibold text-ink">
                  Ask about {repository.name}
                </h2>
                <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-muted">
                  Questions are answered from retrieved source files and symbols. Every response
                  includes citations so you can verify the evidence.
                </p>
                <div className="mx-auto mt-5 grid max-w-xl gap-2 sm:grid-cols-2">
                  {STARTERS.map((starter) => (
                    <button
                      key={starter}
                      onClick={() => {
                        setMessage(starter);
                        textareaRef.current?.focus();
                      }}
                      className="flex items-start gap-2 rounded-lg border border-line bg-surface px-3 py-2.5 text-left text-2xs leading-relaxed text-muted transition-colors hover:border-accent/30 hover:text-ink"
                    >
                      <ChevronRight size={11} className="mt-0.5 shrink-0 text-faint" />
                      {starter}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-5">
              {messages.map((item) => (
                <ChatMessage key={item.id} message={item} repositoryId={repositoryId} />
              ))}
              {pendingMessage && (
                <>
                  <ChatMessage
                    message={{
                      id: "pending-user",
                      role: "user",
                      content: pendingMessage,
                      citations: [],
                      uncertain: false,
                      createdAt: new Date().toISOString(),
                      provider: null,
                      model: null,
                    }}
                    repositoryId={repositoryId}
                  />
                  <div className="flex items-start gap-3">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-accent/25 bg-accent/10">
                      <Bot size={13} className="text-accent" />
                    </div>
                    <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2.5 text-2xs text-muted">
                      <Spinner size={12} /> Retrieving evidence and composing an answer…
                    </div>
                  </div>
                </>
              )}
            </div>

            {detailQuery.isFetching && messages.length > 0 && (
              <div className="mt-4 flex items-center justify-center gap-2 text-2xs text-faint">
                <Spinner size={11} /> Refreshing conversation…
              </div>
            )}

            {chatMutation.error && (
              <div className="mt-4">
                <ErrorState error={chatMutation.error} />
              </div>
            )}
          </div>
        </div>

        <div className="border-t border-line bg-[#0a0c0f] px-4 py-3">
          <div className="mx-auto max-w-3xl">
            <div className="relative rounded-xl border border-line-strong bg-surface px-3 py-2 focus-within:border-accent/50 focus-within:ring-2 focus-within:ring-accent/10">
              <Textarea
                ref={textareaRef}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    submit();
                  }
                }}
                placeholder="Ask about architecture, dependencies, APIs or impact…"
                rows={2}
                className="min-h-[52px] resize-none border-0 bg-transparent px-0.5 py-1 text-[13px] focus:ring-0"
              />
              <div className="mt-1 flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-2xs text-faint">
                  <Kbd>↵</Kbd> send · <Kbd>⇧↵</Kbd> newline
                </span>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!message.trim() || chatMutation.isPending}
                  onClick={submit}
                  icon={
                    chatMutation.isPending ? (
                      <Spinner size={12} className="text-[#05231e]" />
                    ) : (
                      <Send size={12} />
                    )
                  }
                >
                  Send
                </Button>
              </div>
            </div>
            <div className="mt-2 flex items-center justify-between text-2xs text-faint">
              <span className="inline-flex items-center gap-1">
                <ArrowUp size={10} /> Answers are grounded in {formatNumber(repository.fileCount)} indexed files.
              </span>
              <Link to="/settings" className="hover:text-accent">
                Configure AI
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function ChatMessage({
  message,
  repositoryId,
}: {
  message: ConversationMessage;
  repositoryId: string;
}) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex items-start gap-3", isUser && "flex-row-reverse")}>
      <div
        className={cn(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border",
          isUser
            ? "border-line-strong bg-raised text-muted"
            : "border-accent/25 bg-accent/10 text-accent",
        )}
      >
        {isUser ? <User size={13} /> : <Bot size={13} />}
      </div>
      <div className={cn("min-w-0 max-w-[calc(100%-2.5rem)]", isUser && "text-right")}>
        <div
          className={cn(
            "inline-block rounded-xl border px-3.5 py-2.5 text-left",
            isUser
              ? "border-line-strong bg-raised text-ink"
              : "border-line bg-surface text-muted",
          )}
        >
          <div className="whitespace-pre-wrap text-[12.5px] leading-relaxed">{message.content}</div>
          {!isUser && message.citations.length > 0 && (
            <div className="mt-3 border-t border-line pt-2.5">
              <div className="mb-1.5 flex items-center gap-1.5 text-2xs uppercase tracking-wide text-faint">
                <FileCode2 size={10} /> Sources · {message.citations.length}
              </div>
              <div className="space-y-1">
                {message.citations.map((citation, index) => (
                  <CitationRow
                    key={index}
                    citation={citation}
                    repositoryId={repositoryId}
                    index={index + 1}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
        <div
          className={cn(
            "mt-1 flex items-center gap-2 text-2xs text-faint/80",
            isUser ? "justify-end" : "justify-start",
          )}
        >
          <span>{relativeTime(message.createdAt)}</span>
          {!isUser && message.provider && <span>· {message.provider}</span>}
          {!isUser && message.uncertain && (
            <span className="text-warning">· limited evidence</span>
          )}
        </div>
      </div>
    </div>
  );
}

function CitationRow({
  citation,
  repositoryId,
  index,
}: {
  citation: Citation;
  repositoryId: string;
  index: number;
}) {
  return (
    <Link
      to={
        citation.fileId
          ? `/r/${repositoryId}/files?file=${citation.fileId}&line=${citation.startLine}`
          : "#"
      }
      className="flex items-start gap-2 rounded-md border border-line bg-canvas px-2 py-1.5 transition-colors hover:border-line-strong"
    >
      <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded bg-raised text-[9px] text-faint">
        {index}
      </span>
      <div className="min-w-0 flex-1">
        <div className="mono truncate text-2xs text-muted">{citation.path}</div>
        <div className="mt-0.5 text-2xs text-faint">
          lines {citation.startLine}–{citation.endLine}
          {citation.symbol ? ` · ${citation.symbol}` : ""}
        </div>
        {citation.snippet && (
          <pre className="mono mt-1 line-clamp-2 overflow-hidden whitespace-pre-wrap break-words text-[10px] leading-relaxed text-faint/90">
            {citation.snippet}
          </pre>
        )}
      </div>
    </Link>
  );
}
