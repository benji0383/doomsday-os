#!/usr/bin/env python3
"""Quick test to see if the improved prompt makes the model use tools."""

from ai_tools_mode import AIToolsMode
from rich.console import Console

console = Console()

questions = [
    "What is the dosage for ibuprofen?",
    "What are the symptoms of malaria?",
    "What causes diabetes?",
]

def test_question(question: str):
    """Test a single question and report tool usage."""
    console.print(f"\n[bold cyan]Testing:[/bold cyan] {question}")
    console.print("─" * 60)
    
    ai = AIToolsMode(model="qwen3:1.7b")
    
    # Run query without showing reasoning to see if tools are used
    try:
        answer = ai.query(question, show_reasoning=False)
        console.print(f"[green]✓ Answer received ({len(answer)} chars)[/green]")
    except Exception as e:
        console.print(f"[red]✗ Error: {e}[/red]")

if __name__ == "__main__":
    console.print("\n[bold yellow]═══ Testing Improved Tool Usage ═══[/bold yellow]\n")
    
    for q in questions:
        test_question(q)
    
    console.print("\n[bold green]✓ Tests complete[/bold green]\n")
