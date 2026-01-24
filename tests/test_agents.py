"""
Tests for the Doomsday OS agent framework.
"""

import pytest
from pathlib import Path
import uuid

from doomsday.agents.base import (
    AgentConfig,
    Conversation,
    Message,
    Citation,
)
from doomsday.agents.registry import AgentRegistry
from doomsday.agents.builtin import get_builtin_agents_path


class TestMessage:
    """Tests for Message class."""
    
    def test_create_user_message(self):
        """Test creating a user message."""
        msg = Message(role="user", content="Hello")
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.tool_name is None
        assert msg.tool_result is None
        assert msg.citations == []
    
    def test_create_assistant_message(self):
        """Test creating an assistant message."""
        msg = Message(role="assistant", content="Hi there!")
        assert msg.role == "assistant"
        assert msg.content == "Hi there!"
    
    def test_create_tool_message(self):
        """Test creating a tool result message."""
        msg = Message(
            role="tool",
            content="Tool executed",
            tool_name="kiwix_search",
            tool_result='{"results": []}',
        )
        assert msg.role == "tool"
        assert msg.tool_name == "kiwix_search"
        assert msg.tool_result == '{"results": []}'
    
    def test_message_with_citation(self):
        """Test creating a message with citations."""
        citation = Citation(
            book="wikipedia_medicine",
            path="Aspirin",
            title="Aspirin",
            section="Usage",
        )
        msg = Message(
            role="assistant",
            content="Aspirin is used for pain relief.",
            citations=[citation],
        )
        assert len(msg.citations) == 1
        assert msg.citations[0].title == "Aspirin"


class TestCitation:
    """Tests for Citation class."""
    
    def test_create_citation(self):
        """Test creating a citation."""
        citation = Citation(
            book="wikipedia_medicine",
            path="Ibuprofen",
            title="Ibuprofen",
        )
        assert citation.book == "wikipedia_medicine"
        assert citation.path == "Ibuprofen"
        assert citation.title == "Ibuprofen"
        assert citation.section is None
    
    def test_citation_with_section(self):
        """Test creating a citation with a section."""
        citation = Citation(
            book="wikipedia_medicine",
            path="Diabetes",
            title="Diabetes",
            section="Treatment",
        )
        assert citation.section == "Treatment"


class TestConversation:
    """Tests for Conversation class."""
    
    def test_create_conversation(self):
        """Test creating a conversation."""
        conv = Conversation(
            id="test-123",
            agent_id="general",
        )
        assert conv.id == "test-123"
        assert conv.agent_id == "general"
        assert conv.title == "New Conversation"
        assert conv.messages == []
    
    def test_add_message(self):
        """Test adding messages to a conversation."""
        conv = Conversation(id="test-123", agent_id="general")
        
        # Add user message
        user_msg = Message(role="user", content="What is aspirin?")
        conv.add_message(user_msg)
        
        assert len(conv.messages) == 1
        assert conv.messages[0].content == "What is aspirin?"
        
        # Add assistant message
        asst_msg = Message(role="assistant", content="Aspirin is a medication...")
        conv.add_message(asst_msg)
        
        assert len(conv.messages) == 2
    
    def test_to_llm_messages(self):
        """Test converting conversation to LLM format."""
        conv = Conversation(id="test-123", agent_id="general")
        
        conv.add_message(Message(role="user", content="Hello"))
        conv.add_message(Message(role="assistant", content="Hi!"))
        conv.add_message(Message(
            role="tool",
            content="",
            tool_name="kiwix_search",
            tool_result="Found 5 results",
        ))
        
        llm_messages = conv.to_llm_messages()
        
        assert len(llm_messages) == 3
        assert llm_messages[0]["role"] == "user"
        assert llm_messages[0]["content"] == "Hello"
        assert llm_messages[1]["role"] == "assistant"
        # Tool messages get converted
        assert llm_messages[2]["role"] == "assistant"
        assert "kiwix_search" in llm_messages[2]["content"]


class TestAgentConfig:
    """Tests for AgentConfig class."""
    
    def test_create_config(self):
        """Test creating an agent config."""
        config = AgentConfig(
            id="test-agent",
            name="Test Agent",
            description="A test agent",
        )
        assert config.id == "test-agent"
        assert config.name == "Test Agent"
        assert config.description == "A test agent"
        assert config.version == "1.0.0"
        assert config.tools == []
        assert config.max_tool_iterations == 5
        assert config.temperature == 0.7
    
    def test_config_with_tools(self):
        """Test creating a config with tools."""
        config = AgentConfig(
            id="test-agent",
            name="Test Agent",
            description="A test agent",
            tools=["kiwix_search", "calculator"],
        )
        assert len(config.tools) == 2
        assert "kiwix_search" in config.tools


