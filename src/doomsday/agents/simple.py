"""
Simple agent implementation for YAML-defined agents.

SimpleAgent uses an agentic loop with tool calling to answer questions.
It's suitable for most use cases where agents are defined declaratively
in YAML without needing custom Python logic.

The agent yields AgentEvent objects during processing, enabling real-time
visibility into tool calls and streaming of responses.
"""

import json
from typing import Any, AsyncIterator

from doomsday.agents.base import (
    AgentConfig,
    BaseAgent,
    Citation,
    Conversation,
    Message,
)
from doomsday.agents.events import (
    AgentEvent,
    AgentEventType,
    ThinkingEvent,
    ToolCallEvent,
    ToolResultEvent,
    MessageChunkEvent,
    DoneEvent,
    ErrorEvent,
)
from doomsday.runtime.ollama_client import OllamaClient, ToolCall
from doomsday.runtime.kiwix_client import KiwixClient
from doomsday.tools.base import ToolContext, ToolResult
from doomsday.tools.registry import ToolRegistry


# Default system prompt template for tool-using agents
DEFAULT_TOOL_PROMPT = """You are a helpful AI assistant with access to knowledge tools.

Your task is to answer the user's question by using the available tools to gather information.

## Available Tools
{tools_description}

## Response Format
ALWAYS respond with a JSON object. Choose ONE of these actions:

1. To use a tool:
{{"action": "tool_call", "tool": "tool_name", "params": {{"param1": "value1"}}}}

2. To provide your final answer:
{{"action": "final_answer", "answer": "Your detailed answer here"}}

## Guidelines
- Use tools to search for and read relevant information before answering
- You can call multiple tools in sequence to gather complete information
- When you have enough information, provide a comprehensive final answer
- Always cite your sources when providing factual information
- If you cannot find information, say so honestly

{custom_instructions}
"""


