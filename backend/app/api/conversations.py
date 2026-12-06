"""Conversations: list the caller's chat threads and read one with its messages."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import ConversationRepositoryDep
from app.api.schemas import ID_PATTERN, ApiModel, ResourceId, Source
from app.core.auth import CurrentUserDep
from app.repositories.conversations import Conversation, Message, Role

router = APIRouter(prefix="/conversations", tags=["conversations"])


class ConversationOut(ApiModel):
    id: str
    course_id: str | None
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(ApiModel):
    id: str
    role: Role
    content: str
    created_at: datetime
    sources: list[Source] = []
    abstained: bool = False
    general_knowledge: bool = False
    invalid_citations: list[int] = []


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]

def conversation_not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

def message_out(message: Message) -> MessageOut:
    """A stored message as the frontend sees it: the text plus the checks it needs to render the answer again."""
    out = MessageOut(id=message.id, role=message.role, content=message.content, created_at=message.created_at)
    if message.details is not None:
        out.sources = [Source.model_validate(citation.model_dump()) for citation in message.details.source_references]
        out.abstained = message.details.abstained
        out.general_knowledge = message.details.general_knowledge
        out.invalid_citations = message.details.invalid_citations
    return out


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    user: CurrentUserDep,
    conversations: ConversationRepositoryDep,
    course_id: Annotated[str | None, Query(alias="courseId", pattern=ID_PATTERN)] = None,
) -> list[Conversation]:
    """The caller's conversations, most recent first; pass courseId for one course's."""
    return conversations.for_owner(user.id, course_id)


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: ResourceId, user: CurrentUserDep, conversations: ConversationRepositoryDep
) -> ConversationDetail:
    """One of the caller's conversations with all its messages, oldest first."""
    conversation = conversations.get(user.id, conversation_id)
    if conversation is None:
        raise conversation_not_found()
    messages = [message_out(message) for message in conversations.messages(user.id, conversation_id)]
    return ConversationDetail(**conversation.model_dump(exclude={"owner_id"}), messages=messages)

@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: ResourceId, user: CurrentUserDep, conversations: ConversationRepositoryDep
) -> None:
    """Delete one of the caller's conversations and all its messages."""
    if not conversations.delete(user.id, conversation_id):
        raise conversation_not_found()