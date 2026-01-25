"""
Ollama LLM client for the Doomsday OS runtime.

Provides async access to Ollama for LLM inference with tool calling support.
Supports both complete responses and streaming for real-time token display.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal

import httpx
import ollama


@dataclass
class ToolCall:
    """A tool call extracted from LLM output."""
    
    tool_name: str
    """Name of the tool to call."""
    
    parameters: dict[str, Any]
    """Parameters for the tool."""
    
    raw_json: str
    """Raw JSON string that was parsed."""


@dataclass
class LLMResponse:
    """A response from the LLM."""
    
    content: str
    """Full response content."""
    
    tool_call: ToolCall | None = None
    """Extracted tool call, if any."""
    
    is_final_answer: bool = False
    """Whether this is a final answer (no more tool calls needed)."""
    
    is_ready_to_answer: bool = False
    """Whether the agent signals it has gathered enough info and is ready to answer."""


@dataclass
class StreamChunk:
    """
    A chunk from the streaming response.
    
    Used to differentiate between token chunks and final parsed response.
    """
    
    type: Literal["token", "complete"]
    """Type of chunk: 'token' for streaming text, 'complete' when done."""
    
    content: str = ""
    """The text content of this chunk."""
    
    response: LLMResponse | None = None
    """The complete parsed response (only set when type='complete')."""


class OllamaClient:
    """
    Async client for Ollama LLM inference.
    
    Wraps the Ollama library with additional features for:
    - Retry logic
    - JSON output parsing
    - Tool call extraction
    - Streaming support
    """
    
    def __init__(
        self,
        host: str = "http://localhost:11434",
        model: str = "qwen3:1.7b",
        timeout: float = 120.0,
        max_retries: int = 3,
    ):
        """
        Initialize the Ollama client.
        
        Args:
            host: Ollama server URL
            model: Default model to use
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts for failed requests
        """
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self._client: ollama.Client | None = None
        self._async_client: ollama.AsyncClient | None = None
    
    def _get_client(self) -> ollama.Client:
        """Get or create the synchronous Ollama client."""
        if self._client is None:
            self._client = ollama.Client(
                host=self.host,
                timeout=httpx.Timeout(self.timeout),
            )
        return self._client
    
    def _get_async_client(self) -> ollama.AsyncClient:
        """Get or create the async Ollama client for streaming."""
        if self._async_client is None:
            self._async_client = ollama.AsyncClient(
                host=self.host,
                timeout=httpx.Timeout(self.timeout),
            )
        return self._async_client
    
    async def health_check(self) -> bool:
        """
        Check if Ollama server is running.
        
        Returns:
            True if the server is accessible and has models available
        """
        try:
            client = self._get_client()
            models = client.list()
            return len(models.get("models", [])) > 0
        except Exception:
            return False
    
    async def list_models(self) -> list[str]:
        """
        List available models.
        
        Returns:
            List of model names
        """
        try:
            client = self._get_client()
            response = client.list()
            return [m.get("name", "") for m in response.get("models", [])]
        except Exception:
            return []
    
    async def chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        format: str | None = "json",
        temperature: float = 0.7,
    ) -> LLMResponse:
        """
        Send a chat request and get a complete response.
        
        Args:
            messages: List of messages in OpenAI format
            model: Model to use (defaults to instance model)
            format: Output format ("json" or None)
            temperature: Sampling temperature
            
        Returns:
            LLMResponse with content and optional tool call
        """
        client = self._get_client()
        model = model or self.model
        
        options = {"temperature": temperature}
        
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                response = client.chat(
                    model=model,
                    messages=messages,
                    format=format,
                    options=options,
                )
                
                content = response.get("message", {}).get("content", "")
                return self._parse_response(content)
                
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    continue
        
        raise last_error or Exception("Unknown error in chat")
    
    async def chat_stream_with_response(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        format: str | None = "json",
        temperature: float = 0.7,
    ) -> AsyncIterator[StreamChunk]:
        """
        Send a chat request, stream tokens, and return the parsed response.
        
        This method streams individual tokens for real-time display,
        then at the end yields a 'complete' chunk with the parsed response
        including tool call detection.
        
        Args:
            messages: List of messages in OpenAI format
            model: Model to use (defaults to instance model)
            format: Output format ("json" or None)
            temperature: Sampling temperature
            
        Yields:
            StreamChunk with type='token' for each token,
            then StreamChunk with type='complete' at the end
        """
        client = self._get_async_client()
        model = model or self.model
        
        options = {"temperature": temperature}
        full_content = ""
        
        try:
            stream = await client.chat(
                model=model,
                messages=messages,
                format=format,
                options=options,
                stream=True,
            )
            
            async for chunk in stream:
                content = chunk.get("message", {}).get("content", "")
                if content:
                    full_content += content
                    yield StreamChunk(type="token", content=content)
            
            # Parse the complete response to detect tool calls
            response = self._parse_response(full_content)
            yield StreamChunk(type="complete", content=full_content, response=response)
                    
        except Exception as e:
            raise e
    
    async def chat_stream(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        format: str | None = "json",
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """
        Send a chat request and stream the response.
        
        Args:
            messages: List of messages in OpenAI format
            model: Model to use (defaults to instance model)
            format: Output format ("json" or None)
            temperature: Sampling temperature
            
        Yields:
            Response text chunks
        """
        client = self._get_async_client()
        model = model or self.model
        
        options = {"temperature": temperature}
        
        try:
            stream = await client.chat(
                model=model,
                messages=messages,
                format=format,
                options=options,
                stream=True,
            )
            
            async for chunk in stream:
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content
                    
        except Exception as e:
            raise e
    
    def _parse_response(self, content: str) -> LLMResponse:
        """
        Parse LLM response content for tool calls.
        
        Args:
            content: Raw response content
            
        Returns:
            Parsed LLMResponse
        """
        # Try to parse as JSON for tool call detection
        tool_call = self._extract_tool_call(content)
        
        # Check if it's a final answer or ready_to_answer
        is_final = False
        is_ready = False
        
        # First check JSON content for action types
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                action = data.get("action")
                if action == "final_answer":
                    is_final = True
                    tool_call = None
                elif action == "ready_to_answer":
                    is_ready = True
                    tool_call = None
        except json.JSONDecodeError:
            pass
        
        # If no action was detected and no tool call, it's a final answer
        if not is_final and not is_ready and tool_call is None:
            is_final = True
        
        return LLMResponse(
            content=content,
            tool_call=tool_call,
            is_final_answer=is_final,
            is_ready_to_answer=is_ready,
        )
    
    def _extract_tool_call(self, content: str) -> ToolCall | None:
        """
        Extract a tool call from LLM output.
        
        Supports multiple formats:
        1. JSON with action/tool/params fields
        2. JSON with tool_call field
        3. Function call syntax: tool_name(param=value)
        
        Args:
            content: Raw response content
            
        Returns:
            Extracted ToolCall or None
        """
        # Try JSON parsing first
        try:
            data = json.loads(content)
            
            # Only process if it's a dict
            if not isinstance(data, dict):
                return None
            
            # Format 1: {"action": "tool_call", "tool": "name", "params": {...}}
            if data.get("action") == "tool_call":
                tool_name = data.get("tool", "")
                params = data.get("params", {})
                if tool_name:
                    return ToolCall(
                        tool_name=tool_name,
                        parameters=params,
                        raw_json=content,
                    )
            
            # Format 2: {"tool_call": {"name": "...", "parameters": {...}}}
            if "tool_call" in data:
                tc = data["tool_call"]
                tool_name = tc.get("name", "")
                params = tc.get("parameters", {})
                if tool_name:
                    return ToolCall(
                        tool_name=tool_name,
                        parameters=params,
                        raw_json=content,
                    )
            
            # Format 3: Direct tool call object
            if "name" in data and "parameters" in data:
                return ToolCall(
                    tool_name=data["name"],
                    parameters=data["parameters"],
                    raw_json=content,
                )
                
        except json.JSONDecodeError:
            pass
        
        # Try function call syntax: tool_name(param=value, ...)
        match = re.match(r'(\w+)\s*\((.*)\)\s*$', content.strip(), re.DOTALL)
        if match:
            tool_name = match.group(1)
            args_str = match.group(2).strip()
            
            # Parse simple key=value pairs
            params = {}
            if args_str:
                for part in args_str.split(","):
                    if "=" in part:
                        key, value = part.split("=", 1)
                        key = key.strip()
                        value = value.strip().strip('"\'')
                        # Try to convert to appropriate type
                        try:
                            params[key] = json.loads(value)
                        except json.JSONDecodeError:
                            params[key] = value
            
            return ToolCall(
                tool_name=tool_name,
                parameters=params,
                raw_json=content,
            )
        
        return None
    
    def extract_final_answer(self, content: str) -> str:
        """
        Extract final answer from LLM response.
        
        Args:
            content: Raw response content
            
        Returns:
            Extracted answer text
        """
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                if data.get("action") == "final_answer":
                    return data.get("answer", content)
                if "answer" in data:
                    return data["answer"]
        except json.JSONDecodeError:
            pass
        
        return content
