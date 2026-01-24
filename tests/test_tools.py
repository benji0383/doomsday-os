"""
Tests for the Doomsday OS tool system.
"""

import pytest
from pathlib import Path

from doomsday.tools.base import ToolContext, ToolResult, ToolManifest, ToolParameter
from doomsday.tools.registry import ToolRegistry
from doomsday.tools.builtin import get_builtin_tools_path


class TestToolContext:
    """Tests for ToolContext class."""
    
    def test_default_values(self):
        """Test that ToolContext has sensible defaults."""
        ctx = ToolContext()
        assert ctx.kiwix_base_url == "http://localhost:8080"
    
    def test_custom_url(self):
        """Test that Kiwix URL can be customized."""
        ctx = ToolContext(kiwix_base_url="http://custom:9999")
        assert ctx.kiwix_base_url == "http://custom:9999"


class TestToolResult:
    """Tests for ToolResult class."""
    
    def test_successful_result(self):
        """Test successful tool result."""
        result = ToolResult(
            success=True,
            data={"key": "value"},
            summary="Found data",
        )
        assert result.success
        assert result.data == {"key": "value"}
        assert result.error is None
    
    def test_failed_result(self):
        """Test failed tool result."""
        result = ToolResult(
            success=False,
            data=None,
            summary="",
            error="Something went wrong",
        )
        assert not result.success
        assert result.error == "Something went wrong"
    
    def test_to_llm_string_success(self):
        """Test LLM string formatting for successful result."""
        result = ToolResult(
            success=True,
            data=["a", "b"],
            summary="Found 2 items",
        )
        assert result.to_llm_string() == "Found 2 items"
    
    def test_to_llm_string_error(self):
        """Test LLM string formatting for failed result."""
        result = ToolResult(
            success=False,
            data=None,
            summary="",
            error="Connection failed",
        )
        assert result.to_llm_string() == "Error: Connection failed"


class TestToolManifest:
    """Tests for ToolManifest class."""
    
    def test_to_openai_function(self):
        """Test conversion to OpenAI function format."""
        manifest = ToolManifest(
            name="test_tool",
            description="A test tool",
            version="1.0.0",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Search query",
                    required=True,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Max results",
                    required=False,
                    default=5,
                ),
            ],
        )
        
        result = manifest.to_openai_function()
        
        assert result["type"] == "function"
        assert result["function"]["name"] == "test_tool"
        assert result["function"]["description"] == "A test tool"
        assert "query" in result["function"]["parameters"]["properties"]
        assert "limit" in result["function"]["parameters"]["properties"]
        assert "query" in result["function"]["parameters"]["required"]
        assert "limit" not in result["function"]["parameters"]["required"]


class TestToolRegistry:
    """Tests for ToolRegistry class."""
    
    def test_empty_registry(self):
        """Test empty registry."""
        registry = ToolRegistry()
        assert registry.list_tools() == []
        assert registry.get("nonexistent") is None
    
    def test_discover_builtin_tools(self):
        """Test that built-in tools can be discovered."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        
        loaded = registry.discover_from_directory(builtin_path)
        
        # Should have loaded at least the Kiwix tools we created
        assert loaded >= 5
        
        # Check that expected tools are present
        tool_names = registry.list_tools()
        assert "kiwix_search" in tool_names
        assert "kiwix_get_article_outline" in tool_names
        assert "kiwix_read_article_section" in tool_names
        assert "kiwix_list_books" in tool_names
        assert "kiwix_search_in_article" in tool_names
    
    def test_get_tool(self):
        """Test getting a specific tool."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_search")
        assert tool is not None
        assert tool.manifest.name == "kiwix_search"
        assert "query" in [p.name for p in tool.manifest.parameters]
    
    def test_to_openai_tools(self):
        """Test converting registry to OpenAI tools format."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tools = registry.to_openai_tools()
        assert len(tools) >= 5
        
        # Check format
        for tool in tools:
            assert "type" in tool
            assert tool["type"] == "function"
            assert "function" in tool
            assert "name" in tool["function"]
            assert "description" in tool["function"]
    
    def test_to_openai_tools_filtered(self):
        """Test converting specific tools to OpenAI format."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tools = registry.to_openai_tools(["kiwix_search", "kiwix_list_books"])
        assert len(tools) == 2
        
        names = [t["function"]["name"] for t in tools]
        assert "kiwix_search" in names
        assert "kiwix_list_books" in names


class TestKiwixSearchTool:
    """Tests for the kiwix_search tool (requires mock or live server)."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_search")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "kiwix_search"
        assert manifest.version == "1.0.0"
        assert len(manifest.parameters) >= 1
        
        # Check required query parameter
        query_param = next(
            (p for p in manifest.parameters if p.name == "query"),
            None
        )
        assert query_param is not None
        assert query_param.required
        assert query_param.type == "string"


class TestKiwixOutlineTool:
    """Tests for the kiwix_get_article_outline tool."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_get_article_outline")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "kiwix_get_article_outline"
        
        # Check required parameters
        param_names = [p.name for p in manifest.parameters]
        assert "book" in param_names
        assert "path" in param_names


