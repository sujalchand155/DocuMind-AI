"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { AlertCircle, CheckCircle2, FileUp, Loader2, X } from "lucide-react";
import type { UploadState } from "@/hooks/useDocuments";
import { cn } from "@/lib/utils";

interface UploadDropzoneProps {
  uploadState: UploadState;
  onFilesSelected: (files: FileList | File[]) => void;
  onDismissError: () => void;
}

export function UploadDropzone({
  uploadState,
  onFilesSelected,
  onDismissError,
}: UploadDropzoneProps) {
  const [isDragging, setIsDragging] = React.useState(false);
  const inputRef = React.useRef<HTMLInputElement>(null);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!uploadState.isUploading) setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (uploadState.isUploading) return;
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      onFilesSelected(e.dataTransfer.files);
    }
  };

  return (
    <div className="space-y-2">
      <motion.div
        whileHover={uploadState.isUploading ? undefined : { scale: 1.01 }}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !uploadState.isUploading && inputRef.current?.click()}
        className={cn(
          "group relative rounded-xl border border-dashed p-3.5 text-center transition-all cursor-pointer",
          isDragging
            ? "border-indigo-400 bg-indigo-500/15 shadow-lg shadow-indigo-500/10"
            : "border-white/15 bg-white/[0.02] hover:border-indigo-500/50 hover:bg-indigo-500/[0.05]",
          uploadState.isUploading && "pointer-events-none opacity-90"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          multiple
          className="hidden"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              onFilesSelected(e.target.files);
              e.target.value = "";
            }
          }}
        />

        {uploadState.isUploading ? (
          <div className="space-y-2 text-left">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="flex items-center gap-1.5 font-medium text-indigo-300 truncate">
                <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" />
                <span className="truncate">
                  {uploadState.stage === "indexing"
                    ? "Embedding & indexing..."
                    : "Uploading..."}
                </span>
              </span>
              <span className="font-mono text-[11px] text-zinc-400">
                {uploadState.progress}%
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
              <motion.div
                className="h-full rounded-full bg-gradient-to-r from-blue-500 to-violet-500"
                initial={{ width: 0 }}
                animate={{ width: `${uploadState.progress}%` }}
                transition={{ ease: "easeOut", duration: 0.2 }}
              />
            </div>
            {uploadState.filename && (
              <p className="truncate text-[11px] text-zinc-400">
                {uploadState.filename}
              </p>
            )}
          </div>
        ) : (
          <div className="flex flex-col items-center gap-1.5 py-1">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500/20 to-violet-500/20 border border-indigo-500/25 text-indigo-300 group-hover:scale-105 transition-transform">
              <FileUp className="h-4 w-4" />
            </div>
            <p className="text-xs font-medium text-zinc-200">
              Drop PDF, DOCX, or TXT
            </p>
            <p className="text-[11px] text-zinc-500">
              or click to browse (max 25 MB)
            </p>
          </div>
        )}
      </motion.div>

      {uploadState.error && (
        <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-400 mt-0.5" />
          <span className="flex-1 leading-relaxed">{uploadState.error}</span>
          <button
            type="button"
            onClick={onDismissError}
            aria-label="Dismiss upload error"
            className="text-red-300/70 hover:text-red-100 cursor-pointer"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {!uploadState.isUploading &&
        !uploadState.error &&
        uploadState.progress === 100 && (
          <div className="flex items-center gap-1.5 rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1.5 text-[11px] text-emerald-300">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
            <span>Document indexed into ChromaDB</span>
          </div>
        )}
    </div>
  );
}
