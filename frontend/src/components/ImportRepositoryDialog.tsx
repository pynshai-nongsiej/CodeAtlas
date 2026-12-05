import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FolderInput, GitBranch, Upload, FileArchive } from "lucide-react";
import {
  importGitRepository,
  importLocalRepository,
  uploadRepository,
} from "../lib/api";
import { Button, Dialog, Field, InlineError, Input, Segmented } from "./ui";
import { cn } from "../lib/utils";

type Tab = "git" | "zip" | "local";

export function ImportRepositoryDialog({
  open,
  onClose,
  initialTab = "git",
}: {
  open: boolean;
  onClose: () => void;
  initialTab?: Tab;
}) {
  const [tab, setTab] = useState<Tab>(initialTab);
  const [gitUrl, setGitUrl] = useState("");
  const [localPath, setLocalPath] = useState("");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: async () => {
      if (tab === "git") {
        if (!gitUrl.trim()) throw new Error("A Git repository URL is required.");
        return importGitRepository({ gitUrl: gitUrl.trim(), name: name.trim() || null });
      }
      if (tab === "local") {
        if (!localPath.trim()) throw new Error("An absolute local repository path is required.");
        return importLocalRepository({ path: localPath.trim(), name: name.trim() || null });
      }
      if (!file) throw new Error("Choose a ZIP archive to upload.");
      return uploadRepository(file, name.trim() || null);
    },
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["repositories"] });
      onClose();
      reset();
      navigate(`/r/${result.repository.id}/overview`);
    },
    onError: (mutationError) => {
      setError(mutationError instanceof Error ? mutationError.message : "Import failed.");
    },
  });

  const reset = () => {
    setGitUrl("");
    setLocalPath("");
    setName("");
    setFile(null);
    setError(null);
  };

  return (
    <Dialog
      open={open}
      onClose={() => {
        onClose();
        setError(null);
      }}
      title="Import a repository"
      description="CodeAtlas analyzes code locally. Imported sources are copied into the workspace and are never executed."
      width="max-w-xl"
    >
      <div className="space-y-4">
        <Segmented
          value={tab}
          onChange={(value) => {
            setTab(value);
            setError(null);
          }}
          options={[
            {
              value: "git",
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <GitBranch size={12} /> Git URL
                </span>
              ),
            },
            {
              value: "zip",
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <FileArchive size={12} /> ZIP archive
                </span>
              ),
            },
            {
              value: "local",
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <FolderInput size={12} /> Local path
                </span>
              ),
            },
          ]}
        />

        {tab === "git" && (
          <Field
            label="Git repository URL"
            hint="HTTPS or SSH URLs from GitHub, GitLab, or any public Git host. The clone depth is 1."
          >
            <Input
              autoFocus
              placeholder="https://github.com/owner/repository.git"
              value={gitUrl}
              onChange={(event) => setGitUrl(event.target.value)}
              onKeyDown={(event) => event.key === "Enter" && mutation.mutate()}
            />
          </Field>
        )}

        {tab === "zip" && (
          <div>
            <input
              ref={inputRef}
              type="file"
              accept=".zip,application/zip"
              className="hidden"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                const dropped = event.dataTransfer.files?.[0];
                if (dropped) setFile(dropped);
              }}
              className={cn(
                "flex w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed px-5 py-9 text-center transition-colors",
                dragging
                  ? "border-accent/60 bg-accent/5"
                  : "border-line-strong bg-canvas hover:border-accent/40 hover:bg-raised/40",
              )}
            >
              <Upload size={20} className="text-faint" />
              <div className="text-sm font-medium text-ink">
                {file ? file.name : "Drop a ZIP archive or browse"}
              </div>
              <div className="text-2xs text-faint">
                {file
                  ? `${(file.size / 1024 / 1024).toFixed(1)} MB · click to replace`
                  : "Maximum archive size is configured on the server (default 200 MB)"}
              </div>
            </button>
          </div>
        )}

        {tab === "local" && (
          <Field
            label="Absolute repository path"
            hint="The path must be readable by the CodeAtlas server process. Sources are copied, never executed."
          >
            <Input
              autoFocus
              placeholder="/Users/you/projects/my-app"
              value={localPath}
              onChange={(event) => setLocalPath(event.target.value)}
              onKeyDown={(event) => event.key === "Enter" && mutation.mutate()}
            />
          </Field>
        )}

        <Field label="Display name" hint="Optional. Defaults to the repository or archive name.">
          <Input
            placeholder="my-service"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>

        {error && <InlineError>{error}</InlineError>}

        <div className="flex items-center justify-between gap-3 border-t border-line pt-3">
          <p className="max-w-[260px] text-2xs leading-relaxed text-faint">
            Analysis starts automatically after import.
          </p>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button
              variant="primary"
              loading={mutation.isPending}
              onClick={() => {
                setError(null);
                mutation.mutate();
              }}
            >
              Import &amp; analyze
            </Button>
          </div>
        </div>
      </div>
    </Dialog>
  );
}

export type { Tab as ImportTab };
