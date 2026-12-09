"use client";

import { CircleCheck, CircleX, Clock, FileText, Loader2, MoreHorizontal, RotateCw, Trash2, X } from "lucide-react";
import { useState } from "react";

import { useUploadManager } from "@/components/documents/upload-provider";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Progress } from "@/components/ui/progress";
import { useDeleteDocument } from "@/hooks/use-documents";
import type { StudyDocument } from "@/lib/api/schemas";
import { formatBytes, plural } from "@/lib/format";
import type { Upload } from "@/lib/store/uploads-slice";

const STATUS = {
  pending: { icon: Clock, label: "Waiting to be processed", className: "text-muted-foreground" },
  processing: { icon: Loader2, label: "Reading and indexing…", className: "text-primary [&>svg]:animate-spin" },
  completed: { icon: CircleCheck, label: "Ready", className: "text-success" },
  failed: { icon: CircleX, label: "Failed", className: "text-destructive" },
} as const;

/** The line under the file name: what a student needs to know about this document right now. */
export function documentDetail(document: StudyDocument): string {
  switch (document.processingStatus) {
    case "completed":
      return [document.pageCount != null && plural(document.pageCount, "page"), formatBytes(document.fileSize)]
        .filter(Boolean)
        .join(" · ");
    case "failed":
      return document.error ?? "Processing failed. Try uploading the file again.";
    default:
      return STATUS[document.processingStatus].label;
  }
}

function Row({
  icon,
  name,
  detail,
  detailClassName,
  actions,
  children,
}: {
  icon: React.ReactNode;
  name: string;
  detail: string;
  detailClassName?: string;
  actions: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <li className="group/row flex gap-3 rounded-lg px-2 py-2 hover:bg-accent/60">
      <span className="mt-0.5 shrink-0">{icon}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="truncate text-sm font-medium" title={name}>
          {name}
        </span>
        <span className={detailClassName ?? "text-xs text-muted-foreground"}>{detail}</span>
        {children}
      </div>
      <div className="flex shrink-0 items-start">{actions}</div>
    </li>
  );
}

export function DocumentRow({ document, courseId }: { document: StudyDocument; courseId: string }) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const remove = useDeleteDocument(courseId);
  const status = STATUS[document.processingStatus];
  const Icon = status.icon;
  const failed = document.processingStatus === "failed";

  return (
    <Row
      icon={
        <span className={status.className} title={status.label}>
          <Icon className="size-4" aria-label={status.label} />
        </span>
      }
      name={document.fileName}
      detail={documentDetail(document)}
      detailClassName={failed ? "text-xs text-destructive" : undefined}
      actions={
        <>
          <DropdownMenu modal={false}>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon-sm"
                className="text-muted-foreground opacity-0 group-hover/row:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 pointer-coarse:opacity-100"
                aria-label={`Actions for ${document.fileName}`}
              >
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem variant="destructive" onSelect={() => setConfirmOpen(true)}>
                <Trash2 />
                Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Delete {document.fileName}?</AlertDialogTitle>
                <AlertDialogDescription>
                  Answers will no longer use or cite it. Past conversations keep their text. You can&apos;t undo this.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction variant="destructive" onClick={() => remove.mutate(document)}>
                  Delete
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </>
      }
    />
  );
}

export function UploadRow({ upload }: { upload: Upload }) {
  const manager = useUploadManager();
  const failed = upload.status === "failed";

  return (
    <Row
      icon={
        failed ? (
          <CircleX className="size-4 text-destructive" aria-label="Upload failed" />
        ) : (
          <FileText className="size-4 text-muted-foreground" aria-hidden />
        )
      }
      name={upload.fileName}
      detail={
        failed
          ? (upload.error ?? "Upload failed.")
          : upload.status === "queued"
            ? "Waiting to upload…"
            : `Uploading… ${upload.progress}%`
      }
      detailClassName={failed ? "text-xs text-destructive" : "text-xs text-muted-foreground tabular-nums"}
      actions={
        <>
          {failed && (
            <Button
              variant="ghost"
              size="icon-sm"
              className="text-muted-foreground"
              aria-label={`Retry ${upload.fileName}`}
              onClick={() => manager.retry(upload.id)}
            >
              <RotateCw />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            className="text-muted-foreground"
            aria-label={failed ? `Dismiss ${upload.fileName}` : `Cancel ${upload.fileName}`}
            onClick={() => manager.cancel(upload.id)}
          >
            <X />
          </Button>
        </>
      }
    >
      {!failed && <Progress value={upload.progress} className="mt-1.5" aria-label={`Uploading ${upload.fileName}`} />}
    </Row>
  );
}
