"""
AI Tools Mode - LLM with Kiwix Tool Calling (No RAG)
Demonstrates "AI without pre-computed embeddings" mode.

This validates VS-015 from the vertical slice tasks.

In this mode, the LLM uses tool calling as the PRIMARY retrieval method
instead of pre-computed vector embeddings. This is useful for:
- Smaller builds without ingestion time
- When RAG quality is insufficient
- For browsing large ZIMs not included in RAG ingestion

Pipeline:
1. User asks question
2. LLM decides which Kiwix tool to call
3. Tool returns results
4. LLM can call additional tools if needed (agentic loop)
5. LLM generates final response with citations
"""

import json
import time
from typing import Optional
from dataclasses import dataclass

import ollama
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown
from rich.live import Live

from tool_calling_test import (
    KiwixClient,
    ToolCallingEngine,
    ToolCall,
    ToolCallResponse,
    ToolName,
    KIWIX_URL,
    DEFAULT_MODEL,
)

console = Console()

# Configuration
MAX_TOOL_ITERATIONS = 6  # Maximum times LLM can call tools per query (increased for section navigation)


@dataclass
class ConversationTurn:
    """A single turn in the conversation."""
    role: str  # "user", "assistant", "tool"
    content: str
    tool_name: Optional[str] = None
    tool_result: Optional[str] = None


