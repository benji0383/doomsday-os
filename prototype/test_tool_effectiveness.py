"""
Test script to evaluate if tools actually improve medical answers.
Runs multiple medical questions and compares tool-assisted vs direct LLM.
"""

import json
import time
from ai_tools_mode import AIToolsMode
import ollama
from rich.console import Console

console = Console()

# Test questions covering different types of medical queries
TEST_QUESTIONS = [
    "What are the symptoms of appendicitis?",
    "What causes type 2 diabetes?",
    "How do you treat a sprained ankle?",
    "What is the normal dosage for aspirin?",
    "What are the side effects of penicillin?",
    "What is tuberculosis?",
    "How is malaria transmitted?",
    "What causes high blood pressure?",
]

def get_direct_answer(question: str, model: str = "qwen3:1.7b") -> tuple[str, float]:
    """Get answer from LLM without tools."""
    start = time.time()
    content = ""
    
    for chunk in ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": "You are a medical knowledge assistant. Provide accurate, concise information."},
            {"role": "user", "content": question}
        ],
        stream=True,
    ):
        content += chunk["message"]["content"]
    
    elapsed = time.time() - start
    return content, elapsed


def get_tool_assisted_answer(question: str, model: str = "qwen3:1.7b") -> tuple[str, float, list]:
    """Get answer using tool-assisted mode."""
    ai = AIToolsMode(model=model)
    
    # Capture the answer by running query with show_reasoning=False
    answer = ai.query(question, show_reasoning=False)
    
    # Return answer (we'll need to track tools separately)
    return answer, 0.0, []


def run_comparison_tests():
    """Run all test questions and save results."""
    results = []
    
    console.print("\n[bold cyan]Starting Tool Effectiveness Tests[/bold cyan]\n")
    
    for i, question in enumerate(TEST_QUESTIONS, 1):
        console.print(f"\n[bold yellow]═══ Test {i}/{len(TEST_QUESTIONS)} ═══[/bold yellow]")
        console.print(f"[cyan]Q:[/cyan] {question}\n")
        
        # Get direct answer
        console.print("[dim]→ Getting direct LLM answer...[/dim]")
        try:
            direct_answer, direct_time = get_direct_answer(question)
            console.print(f"[green]✓[/green] Direct answer: {len(direct_answer)} chars in {direct_time:.1f}s")
        except Exception as e:
            console.print(f"[red]✗ Direct answer failed: {e}[/red]")
            direct_answer, direct_time = f"ERROR: {e}", 0.0
        
        # Get tool-assisted answer
        console.print("[dim]→ Getting tool-assisted answer...[/dim]")
        try:
            tool_answer, tool_time, tools_used = get_tool_assisted_answer(question)
            console.print(f"[green]✓[/green] Tool answer: {len(tool_answer)} chars")
        except Exception as e:
            console.print(f"[red]✗ Tool answer failed: {e}[/red]")
            tool_answer, tool_time, tools_used = f"ERROR: {e}", 0.0, []
        
        # Store results
        results.append({
            "question": question,
            "direct_answer": direct_answer,
            "direct_time": direct_time,
            "tool_answer": tool_answer,
            "tool_time": tool_time,
            "tools_used": tools_used,
        })
        
        # Brief wait between tests
        time.sleep(2)
    
    # Save results
    output_file = "tool_effectiveness_results.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)
    
    console.print(f"\n[bold green]✓ Results saved to {output_file}[/bold green]")
    
    # Print summary
    console.print("\n[bold cyan]═══ Summary ═══[/bold cyan]")
    for i, result in enumerate(results, 1):
        console.print(f"\n{i}. {result['question']}")
        console.print(f"   Direct: {len(result['direct_answer'])} chars")
        console.print(f"   Tool:   {len(result['tool_answer'])} chars")
        console.print(f"   Tools:  {', '.join(result['tools_used']) if result['tools_used'] else 'None'}")


if __name__ == "__main__":
    run_comparison_tests()
