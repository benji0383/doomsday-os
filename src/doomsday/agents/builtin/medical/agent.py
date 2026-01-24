"""
Medical Agent with two-phase reasoning pattern.

This is a Python implementation of the Medical Agent that uses
a more sophisticated two-phase approach:
1. GATHER phase: Use tools to collect relevant information
2. ANSWER phase: Synthesize information into a comprehensive response

This pattern provides better quality responses for complex medical questions.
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
from doomsday.runtime.ollama_client import OllamaClient, ToolCall
from doomsday.runtime.kiwix_client import KiwixClient
from doomsday.tools.base import ToolContext, ToolResult
from doomsday.tools.registry import ToolRegistry


# Gather phase prompt - focused on information retrieval
GATHER_PROMPT = """You are a medical research assistant gathering information to answer a health-related question.

Your ONLY task in this phase is to gather relevant information using the available tools.

## Available Tools
{tools_description}

## Response Format
ALWAYS respond with a JSON object. Choose ONE of these actions:

1. To use a tool:
{{"action": "tool_call", "tool": "tool_name", "params": {{"param1": "value1"}}}}

2. When you have gathered enough information:
{{"action": "ready_to_answer", "gathered_info": ["summary of key fact 1", "summary of key fact 2", ...]}}

## Guidelines for Medical Information Gathering
- Search for the specific medical condition, drug, or treatment
- Look for dosage information, side effects, and contraindications when relevant
- Gather information about warnings and precautions
- For emergency symptoms, note their severity
- Collect information from multiple sections if available

## Question to Research
{question}
"""

# Answer phase prompt - focused on synthesis and safety
ANSWER_PROMPT = """You are a medical information assistant providing a comprehensive answer.

## IMPORTANT SAFETY DISCLAIMER
You provide general medical information only. You are NOT a substitute for professional medical advice, diagnosis, or treatment.

## Information Gathered
{gathered_info}

## Guidelines for Your Response

1. **Emergency Recognition** - For these symptoms, IMMEDIATELY recommend emergency care:
   - Chest pain or pressure
   - Difficulty breathing  
   - Severe allergic reactions
   - Signs of stroke (Face drooping, Arm weakness, Speech difficulty)
   - Severe bleeding
   - Loss of consciousness

2. **Structure Your Response:**
   - Brief overview of the topic
   - Detailed information from the gathered sources
   - Warnings and precautions
   - Reminder to consult a healthcare professional

3. **For Dosage Information:**
   - Only provide if found in gathered information
   - Mention that dosages vary based on individual factors
   - Include relevant warnings

4. **Always Include:**
   "This information is for educational purposes only. Always consult a healthcare professional for medical advice."

## Original Question
{question}