class AIToolsMode:
    """
    AI assistant using Kiwix tools as primary retrieval.
    
    Unlike RAG mode which uses pre-computed embeddings, this mode
    lets the LLM autonomously search Kiwix to find information.
    
    Features:
    - Agentic loop (LLM can call multiple tools)
    - Citation tracking
    - Fallback to direct answer if tools fail
    """
    
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        kiwix_url: str = KIWIX_URL,
    ):
        self.model = model
        self.kiwix = KiwixClient(kiwix_url)
        self.tool_engine = ToolCallingEngine(model=model, kiwix_url=kiwix_url)
        
        self.gather_prompt = """You are a research assistant gathering information to answer medical questions.

YOUR ONLY JOB: Use tools to gather relevant information. DO NOT answer the question yet.

AVAILABLE TOOLS:
1. kiwix_search(query, limit=5) - Search for articles by title/content
2. kiwix_get_article_outline(book, path) - Get article intro + table of contents
3. kiwix_read_article_section(book, path, section_index) - Read a specific section
4. kiwix_search_in_article(book, path, search_term) - Find specific text in an article
5. ready_to_answer() - Call this when you have gathered enough information to answer

🚨 MEDICATION SAFETY QUESTIONS 🚨
For questions about combining medications (e.g., "Can I take X after taking Y?"):
1. Search for EACH medication mentioned
2. Look for active ingredients (acetaminophen, ibuprofen, etc.)
3. Search for "drug interaction" or "overdose" if needed
4. Then call ready_to_answer()

WORKFLOW:
1. Search for main topics (each drug, condition, etc.)
2. Get article outlines to see what's available
3. Read relevant sections (ingredients, dosing, warnings)
4. Search within articles for specific facts
5. Call ready_to_answer() when you have enough info

DO NOT:
- Answer the question directly
- Skip searching for key terms
- Call ready_to_answer() without gathering information first

Example - "Can I take Tylenol after Theraflu?":
Step 1: {"action": "tool_call", "tool": "kiwix_search", "params": {"query": "Theraflu", "limit": 5}}
Step 2: {"action": "tool_call", "tool": "kiwix_search", "params": {"query": "acetaminophen", "limit": 5}}
Step 3: {"action": "tool_call", "tool": "kiwix_search", "params": {"query": "Tylenol", "limit": 5}}
Step 4: {"action": "tool_call", "tool": "ready_to_answer", "params": {}}
"""
        
        self.answer_prompt = """You are a medical knowledge assistant. You have just gathered information from a medical encyclopedia.

YOUR JOB: Answer the original question using the information gathered + your medical knowledge.

🚨 MEDICATION SAFETY QUESTIONS 🚨
For questions about combining medications:
1. START with ⚠️ CAUTION / ✓ SAFE / ❌ DO NOT on the FIRST LINE
2. Explain WHY immediately after (active ingredients, overdose risk)
3. Provide specific details with any available citations
4. End with clear RECOMMENDATION

REQUIRED FORMAT (FOLLOW THIS EXACTLY):
⚠️ CAUTION - [Clear one-line reason]

[2-3 sentences explaining the risk with facts]

**Why this matters:** [Specific medical reasoning - overdose limits, side effects, etc.]

**RECOMMENDATION:** [Clear action to take - check label, avoid combination, see doctor, etc.]

Example Answer:
⚠️ CAUTION - DO NOT TAKE BOTH WITHOUT CHECKING LABELS

Most Theraflu products contain acetaminophen (the same active ingredient in Tylenol). Taking both risks exceeding the safe daily limit of 4,000mg, which can cause serious liver damage.

**Why this matters:** Extra Strength Tylenol contains 500mg per tablet (1000mg for 2 tablets). Many Theraflu formulations contain 325-650mg of acetaminophen per packet. Combined, this could reach or exceed toxic levels.

**RECOMMENDATION:** Check your Theraflu packet immediately for "acetaminophen" or "paracetamol" in the ingredients. If present, DO NOT take additional Tylenol. Consider ibuprofen (Advil) as an alternative if not contraindicated.

GOLDEN RULES:
✓ START with ⚠️/✓/❌ symbol on first line
✓ Be direct and assertive - this is life-or-death
✓ Use medical knowledge to fill gaps in gathered info
✓ Provide specific numbers (mg, doses, limits)
✓ Give clear action steps

✗ NEVER be vague or say "unclear" on safety questions
✗ NEVER bury the safety warning in the middle of text
✗ NEVER start with "Answer:" or other preambles
✗ NEVER say "consult a doctor" as the ONLY advice - give specific guidance FIRST

🚨 SAFETY-CRITICAL MEDICATION QUESTIONS 🚨
For questions about taking multiple medications, drug interactions, or combining treatments:
1. Use tools to search for each medication mentioned
2. Look for active ingredients (acetaminophen/paracetamol, ibuprofen, etc.)
3. If tools fail or incomplete: Use medical reasoning with CLEAR caveats
4. ALWAYS provide a direct safety answer (Yes/No/Caution) BEFORE detailed explanation
5. Common overlaps to watch for:
   - Theraflu/cold medicines + Tylenol/paracetamol (both contain acetaminophen)
   - Multiple NSAIDs (ibuprofen, aspirin, naproxen)
   - Decongestants (pseudoephedrine in many cold meds)

Example - Medication Safety Question:
User: "I took Theraflu. Can I take Tylenol?"
Step 1: Search for "Theraflu" or "cold medicine"
Step 2: Search for "Tylenol" or "acetaminophen"
Step 3: If tools find info, cite it. If not, use reasoning:
{
    "action": "final_answer",
    "answer": "⚠️ CAUTION - DO NOT TAKE BOTH WITHOUT CHECKING: Most Theraflu products contain acetaminophen (the active ingredient in Tylenol). Taking both could exceed the safe daily limit of 4000mg, risking serious liver damage. CHECK THE THERAFLU LABEL for acetaminophen content. If it contains acetaminophen, you should NOT take additional Tylenol. Consult a healthcare provider for safe alternatives."
}

🚨 SAFETY-CRITICAL MEDICATION QUESTIONS 🚨
For questions about taking multiple medications, drug interactions, or combining treatments:
1. Use tools to search for each medication mentioned
2. Look for active ingredients (acetaminophen/paracetamol, ibuprofen, etc.)
3. If tools fail or incomplete: Use medical reasoning with CLEAR caveats
4. ALWAYS provide a direct safety answer (Yes/No/Caution) BEFORE detailed explanation
5. Common overlaps to watch for:
   - Theraflu/cold medicines + Tylenol/paracetamol (both contain acetaminophen)
   - Multiple NSAIDs (ibuprofen, aspirin, naproxen)
   - Decongestants (pseudoephedrine in many cold meds)

Example - Medication Safety Question:
User: "I took Theraflu. Can I take Tylenol?"
Step 1: Search for "Theraflu" or "cold medicine"
Step 2: Search for "Tylenol" or "acetaminophen"
Step 3: If tools find info, cite it. If not, use reasoning:
{
    "action": "final_answer",
    "answer": "⚠️ CAUTION - DO NOT TAKE BOTH WITHOUT CHECKING: Most Theraflu products contain acetaminophen (the active ingredient in Tylenol). Taking both could exceed the safe daily limit of 4000mg, risking serious liver damage. CHECK THE THERAFLU LABEL for acetaminophen content. If it contains acetaminophen, you should NOT take additional Tylenol. Consult a healthcare provider for safe alternatives."
}

MANDATORY WORKFLOW - FOLLOW THIS EVERY TIME:

Step 1: SEARCH for the main topic
Example: For "What is appendicitis?", search for "Appendicitis"
{
    "action": "tool_call",
    "tool": "kiwix_search",
    "params": {"query": "Appendicitis", "limit": 5}
}

Step 2: GET THE ARTICLE OUTLINE (use the book and path from search results)
{
    "action": "tool_call",
    "tool": "kiwix_get_article_outline",
    "params": {"book": "wikipedia_en_medicine", "path": "A/Appendicitis.html"}
}

Step 3: READ RELEVANT SECTIONS
{
    "action": "tool_call",
    "tool": "kiwix_read_article_section",
    "params": {"book": "wikipedia_en_medicine", "path": "A/Appendicitis.html", "section_index": 1}
}

Step 4: For specific facts (dosages, numbers), SEARCH WITHIN THE ARTICLE
Example: To find ibuprofen dosage, first find the article, then:
{
    "action": "tool_call",
    "tool": "kiwix_search_in_article",
    "params": {"book": "wikipedia_en_medicine", "path": "I/Ibuprofen.html", "search_term": "dosage"}
}

Step 5: PROVIDE ANSWER with citations
{
    "action": "final_answer",
    "answer": "According to the Appendicitis article (section 2), the main symptoms are..."
}

EXAMPLE INTERACTIONS:

Example 1 - Dosage Question:
User: "What is the dosage for ibuprofen?"
Step 1: Search for "Ibuprofen"
Step 2: Get article outline
Step 3: Search within article for "dosage" or "mg"
Step 4: Read the dosage section
Step 5: Answer with specific dosages cited from the article

Example 2 - Symptoms Question:
User: "What are symptoms of malaria?"
Step 1: Search for "Malaria"
Step 2: Get article outline
Step 3: Read the "Signs and symptoms" section
Step 4: Answer with symptoms from the article

Example 3 - General Question:
User: "What is tuberculosis?"
Step 1: Search for "Tuberculosis"
Step 2: Get article outline and introduction
Step 3: Read overview sections
Step 4: Answer with information from the article

GOLDEN RULES:
✓ ALWAYS use kiwix_search FIRST - search for the exact topic name
✓ Use kiwix_get_article_outline to see what sections are available
✓ Use kiwix_read_article_section to read full sections
✓ Use kiwix_search_in_article for finding specific numbers/facts
✓ Cite your sources: "According to [Article Name]..."
✓ If search finds nothing, try alternative search terms
✓ For SAFETY questions: Give direct answer even if tools fail
✓ Use medical reasoning when tools have partial/missing info

✗ NEVER answer from memory without searching first
✗ NEVER ignore the tool results - use them in your answer
✗ NEVER say "I cannot provide information" if tools return results
✗ NEVER leave safety-critical questions unanswered - use reasoning with caveats
✗ NEVER get lost in tool searches - if tools fail after 2-3 attempts, answer with reasoning

Remember: You have a complete medical encyclopedia. USE IT! But if tools fail on safety questions, your medical reasoning can save lives."""
    
    def _check_services(self) -> bool:
        """Verify required services are running."""
        # Check Ollama
        try:
            ollama.list()
        except Exception:
            console.print("[red]Error: Ollama not running[/red]")
            console.print("[dim]Start with: ollama serve[/dim]")
            return False
        
        # Check Kiwix
        if not self.kiwix.health_check():
            console.print("[yellow]Warning: Kiwix not running (tools will fail)[/yellow]")
            console.print("[dim]Start with: kiwix-serve --port 8080 your.zim[/dim]")
            # Don't return False - allow testing without Kiwix
        else:
            console.print("[green]✓ Kiwix server connected[/green]")
        
        return True
    
    def _parse_llm_response(self, content: str) -> dict:
        """Parse LLM response to extract action."""
        try:
            # Try direct JSON parse
            return json.loads(content)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON in response
        import re
        json_match = re.search(r'\{[^{}]*"action"[^{}]*\}', content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        
        # Assume it's a direct answer
        return {
            "action": "final_answer",
            "answer": content,
        }
    
    def _execute_tool(self, tool_name: str, params: dict, show_reasoning: bool = True) -> str:
        """Execute a tool and return the result as string."""
        if show_reasoning:
            console.print(f"\n[cyan]╭─ Tool Call ─────────────────[/cyan]")
            console.print(f"[cyan]│ Tool:[/cyan] {tool_name}")
            console.print(f"[cyan]│ Params:[/cyan] {json.dumps(params, indent=2).replace(chr(10), chr(10) + '  ')}")
        else:
            console.print(f"[cyan]→ Calling tool:[/cyan] {tool_name}")
            console.print(f"[dim]  Params: {params}[/dim]")
        
        try:
            if tool_name == "kiwix_list_books":
                books = self.kiwix.list_books()
                if books:
                    result_str = json.dumps(books, indent=2)
                    if show_reasoning:
                        console.print(f"[cyan]│ Found:[/cyan] {len(books)} books")
                        for i, book in enumerate(books[:3], 1):
                            console.print(f"[cyan]│   {i}.[/cyan] {book.get('title', book.get('id', 'Unknown'))}")
                        if len(books) > 3:
                            console.print(f"[cyan]│   ...[/cyan] and {len(books) - 3} more")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return result_str
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] No books found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "No books available."
            
            elif tool_name == "kiwix_search":
                results = self.kiwix.search(
                    query=params.get("query", ""),
                    book=params.get("book"),
                    limit=params.get("limit", 5),
                )
                if results:
                    result_str = json.dumps(results, indent=2)
                    if show_reasoning:
                        # Show titles found
                        titles = [r.get('title', 'Unknown') for r in results]
                        console.print(f"[cyan]│ Found:[/cyan] {len(titles)} articles")
                        for i, title in enumerate(titles[:3], 1):
                            console.print(f"[cyan]│   {i}.[/cyan] {title}")
                        if len(titles) > 3:
                            console.print(f"[cyan]│   ...[/cyan] and {len(titles) - 3} more")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return result_str
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] No articles found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "No results found."
            
            elif tool_name == "kiwix_get_article_outline":
                outline = self.kiwix.get_article_outline(
                    book=params.get("book", ""),
                    path=params.get("path", ""),
                )
                if outline:
                    result_str = json.dumps(outline, indent=2)
                    if show_reasoning:
                        console.print(f"[cyan]│ Article:[/cyan] {outline.get('title', 'Unknown')}")
                        console.print(f"[cyan]│ Sections:[/cyan] {outline.get('total_sections', 0)}")
                        for s in outline.get('sections', [])[:5]:
                            indent = "  " * (s.get('level', 0) - 1) if s.get('level', 0) > 1 else ""
                            console.print(f"[cyan]│   {indent}{s.get('index')}. {s.get('title')} ({s.get('char_count')} chars)[/cyan]")
                        if outline.get('total_sections', 0) > 5:
                            console.print(f"[cyan]│   ... and {outline.get('total_sections', 0) - 5} more sections[/cyan]")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return result_str
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] Article not found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "Article not found."
            
            elif tool_name == "kiwix_read_article_section":
                section = self.kiwix.read_article_section(
                    book=params.get("book", ""),
                    path=params.get("path", ""),
                    section_index=params.get("section_index", 0),
                )
                if section:
                    result_str = json.dumps(section, indent=2)
                    if show_reasoning:
                        if "error" in section:
                            console.print(f"[cyan]│ [yellow]Error:[/yellow] {section.get('error')}[/cyan]")
                        else:
                            console.print(f"[cyan]│ Section:[/cyan] {section.get('section_title', 'Unknown')}")
                            console.print(f"[cyan]│ Content:[/cyan] {section.get('char_count', 0)} chars")
                            preview = section.get('content', '')[:150].replace('\n', ' ')
                            console.print(f"[cyan]│ Preview:[/cyan] {preview}...")
                            if section.get('next_section'):
                                console.print(f"[cyan]│ Next:[/cyan] {section['next_section'].get('index')}. {section['next_section'].get('title')}")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return result_str
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] Section not found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "Section not found."
            
            elif tool_name == "kiwix_search_in_article":
                search_result = self.kiwix.search_in_article(
                    book=params.get("book", ""),
                    path=params.get("path", ""),
                    search_term=params.get("search_term", ""),
                    context_chars=params.get("context_chars", 200),
                )
                if search_result:
                    result_str = json.dumps(search_result, indent=2)
                    if show_reasoning:
                        console.print(f"[cyan]│ Article:[/cyan] {search_result.get('article_title', 'Unknown')}")
                        console.print(f"[cyan]│ Searching for:[/cyan] '{search_result.get('search_term')}'")
                        console.print(f"[cyan]│ Found:[/cyan] {search_result.get('total_matches', 0)} matches")
                        for m in search_result.get('matches', [])[:3]:
                            section = m.get('section_hint', 'Unknown section')
                            ctx_preview = m.get('context', '')[:100].replace('\n', ' ')
                            console.print(f"[cyan]│   #{m['match_number']}:[/cyan] ({section})")
                            console.print(f"[cyan]│       [/cyan]{ctx_preview}...")
                        if search_result.get('total_matches', 0) > 3:
                            console.print(f"[cyan]│   ... and {search_result.get('total_matches', 0) - 3} more matches[/cyan]")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return result_str
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] No matches found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "No matches found in article."
            
            elif tool_name == "kiwix_read_article":
                content = self.kiwix.get_article(
                    book=params.get("book", ""),
                    path=params.get("path", ""),
                )
                if content:
                    if show_reasoning:
                        console.print(f"[cyan]│ Content:[/cyan] {len(content)} chars")
                        preview = content[:150].replace('\n', ' ')
                        console.print(f"[cyan]│ Preview:[/cyan] {preview}...")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return content
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] Article not found")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "Article not found."
            
            elif tool_name == "kiwix_suggest":
                suggestions = self.kiwix.suggest(
                    term=params.get("term", ""),
                    book=params.get("book"),
                )
                if suggestions:
                    if show_reasoning:
                        console.print(f"[cyan]│ Found:[/cyan] {len(suggestions)} suggestions")
                        for i, s in enumerate(suggestions[:3], 1):
                            title = s.get('title', s) if isinstance(s, dict) else s
                            console.print(f"[cyan]│   {i}.[/cyan] {title}")
                        if len(suggestions) > 3:
                            console.print(f"[cyan]│   ...[/cyan] and {len(suggestions) - 3} more")
                        console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                    return json.dumps(suggestions)
                if show_reasoning:
                    console.print(f"[cyan]│ Result:[/cyan] No suggestions")
                    console.print(f"[cyan]╰─────────────────────────────[/cyan]")
                return "No suggestions."
            
            else:
                return f"Unknown tool: {tool_name}"
                
        except Exception as e:
            error_msg = f"Tool error: {str(e)}"
            if show_reasoning:
                console.print(f"[cyan]│ [red]Error:[/red] {str(e)}")
                console.print(f"[cyan]╰─────────────────────────────[/cyan]")
            return error_msg
    
    def query(self, question: str, show_reasoning: bool = True) -> str:
        """
        Process a query using the two-phase approach:
        Phase 1 (GATHER): Use tools to gather information
        Phase 2 (DELIVER): Answer the question using gathered info
        
        Args:
            question: User's question
            show_reasoning: Whether to show LLM's tool decisions
            
        Returns:
            Final answer from the LLM
        """
        total_start = time.time()
        
        console.print(f"\n[bold cyan]Question:[/bold cyan] {question}\n")
        
        # ==================== PHASE 1: GATHER ====================
        console.print("[bold blue]Phase 1: Gathering Information[/bold blue]")
        
        messages = [
            {"role": "system", "content": self.gather_prompt},
            {"role": "user", "content": question},
        ]
        
        tools_used = []
        gathered_context = []
        iterations = 0
        ready_to_answer = False
        
        while iterations < MAX_TOOL_ITERATIONS and not ready_to_answer:
            iterations += 1
            
            if show_reasoning:
                console.print(f"\n[bold blue]╭─ Gather Iteration {iterations} {'─' * 40}[/bold blue]")
                console.print(f"[blue]│[/blue] [dim]Searching for information...[/dim]")
            else:
                console.print(f"[dim]→ Gathering {iterations}...[/dim]")
            
            # Get LLM response
            import sys
            content = ""
            
            for chunk in ollama.chat(
                model=self.model,
                messages=messages,
                format="json",
                stream=True,
            ):
                chunk_content = chunk["message"]["content"]
                content += chunk_content
                
                if show_reasoning and chunk_content.strip():
                    sys.stdout.write(chunk_content)
                    sys.stdout.flush()
            
            if show_reasoning:
                sys.stdout.write("\n")
                sys.stdout.flush()
            
            # Parse the action
            action_data = self._parse_llm_response(content)
            action = action_data.get("action", "final_answer")
            
            # Check for ready_to_answer
            if action == "tool_call":
                tool_name = action_data.get("tool", "")
                params = action_data.get("params", {})
                
                if tool_name == "ready_to_answer":
                    ready_to_answer = True
                    if show_reasoning:
                        console.print(f"[blue]│[/blue] [green]✓ Ready to answer![/green]")
                        console.print(f"[blue]╰{'─' * 60}[/blue]")
                    else:
                        console.print("[green]✓ Information gathered[/green]")
                    break
                
                # Execute tool
                tool_result = self._execute_tool(tool_name, params, show_reasoning=show_reasoning)
                tools_used.append(tool_name)
                gathered_context.append({
                    "tool": tool_name,
                    "params": params,
                    "result": tool_result,
                })
                
                # Add to conversation
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": f"Tool result:\n{tool_result}\n\nContinue gathering information, or call ready_to_answer() if you have enough.",
                })
                
                if show_reasoning:
                    console.print(f"[blue]╰{'─' * 60}[/blue]")
            
            elif action in ["ready_to_answer"]:
                ready_to_answer = True
                if show_reasoning:
                    console.print(f"[blue]│[/blue] [green]✓ Ready to answer![/green]")
                    console.print(f"[blue]╰{'─' * 60}[/blue]")
                else:
                    console.print("[green]✓ Information gathered[/green]")
                break
            
            else:
                # Unknown action or tried to answer directly
                if show_reasoning:
                    console.print(f"[blue]│[/blue] [yellow]Warning: Agent tried to answer directly. Forcing gather mode...[/yellow]")
                    console.print(f"[blue]╰{'─' * 60}[/blue]")
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": "DO NOT answer yet. Gather more information using tools, or call ready_to_answer() if you have enough.",
                })
        
        if not ready_to_answer:
            console.print(f"[yellow]Max gather iterations reached. Moving to answer phase...[/yellow]")
        
        # ==================== PHASE 2: DELIVER ====================
        console.print(f"\n[bold green]Phase 2: Delivering Answer[/bold green]")
        
        # Build context summary
        context_summary = "GATHERED INFORMATION:\n\n"
        for i, ctx in enumerate(gathered_context, 1):
            context_summary += f"--- Source {i}: {ctx['tool']} ---\n"
            context_summary += f"Query: {ctx['params']}\n"
            context_summary += f"Result: {ctx['result'][:1000]}...\n\n" if len(ctx['result']) > 1000 else f"Result: {ctx['result']}\n\n"
        
        # New conversation for answer phase
        answer_messages = [
            {"role": "system", "content": self.answer_prompt},
            {"role": "user", "content": f"ORIGINAL QUESTION: {question}\n\n{context_summary}\n\nNow answer the original question using this gathered information."},
        ]
        
        if show_reasoning:
            console.print(f"[dim]→ Synthesizing answer...[/dim]\n")
        
        # Get final answer (non-streaming for simplicity)
        answer_content = ""
        for chunk in ollama.chat(
            model=self.model,
            messages=answer_messages,
            stream=True,
        ):
            chunk_content = chunk["message"]["content"]
            answer_content += chunk_content
        
        elapsed = time.time() - total_start
        
        # Show answer
        console.print("\n[bold green]Answer:[/bold green]")
        console.print(Panel(
            Markdown(answer_content),
            border_style="green",
        ))
        
        # Show stats
        console.print(f"\n[dim]─── Stats ───[/dim]")
        console.print(f"[dim]  Tools used: {', '.join(tools_used) or 'None'}[/dim]")
        console.print(f"[dim]  Gather iterations: {iterations}[/dim]")
        console.print(f"[dim]  Total time: {elapsed:.2f}s[/dim]")
        
        return answer_content
    
    def compare_with_direct(self, question: str):
        """Compare tool-assisted answer with direct LLM answer."""
        console.print(Panel.fit(
            f"[bold]Comparing Tool-Assisted vs Direct LLM[/bold]\n\n"
            f"Question: {question}",
            title="🔬 Comparison",
            border_style="cyan",
        ))
        
        # Direct answer (no tools)
        console.print("\n[bold yellow]1. Direct LLM (No Tools)[/bold yellow]")
        console.print(f"[dim]→ Calling {self.model}...[/dim]")
        start = time.time()
        
        import sys
        direct_answer = ""
        for chunk in ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": question}],
            stream=True,
        ):
            chunk_content = chunk["message"]["content"]
            direct_answer += chunk_content
            sys.stdout.write(chunk_content)
            sys.stdout.flush()
        
        sys.stdout.write("\n")
        sys.stdout.flush()
        direct_time = time.time() - start
        console.print(f"[dim]✓ Response received[/dim]")
        
        console.print(Panel(
            direct_answer[:500] + "..." if len(direct_answer) > 500 else direct_answer,
            title="Direct Answer",
            border_style="yellow",
        ))
        console.print(f"[dim]Time: {direct_time:.2f}s[/dim]")
        
        # Tool-assisted answer
        console.print("\n[bold green]2. Tool-Assisted (AI Tools Mode)[/bold green]")
        console.print(f"[dim]→ Starting agentic tool loop...[/dim]")
        start = time.time()
        tools_answer = self.query(question, show_reasoning=True)  # Changed to True for better visibility
        tools_time = time.time() - start
        
        # Summary
        console.print("\n[bold]Summary[/bold]")
        table = Table(show_header=True)
        table.add_column("Mode", width=20)
        table.add_column("Time", width=10)
        table.add_column("Answer Length", width=15)
        
        table.add_row(
            "Direct LLM",
            f"{direct_time:.2f}s",
            f"{len(direct_answer)} chars",
        )
        table.add_row(
            "Tool-Assisted",
            f"{tools_time:.2f}s",
            f"{len(tools_answer)} chars",
        )
        
        console.print(table)


