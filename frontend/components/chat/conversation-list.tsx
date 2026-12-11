"use client";

import { MessageSquare, MoreHorizontal, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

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
import { Skeleton } from "@/components/ui/skeleton";
import { useConversations, useDeleteConversation } from "@/hooks/use-conversations";
import { useNow } from "@/hooks/use-now";
import { describeError } from "@/lib/api/errors";
import type { Conversation } from "@/lib/api/schemas";
import { timeAgo } from "@/lib/format";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { streamCleared } from "@/lib/store/chat-slice";
import { cn } from "@/lib/utils";

/** The course's past chats, most recent first. Opening one continues it. */
export function ConversationList({ courseId }: { courseId: string }) {
  const conversations = useConversations(courseId);
  const activeId = useSearchParams().get("c");

  if (conversations.isPending) {
    return (
      <ul aria-busy aria-label="Loading chats" className="flex flex-col gap-3 px-4 pt-2">
        {[0, 1, 2].map((index) => (
          <li key={index} className="flex flex-col gap-1.5">
            <Skeleton className="h-3.5 w-4/5" />
            <Skeleton className="h-3 w-1/3" />
          </li>
        ))}
      </ul>
    );
  }

  if (conversations.isError) {
    return (
      <div className="flex flex-col items-start gap-2 px-4 pt-2 text-sm">
        <p className="text-destructive">{describeError(conversations.error).description}</p>
        <Button variant="outline" size="sm" onClick={() => conversations.refetch()}>
          Try again
        </Button>
      </div>
    );
  }

  if (conversations.data.length === 0) {
    return (
      <div className="flex flex-col items-center gap-2 px-6 pt-10 text-center">
        <MessageSquare className="size-5 text-muted-foreground" aria-hidden />
        <p className="text-sm font-medium">No chats yet</p>
        <p className="text-sm text-muted-foreground">Your questions about this course will be saved here.</p>
      </div>
    );
  }

  return (
    <ul aria-label="Chats" className="flex flex-col gap-0.5 px-2 pb-4">
      {conversations.data.map((conversation) => (
        <ConversationRow
          key={conversation.id}
          conversation={conversation}
          courseId={courseId}
          active={conversation.id === activeId}
        />
      ))}
    </ul>
  );
}

function ConversationRow({
  conversation,
  courseId,
  active,
}: {
  conversation: Conversation;
  courseId: string;
  active: boolean;
}) {
  const now = useNow();
  const router = useRouter();
  const dispatch = useAppDispatch();
  const remove = useDeleteConversation(courseId);
  const [confirmOpen, setConfirmOpen] = useState(false);
  // The answer being written belongs to this chat: deleting it now would race the save.
  const answering = useAppSelector(
    (state) => state.chat.stream.status === "streaming" && state.chat.stream.conversationId === conversation.id,
  );

  function deleteConversation() {
    remove.mutate(conversation);
    if (active) {
      dispatch(streamCleared());
      router.replace(`/courses/${courseId}`);
    }
  }

  return (
    <li
      className={cn(
        "group/row relative flex items-center gap-1 rounded-lg pr-1 hover:bg-accent/60",
        active && "bg-accent hover:bg-accent",
      )}
    >
      <Link
        href={`/courses/${courseId}?c=${conversation.id}`}
        aria-current={active ? "page" : undefined}
        className="flex min-w-0 flex-1 flex-col gap-0.5 rounded-lg px-3 py-2 outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span className={cn("truncate text-sm", active && "font-medium")} title={conversation.title}>
          {conversation.title}
        </span>
        {/* The clock only exists in the browser; the line keeps its height until then. */}
        <span className="h-4 text-xs text-muted-foreground">
          {now !== null && timeAgo(conversation.updatedAt, now)}
        </span>
      </Link>

      <DropdownMenu modal={false}>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon-sm"
            className="shrink-0 text-muted-foreground opacity-0 group-hover/row:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 pointer-coarse:opacity-100"
            aria-label={`Actions for ${conversation.title}`}
          >
            <MoreHorizontal />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem variant="destructive" disabled={answering} onSelect={() => setConfirmOpen(true)}>
            <Trash2 />
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this chat?</AlertDialogTitle>
            <AlertDialogDescription>
              &ldquo;{conversation.title}&rdquo; and all its answers will be deleted. Your documents stay. You
              can&apos;t undo this.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={deleteConversation}>
              Delete chat
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </li>
  );
}
