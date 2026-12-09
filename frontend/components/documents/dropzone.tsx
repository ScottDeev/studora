"use client";

import { FileUp } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";

import { MAX_UPLOAD_MB } from "@/lib/uploads/validate";
import { cn } from "@/lib/utils";

function hasFiles(event: DragEvent) {
  return event.dataTransfer.types.includes("Files");
}

/**
 * Drop PDFs here, or click (or press Enter) to choose them. `size="lg"` is the empty-course hero;
 * the default is the compact zone at the top of the sources rail.
 */
export function Dropzone({
  onFiles,
  size = "sm",
  className,
}: {
  onFiles: (files: File[]) => void;
  size?: "sm" | "lg";
  className?: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    const files = Array.from(event.dataTransfer.files);
    if (files.length) onFiles(files);
  }

  return (
    <button
      type="button"
      onClick={() => input.current?.click()}
      onDragEnter={(event) => hasFiles(event) && setDragging(true)}
      onDragOver={(event) => {
        if (!hasFiles(event)) return;
        event.preventDefault(); // allows the drop
        event.dataTransfer.dropEffect = "copy";
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
      }}
      onDrop={onDrop}
      data-dragging={dragging || undefined}
      className={cn(
        "group flex w-full flex-col items-center justify-center rounded-xl border border-dashed text-center transition-colors outline-none",
        "hover:border-primary/50 hover:bg-primary/[0.03] focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50",
        "data-dragging:border-primary data-dragging:bg-primary/5",
        size === "lg" ? "gap-3 px-6 py-14" : "gap-1.5 px-4 py-5",
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          "grid place-items-center rounded-lg bg-primary/10 text-primary transition-transform group-data-dragging:scale-110",
          size === "lg" ? "size-12" : "size-8",
        )}
      >
        <FileUp className={size === "lg" ? "size-6" : "size-4"} />
      </span>
      <span className={cn("font-medium", size === "lg" ? "text-base" : "text-sm")}>
        {dragging ? "Drop to upload" : size === "lg" ? "Drop your course PDFs here" : "Drop PDFs or browse"}
      </span>
      <span className="text-xs text-muted-foreground">
        {size === "lg" ? "or click to choose files. " : ""}Text PDFs up to {MAX_UPLOAD_MB} MB
      </span>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        multiple
        hidden
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          event.target.value = ""; // choosing the same file again still fires change
          if (files.length) onFiles(files);
        }}
      />
    </button>
  );
}