class TestKiwixReadSectionTool:
    """Tests for the kiwix_read_article_section tool."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_read_article_section")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "kiwix_read_article_section"
        
        # Check required parameters
        param_names = [p.name for p in manifest.parameters]
        assert "book" in param_names
        assert "path" in param_names
        assert "section_index" in param_names


class TestKiwixListBooksTool:
    """Tests for the kiwix_list_books tool."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_list_books")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "kiwix_list_books"
        # This tool has no required parameters
        required_params = [p for p in manifest.parameters if p.required]
        assert len(required_params) == 0


class TestKiwixSearchInArticleTool:
    """Tests for the kiwix_search_in_article tool."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("kiwix_search_in_article")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "kiwix_search_in_article"
        
        # Check required parameters
        param_names = [p.name for p in manifest.parameters]
        assert "book" in param_names
        assert "path" in param_names
        assert "search_term" in param_names


class TestCalculatorTool:
    """Tests for the calculator tool."""
    
    def test_manifest_structure(self):
        """Test that the manifest is properly structured."""
        registry = ToolRegistry()
        builtin_path = get_builtin_tools_path()
        registry.discover_from_directory(builtin_path)
        
        tool = registry.get("calculator")
        assert tool is not None
        
        manifest = tool.manifest
        assert manifest.name == "calculator"
        assert manifest.version == "1.0.0"
        
        # Check required parameters
        param_names = [p.name for p in manifest.parameters]
        assert "expression" in param_names
        
        expr_param = next(p for p in manifest.parameters if p.name == "expression")
        assert expr_param.required
        assert expr_param.type == "string"
    
    @pytest.mark.asyncio
    async def test_basic_arithmetic(self):
        """Test basic arithmetic operations."""
        from doomsday.tools.builtin.calculator.tool import execute
        
        ctx = ToolContext()
        
        # Addition
        result = await execute(ctx, "2 + 3")
        assert result.success
        assert result.data["result"] == 5
        
        # Subtraction
        result = await execute(ctx, "10 - 4")
        assert result.success
        assert result.data["result"] == 6
        
        # Multiplication
        result = await execute(ctx, "6 * 7")
        assert result.success
        assert result.data["result"] == 42
        
        # Division
        result = await execute(ctx, "15 / 3")
        assert result.success
        assert result.data["result"] == 5.0
    
    @pytest.mark.asyncio
    async def test_complex_expressions(self):
        """Test more complex mathematical expressions."""
        from doomsday.tools.builtin.calculator.tool import execute
        
        ctx = ToolContext()
        
        # Order of operations
        result = await execute(ctx, "2 + 3 * 4")
        assert result.success
        assert result.data["result"] == 14
        
        # Parentheses
        result = await execute(ctx, "(2 + 3) * 4")
        assert result.success
        assert result.data["result"] == 20
        
        # Power
        result = await execute(ctx, "2 ** 10")
        assert result.success
        assert result.data["result"] == 1024
        
        # Floor division
        result = await execute(ctx, "17 // 5")
        assert result.success
        assert result.data["result"] == 3
    
    @pytest.mark.asyncio
    async def test_math_functions(self):
        """Test mathematical functions."""
        from doomsday.tools.builtin.calculator.tool import execute
        import math
        
        ctx = ToolContext()
        
        # Square root
        result = await execute(ctx, "sqrt(16)")
        assert result.success
        assert result.data["result"] == 4.0
        
        # Trigonometry
        result = await execute(ctx, "sin(0)")
        assert result.success
        assert abs(result.data["result"]) < 0.0001
        
        # Constants
        result = await execute(ctx, "pi")
        assert result.success
        assert abs(result.data["result"] - math.pi) < 0.0001
        
        # Combined
        result = await execute(ctx, "round(sqrt(2), 2)")
        assert result.success
        # round(sqrt(2), 2) ≈ 1.41
    
    @pytest.mark.asyncio
    async def test_dosage_calculation(self):
        """Test practical dosage-style calculations."""
        from doomsday.tools.builtin.calculator.tool import execute
        
        ctx = ToolContext()
        
        # mg/kg calculation
        result = await execute(ctx, "15 * 70")  # 15 mg/kg for 70 kg person
        assert result.success
        assert result.data["result"] == 1050
        
        # Concentration calculation
        result = await execute(ctx, "500 / 2.5")  # 500 mg in 2.5 ml
        assert result.success
        assert result.data["result"] == 200.0
    
    @pytest.mark.asyncio
    async def test_error_handling(self):
        """Test error handling for invalid expressions."""
        from doomsday.tools.builtin.calculator.tool import execute
        
        ctx = ToolContext()
        
        # Division by zero
        result = await execute(ctx, "1 / 0")
        assert not result.success
        assert "zero" in result.error.lower()
        
        # Invalid syntax
        result = await execute(ctx, "2 +")
        assert not result.success
        assert "syntax" in result.error.lower()
        
        # Unknown function
        result = await execute(ctx, "unknown_func(5)")
        assert not result.success
        assert "unknown" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_security(self):
        """Test that dangerous operations are blocked."""
        from doomsday.tools.builtin.calculator.tool import execute
        
        ctx = ToolContext()
        
        # No access to builtins
        result = await execute(ctx, "__import__('os')")
        assert not result.success
        
        # No attribute access
        result = await execute(ctx, "().__class__")
        assert not result.success
        
        # No string operations
        result = await execute(ctx, "'hello'.upper()")
        assert not result.success