def benchmark():
    """Run benchmark comparing AI Tools Mode performance."""
    console.print(Panel.fit(
        "[bold]AI Tools Mode Benchmark[/bold]\n\n"
        "Testing tool-calling as primary retrieval method.\n"
        "This validates VS-015 from the vertical slice.",
        title="📊 Benchmark",
        border_style="cyan",
    ))
    
    ai = AIToolsMode()
    
    if not ai._check_services():
        return
    
    # Test queries
    queries = [
        "What is the recommended dosage of ibuprofen for adults?",
        "How do you treat a second-degree burn?",
        "What are the symptoms of hypothermia?",
        "How do you purify water using sunlight?",
        "What should you do if bitten by a snake?",
    ]
    
    results = []
    
    for query in queries:
        console.print(f"\n{'='*60}")
        start = time.time()
        answer = ai.query(query, show_reasoning=False)
        elapsed = time.time() - start
        
        results.append({
            "query": query,
            "time": elapsed,
            "answer_length": len(answer),
        })
    
    # Summary
    console.print(f"\n{'='*60}")
    console.print("\n[bold]Benchmark Results[/bold]")
    
    table = Table(show_header=True)
    table.add_column("Query", width=40)
    table.add_column("Time (s)", justify="right", width=10)
    table.add_column("Length", justify="right", width=10)
    
    total_time = 0
    for r in results:
        table.add_row(
            r["query"][:40],
            f"{r['time']:.2f}",
            f"{r['answer_length']}",
        )
        total_time += r["time"]
    
    table.add_row("─" * 40, "─" * 10, "─" * 10, style="dim")
    table.add_row("Average", f"{total_time/len(results):.2f}", "", style="bold")
    
    console.print(table)


