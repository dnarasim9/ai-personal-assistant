"""Chat routes — AI-powered conversation endpoint."""

from fastapi import APIRouter, Depends, Request

from grogu.domain.entities import User
from grogu.models.schemas import ChatRequest, ChatResponse, ToolCallInfo

from .dependencies import get_current_user

router = APIRouter(prefix="/api/v1/chat", tags=["Chat"])


@router.post("/", response_model=ChatResponse)
async def chat(
    request: Request,
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
) -> ChatResponse:
    """Process a chat message through the AI engine."""
    chat_service = request.app.state.chat_service

    result = await chat_service.process_message(
        user_id=current_user.id,
        message=body.message,
        conversation_id=body.conversation_id,
    )

    tool_calls = [
        ToolCallInfo(
            tool_name=tc["tool_name"],
            arguments=tc["arguments"],
            result=tc.get("result"),
        )
        for tc in result.tool_calls_made
    ]

    return ChatResponse(
        reply=result.reply,
        conversation_id=result.conversation_id,
        tool_calls=tool_calls,
    )
