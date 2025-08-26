"""Unit tests for the ToolRegistry."""

from typing import Any

import pytest

from grogu.ai.tool_registry import BaseTool, ToolRegistry


class SimpleTestTool(BaseTool):
    """Simple test tool implementation."""

    def __init__(self, name: str = "simple_tool"):
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return "A simple tool for testing"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "input": {
                    "type": "string",
                    "description": "Input parameter"
                }
            },
            "required": ["input"]
        }

    async def execute(self, **kwargs: Any) -> str:
        input_val = kwargs.get("input", "")
        return f"Executed with: {input_val}"


class AdvancedTestTool(BaseTool):
    """Advanced test tool with more complex parameters."""

    def __init__(self):
        pass

    @property
    def name(self) -> str:
        return "advanced_tool"

    @property
    def description(self) -> str:
        return "An advanced tool with multiple parameters"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Name parameter"
                },
                "age": {
                    "type": "integer",
                    "description": "Age parameter"
                },
                "active": {
                    "type": "boolean",
                    "description": "Active status"
                }
            },
            "required": ["name"]
        }

    async def execute(self, **kwargs: Any) -> str:
        name = kwargs.get("name")
        age = kwargs.get("age", "unknown")
        active = kwargs.get("active", False)
        return f"Processed: name={name}, age={age}, active={active}"


class TestToolRegistry:
    """Test suite for ToolRegistry."""

    def test_register_and_get_tool(self):
        """Test registering a tool and retrieving it by name."""
        # Arrange
        registry = ToolRegistry()
        tool = SimpleTestTool()

        # Act
        registry.register(tool)
        retrieved_tool = registry.get("simple_tool")

        # Assert
        assert retrieved_tool is not None
        assert retrieved_tool.name == "simple_tool"
        assert retrieved_tool.description == "A simple tool for testing"

    def test_register_multiple_tools(self):
        """Test registering multiple tools."""
        # Arrange
        registry = ToolRegistry()
        tool1 = SimpleTestTool("tool1")
        tool2 = SimpleTestTool("tool2")
        tool3 = AdvancedTestTool()

        # Act
        registry.register(tool1)
        registry.register(tool2)
        registry.register(tool3)

        # Assert
        assert registry.get("tool1") is not None
        assert registry.get("tool2") is not None
        assert registry.get("advanced_tool") is not None
        assert len(registry.list_tools()) == 3

    def test_list_tools(self):
        """Test listing all registered tools."""
        # Arrange
        registry = ToolRegistry()
        tool1 = SimpleTestTool("tool_a")
        tool2 = SimpleTestTool("tool_b")
        tool3 = AdvancedTestTool()

        registry.register(tool1)
        registry.register(tool2)
        registry.register(tool3)

        # Act
        tools = registry.list_tools()

        # Assert
        assert len(tools) == 3
        tool_names = [t.name for t in tools]
        assert "tool_a" in tool_names
        assert "tool_b" in tool_names
        assert "advanced_tool" in tool_names

    def test_to_openai_functions_format(self):
        """Test conversion to OpenAI function format."""
        # Arrange
        registry = ToolRegistry()
        tool = SimpleTestTool()
        registry.register(tool)

        # Act
        functions = registry.to_openai_functions()

        # Assert
        assert len(functions) == 1
        func = functions[0]

        # Check structure
        assert "type" in func
        assert func["type"] == "function"
        assert "function" in func

        # Check function details
        func_details = func["function"]
        assert func_details["name"] == "simple_tool"
        assert func_details["description"] == "A simple tool for testing"
        assert "parameters" in func_details

        # Check parameters schema
        params = func_details["parameters"]
        assert params["type"] == "object"
        assert "properties" in params
        assert "input" in params["properties"]
        assert "required" in params
        assert "input" in params["required"]

    def test_to_openai_functions_multiple_tools(self):
        """Test OpenAI function format with multiple tools."""
        # Arrange
        registry = ToolRegistry()
        registry.register(SimpleTestTool("tool1"))
        registry.register(AdvancedTestTool())

        # Act
        functions = registry.to_openai_functions()

        # Assert
        assert len(functions) == 2

        # Check both tools are present
        names = [f["function"]["name"] for f in functions]
        assert "tool1" in names
        assert "advanced_tool" in names

        # Verify each function has correct structure
        for func in functions:
            assert func["type"] == "function"
            assert "name" in func["function"]
            assert "description" in func["function"]
            assert "parameters" in func["function"]

    def test_to_openai_functions_with_complex_parameters(self):
        """Test OpenAI function format with complex parameter schema."""
        # Arrange
        registry = ToolRegistry()
        registry.register(AdvancedTestTool())

        # Act
        functions = registry.to_openai_functions()

        # Assert
        assert len(functions) == 1
        func = functions[0]["function"]

        params = func["parameters"]
        properties = params["properties"]

        # Verify all properties are present
        assert "name" in properties
        assert "age" in properties
        assert "active" in properties

        # Check property types
        assert properties["name"]["type"] == "string"
        assert properties["age"]["type"] == "integer"
        assert properties["active"]["type"] == "boolean"

        # Check required fields
        assert "name" in params["required"]
        assert "age" not in params["required"]

    def test_get_unknown_tool_returns_none(self):
        """Test that getting an unknown tool returns None."""
        # Arrange
        registry = ToolRegistry()
        registry.register(SimpleTestTool())

        # Act
        unknown = registry.get("nonexistent_tool")

        # Assert
        assert unknown is None

    def test_empty_registry_returns_empty_list(self):
        """Test that empty registry returns empty list."""
        # Arrange
        registry = ToolRegistry()

        # Act
        tools = registry.list_tools()
        functions = registry.to_openai_functions()

        # Assert
        assert tools == []
        assert functions == []

    def test_register_overwrites_existing_tool(self):
        """Test that registering a tool with same name overwrites."""
        # Arrange
        registry = ToolRegistry()
        tool1 = SimpleTestTool("same_name")
        tool2 = SimpleTestTool("same_name")  # Same name, different instance

        registry.register(tool1)
        original_len = len(registry.list_tools())
        registry.register(tool2)

        # Act
        retrieved = registry.get("same_name")

        # Assert
        # Should have same number of tools (overwrote, not added)
        assert len(registry.list_tools()) == original_len
        assert retrieved is tool2  # Should be the second tool that was registered

    @pytest.mark.asyncio
    async def test_registered_tool_execution(self):
        """Test that registered tools can be executed."""
        # Arrange
        registry = ToolRegistry()
        tool = SimpleTestTool()
        registry.register(tool)

        # Act
        retrieved = registry.get("simple_tool")
        result = await retrieved.execute(input="test_input")

        # Assert
        assert result == "Executed with: test_input"

    @pytest.mark.asyncio
    async def test_advanced_tool_execution(self):
        """Test execution of advanced tool with multiple parameters."""
        # Arrange
        registry = ToolRegistry()
        tool = AdvancedTestTool()
        registry.register(tool)

        # Act
        retrieved = registry.get("advanced_tool")
        result = await retrieved.execute(name="John", age=30, active=True)

        # Assert
        assert "John" in result
        assert "30" in result
        assert "True" in result
