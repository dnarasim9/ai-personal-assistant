"""Core AI conversation engine with OpenAI function calling."""

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from openai import AsyncOpenAI

from grogu.ai.tool_registry import ToolRegistry
from grogu.core.exceptions import AIEngineError
from grogu.domain.entities import Message, MessageRole
from grogu.repositories.conversation_repository import ConversationRepository
from grogu.repositories.memory_repository import MemoryRepository

logger = logging.getLogger(__name__)


@dataclass
class ChatResult:
    """Result of a single chat interaction."""

    reply: str
    conversation_id: str
    tool_calls_made: list[dict] = field(default_factory=list)


class ConversationEngine:
    """Orchestrates OpenAI chat completions with tool calling."""

    MAX_TOOL_ITERATIONS = 5

    def __init__(
        self,
        openai_client: AsyncOpenAI,
        model: str,
        tool_registry: ToolRegistry,
        conversation_repo: ConversationRepository,
        memory_repo: MemoryRepository,
    ) -> None:
        self.openai_client = openai_client
        self.model = model
        self.tool_registry = tool_registry
        self.conversation_repo = conversation_repo
        self.memory_repo = memory_repo

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def chat(
        self,
        user_id: str,
        message: str,
        conversation_id: Optional[str] = None,
    ) -> ChatResult:
        """Process a user message, possibly calling tools, and return a reply."""
        try:
            # Load or create conversation
            if conversation_id:
                conv = await self.conversation_repo.get_by_id(conversation_id)
                if not conv or conv.user_id != user_id:
                    raise AIEngineError(f"Conversation {conversation_id} not found")
            else:
                conv = await self.conversation_repo.create(user_id)
                conversation_id = conv.id

            # Build system prompt from memory
            user_prefs = await self.memory_repo.get_all_for_user(user_id)
            system_prompt = self._build_system_prompt(user_prefs)

            # Persist user message
            user_msg = Message(role=MessageRole.USER, content=message)
            await self.conversation_repo.add_message(conversation_id, user_msg)

            # Fetch full conversation history
            messages = await self.conversation_repo.get_messages(conversation_id)
            openai_messages = self._format_messages_for_openai(messages)

            tools = self.tool_registry.to_openai_functions() or None
            tool_calls_made: list[dict] = []

            # Multi-turn tool-calling loop
            for _ in range(self.MAX_TOOL_ITERATIONS):
                response = await self.openai_client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "system", "content": system_prompt}, *openai_messages],
                    tools=tools,
                    tool_choice="auto" if tools else None,
                )

                choice = response.choices[0].message
                content = choice.content or ""

                if not choice.tool_calls:
                    # Final text reply — persist and return
                    await self.conversation_repo.add_message(
                        conversation_id,
                        Message(role=MessageRole.ASSISTANT, content=content),
                    )
                    return ChatResult(
                        reply=content,
                        conversation_id=conversation_id,
                        tool_calls_made=tool_calls_made,
                    )

                # Process tool calls
                # First, persist the assistant message (may have partial content)
                await self.conversation_repo.add_message(
                    conversation_id,
                    Message(role=MessageRole.ASSISTANT, content=content),
                )

                for tc in choice.tool_calls:
                    name = tc.function.name
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        args = {}

                    tool = self.tool_registry.get(name)
                    if not tool:
                        result_str = f"Unknown tool: {name}"
                    else:
                        try:
                            result_str = await tool.execute(**args)
                        except Exception as exc:
                            logger.error("Tool %s failed: %s", name, exc)
                            result_str = f"Error: {exc}"

                    tool_calls_made.append(
                        {"tool_name": name, "arguments": args, "result": result_str}
                    )

                    await self.conversation_repo.add_message(
                        conversation_id,
                        Message(
                            role=MessageRole.TOOL,
                            content=result_str,
                            tool_call_id=tc.id,
                        ),
                    )

                # Reload messages for next iteration
                messages = await self.conversation_repo.get_messages(conversation_id)
                openai_messages = self._format_messages_for_openai(messages)

            # Exhausted iterations — return last content
            return ChatResult(
                reply=content,
                conversation_id=conversation_id,
                tool_calls_made=tool_calls_made,
            )

        except AIEngineError:
            raise
        except Exception as exc:
            logger.exception("Chat processing failed")
            raise AIEngineError(f"Chat processing failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _build_system_prompt(self, user_prefs: dict[str, Any]) -> str:
        tz = user_prefs.get("timezone", "UTC")
        wh_start = user_prefs.get("working_hours_start", 9)
        wh_end = user_prefs.get("working_hours_end", 17)
        name = user_prefs.get("name", "there")

        return (
            f"You are Grogu, a helpful and concise scheduling assistant.\n"
            f"User: {name} | Timezone: {tz} | Working hours: {wh_start}:00–{wh_end}:00\n\n"
            f"Guidelines:\n"
            f"- Be professional, friendly, and concise.\n"
            f"- Confirm important actions before executing.\n"
            f"- Always use the user's timezone for suggestions.\n"
            f"- When scheduling, respect working-hour boundaries.\n"
        )

    @staticmethod
    def _format_messages_for_openai(messages: list[Message]) -> list[dict]:
        out: list[dict] = []
        for m in messages:
            if m.role == MessageRole.USER:
                out.append({"role": "user", "content": m.content})
            elif m.role == MessageRole.ASSISTANT:
                out.append({"role": "assistant", "content": m.content})
            elif m.role == MessageRole.TOOL:
                out.append({
                    "role": "tool",
                    "tool_call_id": m.tool_call_id or "unknown",
                    "content": m.content,
                })
        return out
