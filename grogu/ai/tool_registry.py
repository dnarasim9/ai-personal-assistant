import logging
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """Abstract base class for all AI tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name for identification."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what the tool does."""
        pass

    @property
    @abstractmethod
    def parameters_schema(self) -> dict:
        """JSON Schema for tool parameters (OpenAI function calling format)."""
        pass

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """Execute the tool with given parameters. Returns human-readable result."""
        pass


class ToolRegistry:
    """Registry for managing and accessing available tools."""

    def __init__(self):
        """Initialize the tool registry."""
        self._tools: dict[str, BaseTool] = {}

    def __repr__(self) -> str:
        return f"ToolRegistry(tools={len(self._tools)})"

    def __len__(self) -> int:
        """Return the number of registered tools."""
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        """Check if a tool is registered by name."""
        return name in self._tools

    def register(self, tool: BaseTool) -> None:
        """
        Register a tool in the registry.

        Args:
            tool: The tool instance to register.
        """
        self._tools[tool.name] = tool
        logger.info("Registered tool: %s", tool.name)

    def get(self, name: str) -> BaseTool | None:
        """
        Get a tool by name.

        Args:
            name: The name of the tool.

        Returns:
            The tool instance or None if not found.
        """
        return self._tools.get(name)

    def list_tools(self) -> list[BaseTool]:
        """
        Get all registered tools.

        Returns:
            List of all registered tool instances.
        """
        return list(self._tools.values())

    def to_openai_functions(self) -> list[dict]:
        """
        Convert all registered tools to OpenAI function-calling format.

        Returns:
            List of function definitions compatible with OpenAI API.
        """
        functions = []
        for tool in self._tools.values():
            functions.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters_schema
                }
            })
        return functions