class TestAgentRegistry:
    """Tests for AgentRegistry class."""
    
    def test_empty_registry(self):
        """Test empty registry."""
        registry = AgentRegistry()
        assert registry.list_agents() == []
        assert registry.get("nonexistent") is None
    
    def test_register_config(self):
        """Test registering an agent config."""
        registry = AgentRegistry()
        config = AgentConfig(
            id="test-agent",
            name="Test Agent",
            description="A test agent",
        )
        
        registry.register_config(config)
        
        assert "test-agent" in registry.list_agents()
        assert registry.get_config("test-agent") is not None
        assert registry.get_config("test-agent").name == "Test Agent"
    
    def test_discover_builtin_agents(self):
        """Test discovering built-in agents."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        
        loaded = registry.discover_from_directory(builtin_path)
        
        # Should have loaded general, medical, and survival agents
        assert loaded >= 3
        
        # Check that expected agents are present
        agent_ids = registry.list_agents()
        assert "general" in agent_ids
        assert "medical" in agent_ids
        assert "survival" in agent_ids
    
    def test_load_general_agent_config(self):
        """Test loading the general agent config."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        config = registry.get_config("general")
        assert config is not None
        assert config.name == "General Assistant"
        assert "kiwix_search" in config.tools
        assert "calculator" in config.tools
    
    def test_load_medical_agent_config(self):
        """Test loading the medical agent config."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        config = registry.get_config("medical")
        assert config is not None
        assert config.name == "Medical Assistant"
        assert config.temperature == 0.3  # Medical has lower temperature
        # Medical agent should have the system prompt loaded from file
        assert config.system_prompt != ""
        assert "safety" in config.system_prompt.lower()
    
    def test_load_survival_agent_config(self):
        """Test loading the survival agent config."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        config = registry.get_config("survival")
        assert config is not None
        assert config.name == "Survival Guide"
        assert config.temperature == 0.4  # Survival has moderate temperature
        # Check expected tools are enabled
        assert "kiwix_search" in config.tools
        assert "kiwix_get_article_outline" in config.tools
        assert "calculator" in config.tools
        # Survival agent should have the system prompt loaded from file
        assert config.system_prompt != ""
        assert "survival" in config.system_prompt.lower()
        assert "shelter" in config.system_prompt.lower()
    
    def test_discover_python_agent(self):
        """Test that Python agent implementations are discovered."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        # Medical agent has a Python implementation
        assert registry.has_python_implementation("medical")
        
        # General and survival are YAML-only
        assert not registry.has_python_implementation("general")
        assert not registry.has_python_implementation("survival")
    
    def test_get_python_agent_class(self):
        """Test getting the Python agent class."""
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        # Get the MedicalAgent class
        agent_class = registry.get_agent_class("medical")
        assert agent_class is not None
        assert agent_class.__name__ == "MedicalAgent"
    
    def test_create_python_agent_instance(self):
        """Test creating an instance of a Python agent."""
        from doomsday.runtime.ollama_client import OllamaClient
        from doomsday.runtime.kiwix_client import KiwixClient
        from doomsday.tools.registry import ToolRegistry
        from doomsday.tools.builtin import get_builtin_tools_path
        
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        # Set up dependencies
        ollama = OllamaClient()
        kiwix = KiwixClient()
        tools = ToolRegistry()
        tools.discover_from_directory(get_builtin_tools_path())
        
        # Create medical agent instance (Python implementation)
        agent = registry.create_agent_instance(
            "medical",
            ollama_client=ollama,
            kiwix_client=kiwix,
            tool_registry=tools,
        )
        
        assert agent is not None
        assert agent.config.id == "medical"
        # Should be the Python MedicalAgent class
        assert type(agent).__name__ == "MedicalAgent"
    
    def test_create_yaml_agent_instance(self):
        """Test creating an instance of a YAML-only agent."""
        from doomsday.runtime.ollama_client import OllamaClient
        from doomsday.runtime.kiwix_client import KiwixClient
        from doomsday.tools.registry import ToolRegistry
        from doomsday.tools.builtin import get_builtin_tools_path
        
        registry = AgentRegistry()
        builtin_path = get_builtin_agents_path()
        registry.discover_from_directory(builtin_path)
        
        # Set up dependencies
        ollama = OllamaClient()
        kiwix = KiwixClient()
        tools = ToolRegistry()
        tools.discover_from_directory(get_builtin_tools_path())
        
        # Create general agent instance (YAML-only, uses SimpleAgent)
        agent = registry.create_agent_instance(
            "general",
            ollama_client=ollama,
            kiwix_client=kiwix,
            tool_registry=tools,
        )
        
        assert agent is not None
        assert agent.config.id == "general"
        # Should be SimpleAgent for YAML-only agents
        assert type(agent).__name__ == "SimpleAgent"


class TestReadyToAnswerParsing:
    """Tests for ready_to_answer action parsing."""
    
    def test_parse_ready_to_answer(self):
        """Test parsing ready_to_answer action."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = '{"action": "ready_to_answer", "gathered_info": ["fact 1", "fact 2"]}'
        
        response = client._parse_response(content)
        
        assert response.is_ready_to_answer
        assert response.tool_call is None
        assert not response.is_final_answer
    
    def test_ready_to_answer_not_triggered_by_tool_call(self):
        """Test that tool_call doesn't trigger ready_to_answer."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = '{"action": "tool_call", "tool": "kiwix_search", "params": {"query": "test"}}'
        
        response = client._parse_response(content)
        
        assert not response.is_ready_to_answer
        assert response.tool_call is not None
    """Tests for OllamaClient class."""
    
    def test_create_client(self):
        """Test creating an Ollama client."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        assert client.host == "http://localhost:11434"
        assert client.model == "qwen3:1.7b"
    
    def test_create_client_custom_settings(self):
        """Test creating client with custom settings."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient(
            host="http://custom:1234",
            model="llama3:8b",
            timeout=60.0,
        )
        assert client.host == "http://custom:1234"
        assert client.model == "llama3:8b"
        assert client.timeout == 60.0


class TestToolCallParsing:
    """Tests for tool call parsing in OllamaClient."""
    
    def test_parse_json_tool_call(self):
        """Test parsing a JSON tool call."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = '{"action": "tool_call", "tool": "kiwix_search", "params": {"query": "aspirin"}}'
        
        tool_call = client._extract_tool_call(content)
        
        assert tool_call is not None
        assert tool_call.tool_name == "kiwix_search"
        assert tool_call.parameters == {"query": "aspirin"}
    
    def test_parse_final_answer(self):
        """Test parsing a final answer."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = '{"action": "final_answer", "answer": "Aspirin is a pain reliever."}'
        
        response = client._parse_response(content)
        
        assert response.is_final_answer
        assert response.tool_call is None
    
    def test_extract_final_answer_text(self):
        """Test extracting final answer text."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = '{"action": "final_answer", "answer": "This is the answer."}'
        
        answer = client.extract_final_answer(content)
        
        assert answer == "This is the answer."
    
    def test_no_tool_call_in_plain_text(self):
        """Test that plain text doesn't extract as tool call."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        content = "This is just a regular response without any tool calls."
        
        tool_call = client._extract_tool_call(content)
        
        assert tool_call is None


# Integration tests that require Ollama running
@pytest.mark.ollama
class TestOllamaIntegration:
    """Integration tests for OllamaClient (requires running Ollama)."""
    
    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health check with running Ollama."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        is_healthy = await client.health_check()
        assert is_healthy, "Ollama server should be running on localhost:11434"
    
    @pytest.mark.asyncio
    async def test_list_models(self):
        """Test listing models."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        models = await client.list_models()
        assert isinstance(models, list)
        assert len(models) > 0, "Should have at least one model available"
    
    @pytest.mark.asyncio
    async def test_simple_chat(self):
        """Test a simple chat request."""
        from doomsday.runtime.ollama_client import OllamaClient
        
        client = OllamaClient()
        messages = [
            {"role": "user", "content": "What is 2+2? Reply with just the number."},
        ]
        
        response = await client.chat(messages, format=None)
        assert response.content is not None
        assert "4" in response.content


