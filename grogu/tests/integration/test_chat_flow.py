"""Integration tests for the chat flow (message → tool call → response)."""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from grogu.ai.engine import ConversationEngine
from grogu.ai.tool_registry import ToolRegistry
from grogu.ai.tools import (
    CreateCalendarEventTool,
    CreateReminderTool,
    GetCalendarEventsTool,
    GetRemindersTool,
)
from grogu.domain.entities import CalendarEvent, Conversation, Message, MessageRole


class TestChatFlow:
    """Test suite for chat flow integration."""

    @pytest.fixture
    def conversation_engine(self, mock_openai_client, mock_calendar_client,
                          mock_reminders_client, mock_conversation_repo,
                          mock_memory_repo):
        """Create a ConversationEngine with mocked dependencies."""
        # Create tool registry
        registry = ToolRegistry()
        registry.register(CreateCalendarEventTool(mock_calendar_client))
        registry.register(GetCalendarEventsTool(mock_calendar_client))
        registry.register(CreateReminderTool(mock_reminders_client))
        registry.register(GetRemindersTool(mock_reminders_client))

        # Create engine
        engine = ConversationEngine(
            openai_client=mock_openai_client,
            model="gpt-4-turbo-preview",
            tool_registry=registry,
            conversation_repo=mock_conversation_repo,
            memory_repo=mock_memory_repo,
        )

        return engine

    @pytest.mark.asyncio
    async def test_chat_creates_conversation(self, conversation_engine,
                                           mock_conversation_repo,
                                           mock_openai_client):
        """Test that sending a message creates a new conversation."""
        # Arrange
        user_id = "user_123"
        message_text = "Hello, can you help me?"

        # Mock conversation creation
        mock_conversation_repo.create = AsyncMock(return_value=Conversation(
            id="conv_123",
            user_id=user_id,
            messages=[]
        ))

        # Mock getting messages
        mock_conversation_repo.get_messages = AsyncMock(return_value=[])

        # Mock add_message
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Mock OpenAI response (no tool calls)
        message_mock = MagicMock()
        message_mock.content = "I'd be happy to help!"
        message_mock.tool_calls = None

        completion_mock = MagicMock()
        completion_mock.choices = [MagicMock(message=message_mock)]
        mock_openai_client.chat.completions.create = AsyncMock(
            return_value=completion_mock
        )

        # Act
        result = await conversation_engine.chat(
            user_id=user_id,
            message=message_text
        )

        # Assert
        assert result.conversation_id == "conv_123"
        assert result.reply == "I'd be happy to help!"
        assert result.tool_calls_made == []
        mock_conversation_repo.create.assert_called_once_with(user_id)

    @pytest.mark.asyncio
    async def test_chat_with_tool_call(self, conversation_engine,
                                      mock_conversation_repo,
                                      mock_openai_client,
                                      mock_calendar_client):
        """Test chat with tool call execution."""
        # Arrange
        user_id = "user_123"
        conversation_id = "conv_123"
        user_message = "Create an event called Team Meeting tomorrow at 2pm"

        # Mock conversation retrieval
        mock_conversation_repo.get_by_id = AsyncMock(return_value=Conversation(
            id=conversation_id,
            user_id=user_id,
            messages=[]
        ))

        # Mock getting messages
        mock_conversation_repo.get_messages = AsyncMock(return_value=[])

        # Mock adding messages
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Mock calendar event creation
        mock_calendar_client.create_event = AsyncMock(return_value=CalendarEvent(
            title="Team Meeting",
            start=datetime(2024, 2, 22, 14, 0),
            end=datetime(2024, 2, 22, 15, 0),
            uid="event_123"
        ))

        # Create tool call in OpenAI response
        tool_call_mock = MagicMock()
        tool_call_mock.function.name = "create_calendar_event"
        tool_call_mock.function.arguments = json.dumps({
            "title": "Team Meeting",
            "start": "2024-02-22T14:00:00",
            "end": "2024-02-22T15:00:00",
            "description": "",
            "location": ""
        })

        # First response: with tool call
        message_mock_1 = MagicMock()
        message_mock_1.content = ""
        message_mock_1.tool_calls = [tool_call_mock]

        completion_mock_1 = MagicMock()
        completion_mock_1.choices = [MagicMock(message=message_mock_1)]

        # Second response: after tool execution, final response
        message_mock_2 = MagicMock()
        message_mock_2.content = "I've created the Team Meeting event for tomorrow at 2pm."
        message_mock_2.tool_calls = None

        completion_mock_2 = MagicMock()
        completion_mock_2.choices = [MagicMock(message=message_mock_2)]

        # Mock OpenAI to return tool call first, then final response
        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[completion_mock_1, completion_mock_2]
        )

        # Act
        result = await conversation_engine.chat(
            user_id=user_id,
            message=user_message,
            conversation_id=conversation_id
        )

        # Assert
        assert result.conversation_id == conversation_id
        assert "Team Meeting" in result.reply or result.reply == "I've created the Team Meeting event for tomorrow at 2pm."
        assert len(result.tool_calls_made) > 0
        assert result.tool_calls_made[0]["tool_name"] == "create_calendar_event"
        mock_calendar_client.create_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_chat_continues_conversation(self, conversation_engine,
                                             mock_conversation_repo,
                                             mock_openai_client):
        """Test that subsequent messages continue the same conversation."""
        # Arrange
        user_id = "user_123"
        conversation_id = "conv_123"

        # Mock conversation retrieval (same conversation for both messages)
        mock_conversation_repo.get_by_id = AsyncMock(return_value=Conversation(
            id=conversation_id,
            user_id=user_id,
            messages=[
                Message(role=MessageRole.USER, content="Hello"),
                Message(role=MessageRole.ASSISTANT, content="Hi there!"),
            ]
        ))

        # Mock getting messages - returns the conversation history
        async def get_messages_side_effect(conv_id):
            if conv_id == conversation_id:
                return [
                    Message(role=MessageRole.USER, content="Hello"),
                    Message(role=MessageRole.ASSISTANT, content="Hi there!"),
                ]
            return []

        mock_conversation_repo.get_messages = AsyncMock(
            side_effect=get_messages_side_effect
        )

        # Mock adding messages
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Mock OpenAI response
        message_mock = MagicMock()
        message_mock.content = "What would you like to know?"
        message_mock.tool_calls = None

        completion_mock = MagicMock()
        completion_mock.choices = [MagicMock(message=message_mock)]
        mock_openai_client.chat.completions.create = AsyncMock(
            return_value=completion_mock
        )

        # Act
        result = await conversation_engine.chat(
            user_id=user_id,
            message="What can you do?",
            conversation_id=conversation_id
        )

        # Assert
        assert result.conversation_id == conversation_id
        assert "What would you like to know?" in result.reply or result.reply == "What would you like to know?"
        mock_conversation_repo.get_by_id.assert_called_once_with(conversation_id)
        # The engine should load the existing conversation

    @pytest.mark.asyncio
    async def test_chat_with_invalid_conversation(self, conversation_engine,
                                                 mock_conversation_repo):
        """Test that chat fails gracefully with invalid conversation."""
        # Arrange
        user_id = "user_123"
        invalid_conversation_id = "invalid_conv_999"

        # Mock conversation not found
        mock_conversation_repo.get_by_id = AsyncMock(return_value=None)

        # Act & Assert
        from grogu.core.exceptions import AIEngineError
        with pytest.raises(AIEngineError):
            await conversation_engine.chat(
                user_id=user_id,
                message="Hello",
                conversation_id=invalid_conversation_id
            )

    @pytest.mark.asyncio
    async def test_chat_with_multiple_sequential_messages(self, conversation_engine,
                                                         mock_conversation_repo,
                                                         mock_openai_client):
        """Test handling of multiple sequential messages in a conversation."""
        # Arrange
        user_id = "user_123"
        conversation_id = "conv_123"

        conversation = Conversation(
            id=conversation_id,
            user_id=user_id,
            messages=[]
        )

        mock_conversation_repo.create = AsyncMock(return_value=conversation)
        mock_conversation_repo.get_by_id = AsyncMock(return_value=conversation)
        mock_conversation_repo.get_messages = AsyncMock(return_value=[])
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Mock OpenAI responses
        def create_message_mock(content):
            msg = MagicMock()
            msg.content = content
            msg.tool_calls = None
            completion = MagicMock()
            completion.choices = [MagicMock(message=msg)]
            return completion

        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[
                create_message_mock("Message 1 response"),
                create_message_mock("Message 2 response"),
                create_message_mock("Message 3 response"),
            ]
        )

        # Act
        result1 = await conversation_engine.chat(
            user_id=user_id,
            message="First message"
        )

        result2 = await conversation_engine.chat(
            user_id=user_id,
            message="Second message",
            conversation_id=result1.conversation_id
        )

        result3 = await conversation_engine.chat(
            user_id=user_id,
            message="Third message",
            conversation_id=result1.conversation_id
        )

        # Assert
        assert result1.conversation_id == result2.conversation_id
        assert result2.conversation_id == result3.conversation_id
        assert "Message 1 response" in result1.reply or result1.reply == "Message 1 response"
        assert "Message 2 response" in result2.reply or result2.reply == "Message 2 response"
        assert "Message 3 response" in result3.reply or result3.reply == "Message 3 response"

    @pytest.mark.asyncio
    async def test_chat_system_prompt_includes_preferences(self, conversation_engine,
                                                          mock_conversation_repo,
                                                          mock_memory_repo,
                                                          mock_openai_client):
        """Test that system prompt includes user preferences."""
        # Arrange
        user_id = "user_123"

        mock_conversation_repo.create = AsyncMock(return_value=Conversation(
            id="conv_123",
            user_id=user_id,
            messages=[]
        ))

        mock_conversation_repo.get_messages = AsyncMock(return_value=[])
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Setup preferences
        preferences = {
            "timezone": "America/New_York",
            "working_hours_start": 8,
            "working_hours_end": 18,
            "name": "John Doe"
        }
        mock_memory_repo.get_all_for_user = AsyncMock(
            return_value=preferences
        )

        # Mock OpenAI
        message_mock = MagicMock()
        message_mock.content = "Acknowledged preferences"
        message_mock.tool_calls = None
        completion_mock = MagicMock()
        completion_mock.choices = [MagicMock(message=message_mock)]
        mock_openai_client.chat.completions.create = AsyncMock(
            return_value=completion_mock
        )

        # Act
        await conversation_engine.chat(
            user_id=user_id,
            message="Hello"
        )

        # Assert
        # Check that the system prompt included the preferences
        call_kwargs = mock_openai_client.chat.completions.create.call_args.kwargs
        messages = call_kwargs.get("messages", [])

        # First message should be system prompt
        assert len(messages) > 0
        assert messages[0]["role"] == "system"
        system_prompt = messages[0]["content"]

        assert "John Doe" in system_prompt
        assert "America/New_York" in system_prompt
        assert "8:00" in system_prompt or "8" in system_prompt

    @pytest.mark.asyncio
    async def test_chat_error_handling_in_tool_execution(self, conversation_engine,
                                                        mock_conversation_repo,
                                                        mock_openai_client,
                                                        mock_calendar_client):
        """Test that chat handles tool execution errors gracefully."""
        # Arrange
        user_id = "user_123"
        conversation_id = "conv_123"

        mock_conversation_repo.get_by_id = AsyncMock(return_value=Conversation(
            id=conversation_id,
            user_id=user_id,
            messages=[]
        ))

        mock_conversation_repo.get_messages = AsyncMock(return_value=[])
        mock_conversation_repo.add_message = AsyncMock(return_value=None)

        # Make calendar client raise an error
        mock_calendar_client.create_event = AsyncMock(
            side_effect=Exception("Calendar service unavailable")
        )

        # Create tool call
        tool_call_mock = MagicMock()
        tool_call_mock.function.name = "create_calendar_event"
        tool_call_mock.function.arguments = json.dumps({
            "title": "Event",
            "start": "2024-02-22T14:00:00",
            "end": "2024-02-22T15:00:00",
            "description": "",
            "location": ""
        })

        # First response: with tool call
        message_mock_1 = MagicMock()
        message_mock_1.content = ""
        message_mock_1.tool_calls = [tool_call_mock]

        completion_mock_1 = MagicMock()
        completion_mock_1.choices = [MagicMock(message=message_mock_1)]

        # Second response: after error, final response
        message_mock_2 = MagicMock()
        message_mock_2.content = "Sorry, I couldn't create the event due to a service error."
        message_mock_2.tool_calls = None

        completion_mock_2 = MagicMock()
        completion_mock_2.choices = [MagicMock(message=message_mock_2)]

        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[completion_mock_1, completion_mock_2]
        )

        # Act
        result = await conversation_engine.chat(
            user_id=user_id,
            message="Create an event",
            conversation_id=conversation_id
        )

        # Assert
        # Should still return a response even with tool error
        assert result.conversation_id == conversation_id
        assert isinstance(result.reply, str)
        # Tool was attempted
        assert mock_calendar_client.create_event.called
