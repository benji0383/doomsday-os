"""
Simple agent implementation for YAML-defined agents.

SimpleAgent uses an agentic loop with tool calling to answer questions.
It's suitable for most use cases where agents are defined declaratively
in YAML without needing custom Python logic.

The agent yields AgentEvent objects during processing, enabling real-time
visibility into tool calls and streaming of responses token-by-token.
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
from doomsday.runtime.ollama_client import OllamaClient, ToolCall, StreamChunk
from doomsday.runtime.kiwix_client import KiwixClient
from doomsday.tools.base import ToolContext, ToolResult
from doomsday.tools.registry import ToolRegistry


# Default system prompt template for tool-using agents (agentic phase)
DEFAULT_TOOL_PROMPT = """You are a helpful AI assistant with access to knowledge tools.

Your task is to answer the user's question by using the available tools to gather information.

## Available Tools
{tools_description}

## Response Format
ALWAYS respond with a JSON object. Choose ONE of these actions:

1. To use a tool:
{{"action": "tool_call", "tool": "tool_name", "params": {{"param1": "value1"}}}}

2. When you have gathered enough information and are ready to answer:
{{"action": "ready_to_answer"}}

## Guidelines
- Use tools to search for and read relevant information before answering
- You can call multiple tools in sequence to gather complete information
- When you have enough information, respond with ready_to_answer
- If you cannot find information using tools, still respond with ready_to_answer

{custom_instructions}
"""

# System prompt for the answer generation phase (streaming)
ANSWER_PROMPT = """You are a helpful AI assistant. Based on the information gathered from your research, provide a clear and comprehensive answer to the user's question.

## Guidelines
- Provide a direct, helpful answer based on the information gathered
- Always cite your sources when providing factual information
- Be concise but thorough
- If you couldn't find enough information, say so honestly

{custom_instructions}

## Information Gathered
{gathered_info}

Now provide your final answer to the user's question:"""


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
    
    def _build_answer_prompt(self, gathered_info: str) -> str:
        """Build the prompt for the answer generation phase."""
        custom = self.config.system_prompt or ""
        return ANSWER_PROMPT.format(
            custom_instructions=custom,
            gathered_info=gathered_info,
        )
    
    async def process_events(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[AgentEventType]:
        """
        Process a user question, yielding events during the agentic loop.
        
        Uses a two-phase approach:
        1. Gather Phase: Use tools to collect information (JSON mode, not streamed)
        2. Answer Phase: Generate final answer with token streaming
        
        This method yields events for:
        - Tool calls (before execution)
        - Tool results (after execution)
        - Message chunks (during final answer streaming, token by token)
        - Done (when processing is complete)
        - Error (if something goes wrong)
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            AgentEvent objects representing processing state
        """
        # ============================================================
        # PHASE 1: Gather Information (tool calling)
        # ============================================================
        
        # Build messages for the gather phase
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
        ]
        
        # Add conversation history
        messages.extend(conversation.to_llm_messages())
        
        # Add current question
        messages.append({"role": "user", "content": question})
        
        # Track gathered information for the answer phase
        gathered_info_parts: list[str] = []
        iteration = 0
        
        while iteration < self.config.max_tool_iterations:
            iteration += 1
            
            # Get LLM response (JSON mode for structured output)
            try:
                response = await self.ollama.chat(
                    messages=messages,
                    temperature=self.config.temperature,
                    format="json",
                )
            except Exception as e:
                yield ErrorEvent(message=f"Error communicating with LLM: {str(e)}")
                return
            
            # Check if ready to answer
            if response.is_ready_to_answer or response.is_final_answer:
                break
            
            # Check for tool call
            if response.tool_call:
                tool_call = response.tool_call
                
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
                
                # Track gathered information
                if result.success:
                    info = f"From {tool_call.tool_name}: {result.summary or str(result.data)[:1000]}"
                    gathered_info_parts.append(info)
                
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
            
            # No tool call and not ready - probably a simple question, break to answer
            break
        
        # ============================================================
        # PHASE 2: Generate Answer (streaming)
        # ============================================================
        
        # Build the answer prompt with gathered information
        gathered_info = "\n\n".join(gathered_info_parts) if gathered_info_parts else "No additional information was gathered from tools."
        
        # Build messages for the answer phase
        answer_messages = [
            {"role": "system", "content": self._build_answer_prompt(gathered_info)},
        ]
        
        # Add conversation history
        answer_messages.extend(conversation.to_llm_messages())
        
        # Add current question
        answer_messages.append({"role": "user", "content": question})
        
        # Stream the answer token by token
        full_response = ""
        try:
            async for chunk in self.ollama.chat_stream_with_response(
                messages=answer_messages,
                temperature=self.config.temperature,
                format=None,  # No JSON format for streaming natural language
            ):
                if chunk.type == "token":
                    # Yield each token as it arrives
                    yield MessageChunkEvent(content=chunk.content)
                    full_response += chunk.content
                elif chunk.type == "complete":
                    # Stream finished
                    pass
                    
        except Exception as e:
            yield ErrorEvent(message=f"Error generating answer: {str(e)}")
            return
        
        # Yield done event
        yield DoneEvent(
            conversation_id=conversation.id,
            full_response=full_response,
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