class SimpleAgent(BaseAgent):
    """
    A simple agent that uses an agentic loop with tool calling.
    
    This agent:
    1. Receives a question
    2. Optionally uses tools to gather information
    3. Provides a final answer
    
    The agent iterates through a think-act-observe loop until
    it's ready to provide a final answer or hits the max iterations.
    """
    
    def __init__(
        self,
        config: AgentConfig,
        ollama_client: OllamaClient | None = None,
        kiwix_client: KiwixClient | None = None,
        tool_registry: ToolRegistry | None = None,
    ):
        """
        Initialize the SimpleAgent.
        
        Args:
            config: Agent configuration
            ollama_client: Ollama client for LLM inference
            kiwix_client: Kiwix client for knowledge retrieval
            tool_registry: Registry of available tools
        """
        super().__init__(config)
        self.ollama = ollama_client or OllamaClient()
        self.kiwix = kiwix_client or KiwixClient()
        self.tool_registry = tool_registry or ToolRegistry()
        self._tool_context: ToolContext | None = None
    
    def _get_tool_context(self) -> ToolContext:
        """Get or create tool context."""
        if self._tool_context is None:
            self._tool_context = ToolContext(
                kiwix_base_url=self.kiwix.base_url,
            )
        return self._tool_context
    
    def _build_system_prompt(self) -> str:
        """Build the system prompt with tool descriptions."""
        # Get tool descriptions for tools this agent can use
        tools_desc = []
        for tool_name in self.config.tools:
            tool = self.tool_registry.get(tool_name)
            if tool:
                # Build parameter description
                params_desc = []
                for param in tool.manifest.parameters:
                    req = " (required)" if param.required else ""
                    params_desc.append(f"    - {param.name}: {param.description}{req}")
                params_str = "\n".join(params_desc) if params_desc else "    (no parameters)"
                
                tools_desc.append(
                    f"- **{tool.manifest.name}**: {tool.manifest.description}\n"
                    f"  Parameters:\n{params_str}"
                )
        
        tools_description = "\n\n".join(tools_desc) if tools_desc else "No tools available."
        
        # Use custom prompt if provided, otherwise use default template
        if self.config.system_prompt:
            custom_instructions = self.config.system_prompt
        else:
            custom_instructions = ""
        
        return DEFAULT_TOOL_PROMPT.format(
            tools_description=tools_description,
            custom_instructions=custom_instructions,
        )
    
    async def _execute_tool(self, tool_call: ToolCall) -> ToolResult:
        """
        Execute a tool call.
        
        Args:
            tool_call: The tool call to execute
            
        Returns:
            Tool execution result
        """
        tool = self.tool_registry.get(tool_call.tool_name)
        if tool is None:
            return ToolResult(
                success=False,
                data=None,
                summary="",
                error=f"Unknown tool: {tool_call.tool_name}",
            )
        
        ctx = self._get_tool_context()
        
        try:
            result = await tool.execute(ctx, **tool_call.parameters)
            return result
        except Exception as e:
            return ToolResult(
                success=False,
                data=None,
                summary="",
                error=f"Tool execution failed: {str(e)}",
            )
    
    async def process_events(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[AgentEventType]:
        """
        Process a user question, yielding events during the agentic loop.
        
        This method yields events for:
        - Tool calls (before execution)
        - Tool results (after execution)
        - Message chunks (during final answer streaming)
        - Done (when processing is complete)
        - Error (if something goes wrong)
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            AgentEvent objects representing processing state
        """
        # Build messages for LLM
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
        ]
        
        # Add conversation history
        messages.extend(conversation.to_llm_messages())
        
        # Add current question
        messages.append({"role": "user", "content": question})
        
        # Agentic loop
        tools_used: list[str] = []
        iteration = 0
        full_response = ""
        
        while iteration < self.config.max_tool_iterations:
            iteration += 1
            
            # Get LLM response
            try:
                response = await self.ollama.chat(
                    messages=messages,
                    temperature=self.config.temperature,
                )
            except Exception as e:
                yield ErrorEvent(message=f"Error communicating with LLM: {str(e)}")
                return
            
            # Check for tool call
            if response.tool_call and not response.is_final_answer:
                tool_call = response.tool_call
                tools_used.append(tool_call.tool_name)
                
                # Yield tool call event BEFORE execution
                yield ToolCallEvent(
                    tool_name=tool_call.tool_name,
                    arguments=tool_call.parameters,
                )
                
                # Execute tool
                result = await self._execute_tool(tool_call)
                
                # Yield tool result event AFTER execution
                yield ToolResultEvent(
                    tool_name=tool_call.tool_name,
                    success=result.success,
                    result=result.summary or str(result.data)[:500] if result.data else "",
                    error=result.error,
                )
                
                # Add tool interaction to messages
                messages.append({
                    "role": "assistant",
                    "content": response.content,
                })
                messages.append({
                    "role": "user",
                    "content": f"Tool {tool_call.tool_name} result: {result.to_llm_string()}",
                })
                
                continue
            
            # Final answer - stream it
            answer = self.ollama.extract_final_answer(response.content)
            full_response = answer
            
            # Stream the answer in chunks for real-time display
            # We yield the whole answer as one chunk for now (the LLM already gave us the full response)
            # For true token-level streaming during final answer, we'd need to change the agentic loop
            yield MessageChunkEvent(content=answer)
            
            # Yield done event
            yield DoneEvent(
                conversation_id=conversation.id,
                full_response=full_response,
            )
            return
        
        # Hit max iterations without final answer
        error_msg = "I was unable to fully process your question. Please try rephrasing it."
        yield MessageChunkEvent(content=error_msg)
        yield DoneEvent(
            conversation_id=conversation.id,
            full_response=error_msg,
        )
    
    async def process(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """
        Process a user question using the agentic loop.
        
        This is a simplified interface that only yields text chunks.
        For full visibility into tool calls, use process_events() instead.
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            Response text chunks
        """
        async for event in self.process_events(question, conversation):
            if isinstance(event, MessageChunkEvent):
                yield event.content
            elif isinstance(event, ErrorEvent):
                yield event.message
    
    async def process_stream(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """
        Process a question with streaming response.
        
        This is an alias for process() for backwards compatibility.
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            Response text chunks
        """
        async for chunk in self.process(question, conversation):
            yield chunk


def create_simple_agent(
    config: AgentConfig,
    ollama_host: str = "http://localhost:11434",
    ollama_model: str = "qwen3:1.7b",
    kiwix_url: str = "http://localhost:8080",
    tool_registry: ToolRegistry | None = None,
    ollama_client: OllamaClient | None = None,
    kiwix_client: KiwixClient | None = None,
) -> SimpleAgent:
    """
    Factory function to create a SimpleAgent with dependencies.
    
    Args:
        config: Agent configuration
        ollama_host: Ollama server URL (used if ollama_client not provided)
        ollama_model: Model to use for inference (used if ollama_client not provided)
        kiwix_url: Kiwix server URL (used if kiwix_client not provided)
        tool_registry: Tool registry (creates default if not provided)
        ollama_client: Pre-configured Ollama client (optional)
        kiwix_client: Pre-configured Kiwix client (optional)
        
    Returns:
        Configured SimpleAgent instance
    """
    ollama = ollama_client or OllamaClient(host=ollama_host, model=ollama_model)
    kiwix = kiwix_client or KiwixClient(base_url=kiwix_url)
    
    if tool_registry is None:
        from doomsday.tools.builtin import get_builtin_tools_path
        tool_registry = ToolRegistry()
        tool_registry.discover_from_directory(get_builtin_tools_path())
    
    return SimpleAgent(
        config=config,
        ollama_client=ollama,
        kiwix_client=kiwix,
        tool_registry=tool_registry,
    )