# Integration tests that require both Ollama and Kiwix
@pytest.mark.ollama
@pytest.mark.kiwix
class TestSimpleAgentIntegration:
    """Integration tests for SimpleAgent (requires Ollama and Kiwix)."""
    
    @pytest.mark.asyncio
    async def test_create_agent_with_config(self):
        """Test creating a SimpleAgent with config."""
        from doomsday.agents import SimpleAgent, AgentConfig
        from doomsday.runtime import OllamaClient, KiwixClient
        from doomsday.tools.registry import ToolRegistry
        from doomsday.tools.builtin import get_builtin_tools_path
        
        # Load tools
        tool_registry = ToolRegistry()
        tool_registry.discover_from_directory(get_builtin_tools_path())
        
        config = AgentConfig(
            id="test-agent",
            name="Test Agent",
            description="Test",
            tools=["calculator"],
        )
        
        agent = SimpleAgent(
            config=config,
            ollama_client=OllamaClient(),
            kiwix_client=KiwixClient(),
            tool_registry=tool_registry,
        )
        
        assert agent.config.id == "test-agent"
    
    @pytest.mark.asyncio
    async def test_agent_answers_question(self):
        """Test that agent can answer a simple question."""
        from doomsday.agents import create_simple_agent, AgentConfig, Conversation
        
        config = AgentConfig(
            id="test-agent",
            name="Test Agent",
            description="Test",
            tools=["calculator"],
            max_tool_iterations=3,
        )
        
        agent = create_simple_agent(config)
        conversation = Conversation(id="test-conv", agent_id="test-agent")
        
        # Collect response
        response_text = ""
        async for chunk in agent.process("What is 15 * 7?", conversation):
            response_text += chunk
        
        # Should have some response
        assert response_text != ""