Now provide a comprehensive, safety-conscious answer based on the gathered information.
"""


class MedicalAgent(BaseAgent):
    """
    Medical Agent with two-phase reasoning.
    
    Phase 1 (Gather): Collect information using tools
    Phase 2 (Answer): Synthesize into a comprehensive, safe response
    
    This approach provides better quality for medical questions
    because it separates information retrieval from answer synthesis.
    """
    
    def __init__(
        self,
        config: AgentConfig,
        ollama_client: OllamaClient | None = None,
        kiwix_client: KiwixClient | None = None,
        tool_registry: ToolRegistry | None = None,
    ):
        """
        Initialize the MedicalAgent.
        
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
    
    def _get_tools_description(self) -> str:
        """Build tool descriptions for the prompt."""
        tools_desc = []
        for tool_name in self.config.tools:
            tool = self.tool_registry.get(tool_name)
            if tool:
                params_desc = []
                for param in tool.manifest.parameters:
                    req = " (required)" if param.required else ""
                    params_desc.append(f"    - {param.name}: {param.description}{req}")
                params_str = "\n".join(params_desc) if params_desc else "    (no parameters)"
                
                tools_desc.append(
                    f"- **{tool.manifest.name}**: {tool.manifest.description}\n"
                    f"  Parameters:\n{params_str}"
                )
        
        return "\n\n".join(tools_desc) if tools_desc else "No tools available."
    
    async def _execute_tool(self, tool_call: ToolCall) -> ToolResult:
        """Execute a tool call."""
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
    
    async def _gather_phase(
        self,
        question: str,
    ) -> tuple[list[str], list[str]]:
        """
        Phase 1: Gather information using tools.
        
        Args:
            question: User's question
            
        Returns:
            Tuple of (gathered_info, tools_used)
        """
        tools_description = self._get_tools_description()
        
        messages = [
            {
                "role": "system",
                "content": GATHER_PROMPT.format(
                    tools_description=tools_description,
                    question=question,
                ),
            },
            {"role": "user", "content": f"Research this medical question: {question}"},
        ]
        
        gathered_info: list[str] = []
        tools_used: list[str] = []
        
        # Allow more iterations for complex medical queries
        max_gather_iterations = self.config.max_tool_iterations
        
        for _ in range(max_gather_iterations):
            try:
                response = await self.ollama.chat(
                    messages=messages,
                    temperature=0.3,  # Low temperature for consistent research
                )
            except Exception as e:
                gathered_info.append(f"Error during research: {str(e)}")
                break
            
            # Check if ready to answer
            if response.is_ready_to_answer:
                # Extract gathered info from response
                try:
                    content = json.loads(response.content)
                    if "gathered_info" in content:
                        gathered_info.extend(content["gathered_info"])
                except (json.JSONDecodeError, KeyError):
                    pass
                break
            
            # Execute tool call if present
            if response.tool_call:
                tool_call = response.tool_call
                tools_used.append(tool_call.tool_name)
                
                result = await self._execute_tool(tool_call)
                
                # Store useful information
                if result.success and result.summary:
                    gathered_info.append(result.summary)
                
                # Add tool interaction to messages
                messages.append({
                    "role": "assistant",
                    "content": response.content,
                })
                messages.append({
                    "role": "user",
                    "content": f"Tool result: {result.to_llm_string()}",
                })
            else:
                # No tool call and not ready - try to extract any info
                break
        
        return gathered_info, tools_used
    
    async def _answer_phase(
        self,
        question: str,
        gathered_info: list[str],
    ) -> str:
        """
        Phase 2: Synthesize gathered information into a response.
        
        Args:
            question: User's question
            gathered_info: Information collected in gather phase
            
        Returns:
            Final answer text
        """
        # Format gathered information
        if gathered_info:
            info_text = "\n".join(f"- {info}" for info in gathered_info)
        else:
            info_text = "No specific information was found in the knowledge base."
        
        messages = [
            {
                "role": "system",
                "content": ANSWER_PROMPT.format(
                    gathered_info=info_text,
                    question=question,
                ),
            },
            {"role": "user", "content": question},
        ]
        
        try:
            # Use streaming for the answer phase
            answer_parts = []
            async for chunk in self.ollama.chat_stream(
                messages=messages,
                temperature=self.config.temperature,
            ):
                answer_parts.append(chunk)
            
            return "".join(answer_parts)
        except Exception as e:
            return f"Error generating response: {str(e)}"
    
    async def process(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """
        Process a medical question using two-phase reasoning.
        
        Args:
            question: User's medical question
            conversation: Current conversation context
            
        Yields:
            Response text chunks
        """
        # Phase 1: Gather information
        gathered_info, tools_used = await self._gather_phase(question)
        
        # Phase 2: Generate answer
        answer = await self._answer_phase(question, gathered_info)
        
        # Add to conversation
        conversation.add_message(Message(
            role="user",
            content=question,
        ))
        conversation.add_message(Message(
            role="assistant",
            content=answer,
        ))
        
        yield answer
    
    async def process_stream(
        self,
        question: str,
        conversation: Conversation,
    ) -> AsyncIterator[str]:
        """
        Process a question with streaming response.
        
        The gather phase runs first, then the answer is streamed.
        
        Args:
            question: User's question
            conversation: Current conversation context
            
        Yields:
            Response text chunks
        """
        # Phase 1: Gather information (non-streaming)
        gathered_info, tools_used = await self._gather_phase(question)
        
        # Format gathered information
        if gathered_info:
            info_text = "\n".join(f"- {info}" for info in gathered_info)
        else:
            info_text = "No specific information was found in the knowledge base."
        
        messages = [
            {
                "role": "system",
                "content": ANSWER_PROMPT.format(
                    gathered_info=info_text,
                    question=question,
                ),
            },
            {"role": "user", "content": question},
        ]
        
        # Phase 2: Stream the answer
        answer_parts: list[str] = []
        try:
            async for chunk in self.ollama.chat_stream(
                messages=messages,
                temperature=self.config.temperature,
            ):
                answer_parts.append(chunk)
                yield chunk
        except Exception as e:
            error_msg = f"Error generating response: {str(e)}"
            yield error_msg
            answer_parts.append(error_msg)
        
        # Add to conversation
        full_answer = "".join(answer_parts)
        conversation.add_message(Message(
            role="user",
            content=question,
        ))
        conversation.add_message(Message(
            role="assistant",
            content=full_answer,
        ))
