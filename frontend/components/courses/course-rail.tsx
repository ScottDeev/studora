"use client";

import { Loader2 } from "lucide-react";

import { ConversationList } from "@/components/chat/conversation-list";
import { SourcesPanel, useCourseUploads } from "@/components/documents/sources-panel";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useConversations } from "@/hooks/use-conversations";
import { useDocuments } from "@/hooks/use-documents";
import { isInProgress } from "@/lib/api/courses";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setRailTab, type RailTab } from "@/lib/store/ui-slice";

function Count({ value }: { value: number | undefined }) {
  if (!value) return null;
  return <span className="text-xs text-muted-foreground tabular-nums">{value}</span>;
}

/** The left rail: the course's chats and its sources, one tab each. */
export function CourseRail({ courseId }: { courseId: string }) {
  const tab = useAppSelector((state) => state.ui.railTab);
  const dispatch = useAppDispatch();
  const conversations = useConversations(courseId);
  const documents = useDocuments(courseId);
  const uploads = useCourseUploads(courseId);
  const working = uploads.some((upload) => upload.status !== "failed") || !!documents.data?.some(isInProgress);

  return (
    <Tabs
      value={tab}
      onValueChange={(value) => dispatch(setRailTab(value as RailTab))}
      className="min-h-0 flex-1 gap-0"
    >
      <div className="px-4 pt-4 pb-3">
        <TabsList className="w-full">
          <TabsTrigger value="chats">
            Chats <Count value={conversations.data?.length} />
          </TabsTrigger>
          <TabsTrigger value="sources">
            Sources
            {/* Something is still uploading or being indexed: worth a look even from the Chats tab. */}
            {working ? (
              <Loader2 className="size-3.5! animate-spin text-primary" aria-label="Processing" />
            ) : (
              <Count value={(documents.data?.length ?? 0) + uploads.length} />
            )}
          </TabsTrigger>
        </TabsList>
      </div>

      <TabsContent value="chats" className="min-h-0 overflow-y-auto">
        <ConversationList courseId={courseId} />
      </TabsContent>
      <TabsContent value="sources" className="flex min-h-0 flex-col">
        <SourcesPanel courseId={courseId} />
      </TabsContent>
    </Tabs>
  );
}