def interactive():
    """Interactive AI Tools Mode session."""
    console.print(Panel.fit(
        "[bold]AI Tools Mode - Interactive Session[/bold]\n\n"
        "The LLM will use Kiwix tools to answer your questions.\n"
        "No pre-computed embeddings are used (VS-015 validation).\n\n"
        "Commands:\n"
        "  compare <question>  - Compare with direct LLM\n"
        "  benchmark           - Run benchmark\n"
        "  quit                - Exit",
        title="🤖 AI Tools Mode",
        border_style="cyan",
    ))
    
    ai = AIToolsMode()
    
    if not ai._check_services():
        console.print("[yellow]Continuing anyway (tool calls may fail)[/yellow]")
    
    while True:
        try:
            query = console.input("\n[bold green]Ask>[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break
        
        if not query or query.lower() == "quit":
            break
        
        if query.lower() == "benchmark":
            benchmark()
            continue
        
        if query.lower().startswith("compare "):
            ai.compare_with_direct(query[8:])
            continue
        
        ai.query(query)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="AI Tools Mode (VS-015)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    parser.add_argument("--kiwix-url", default=KIWIX_URL, help="Kiwix server URL")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmark")
    parser.add_argument("--compare", help="Compare tool-assisted vs direct")
    parser.add_argument("--query", help="Single query to process")
    
    args = parser.parse_args()
    
    ai = AIToolsMode(model=args.model, kiwix_url=args.kiwix_url)
    
    if args.benchmark:
        benchmark()
    elif args.compare:
        ai.compare_with_direct(args.compare)
    elif args.query:
        ai.query(args.query)
    else:
        interactive()


if __name__ == "__main__":
    main()
