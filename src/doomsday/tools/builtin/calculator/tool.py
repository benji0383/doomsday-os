"""
Calculator Tool - Evaluate mathematical expressions safely.

This tool provides a safe way to evaluate mathematical expressions
for dosage calculations, unit conversions, and other math needs.
"""

import ast
import math
import operator
from typing import Any

from doomsday.tools.base import ToolContext, ToolResult

# Allowed operations
SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

# Allowed functions from math module
SAFE_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    # Math functions
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "log": math.log,
    "log10": math.log10,
    "log2": math.log2,
    "exp": math.exp,
    "ceil": math.ceil,
    "floor": math.floor,
    "pow": pow,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "degrees": math.degrees,
    "radians": math.radians,
}

# Allowed constants
SAFE_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "inf": math.inf,
}


class SafeEvaluator(ast.NodeVisitor):
    """
    Safe evaluator for mathematical expressions using AST parsing.
    
    Only allows safe mathematical operations - no access to builtins,
    file system, or any dangerous operations.
    """

    def visit_Expression(self, node: ast.Expression) -> Any:
        return self.visit(node.body)

    def visit_Constant(self, node: ast.Constant) -> Any:
        """Handle numeric constants."""
        if isinstance(node.value, (int, float, complex)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")

    def visit_Name(self, node: ast.Name) -> Any:
        """Handle named constants like pi, e."""
        name = node.id.lower()
        if name in SAFE_CONSTANTS:
            return SAFE_CONSTANTS[name]
        raise ValueError(f"Unknown constant: {node.id}")

    def visit_BinOp(self, node: ast.BinOp) -> Any:
        """Handle binary operations like +, -, *, /."""
        op_type = type(node.op)
        if op_type not in SAFE_OPERATORS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")

        left = self.visit(node.left)
        right = self.visit(node.right)

        # Prevent division by zero
        if op_type in (ast.Div, ast.FloorDiv, ast.Mod) and right == 0:
            raise ValueError("Division by zero")

        # Limit power operations to prevent memory issues
        if op_type == ast.Pow and isinstance(right, (int, float)) and abs(right) > 1000:
            raise ValueError("Exponent too large (max 1000)")

        return SAFE_OPERATORS[op_type](left, right)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> Any:
        """Handle unary operations like -x, +x."""
        op_type = type(node.op)
        if op_type not in SAFE_OPERATORS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")

        operand = self.visit(node.operand)
        return SAFE_OPERATORS[op_type](operand)

    def visit_Call(self, node: ast.Call) -> Any:
        """Handle function calls like sqrt(x), sin(x)."""
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only simple function calls are allowed")

        func_name = node.func.id.lower()
        if func_name not in SAFE_FUNCTIONS:
            raise ValueError(f"Unknown function: {node.func.id}")

        # Evaluate arguments
        args = [self.visit(arg) for arg in node.args]

        # Handle keyword arguments (only for some functions)
        kwargs = {}
        for kw in node.keywords:
            kwargs[kw.arg] = self.visit(kw.value)

        try:
            return SAFE_FUNCTIONS[func_name](*args, **kwargs)
        except (ValueError, TypeError, OverflowError) as e:
            raise ValueError(f"Error in {func_name}(): {e}") from e

    def visit_List(self, node: ast.List) -> list:
        """Handle list literals for functions like min([1,2,3])."""
        return [self.visit(elem) for elem in node.elts]

    def visit_Tuple(self, node: ast.Tuple) -> tuple:
        """Handle tuple literals."""
        return tuple(self.visit(elem) for elem in node.elts)

    def generic_visit(self, node: ast.AST) -> Any:
        """Reject any other node types."""
        raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def safe_eval(expression: str) -> float | int | complex:
    """
    Safely evaluate a mathematical expression.
    
    Args:
        expression: Mathematical expression string
        
    Returns:
        Evaluated result
        
    Raises:
        ValueError: If expression is invalid or contains unsafe elements
    """
    # Limit expression length
    if len(expression) > 500:
        raise ValueError("Expression too long (max 500 characters)")

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"Invalid syntax: {e}") from e

    evaluator = SafeEvaluator()
    return evaluator.visit(tree)


async def execute(ctx: ToolContext, expression: str) -> ToolResult:
    """
    Evaluate a mathematical expression safely.
    
    Args:
        ctx: Tool context (not used for calculator)
        expression: Mathematical expression to evaluate
        
    Returns:
        ToolResult with the calculated value
    """
    try:
        result = safe_eval(expression)

        # Format result nicely
        if isinstance(result, float):
            # Handle very small/large numbers
            if abs(result) < 0.0001 or abs(result) > 1e10:
                formatted = f"{result:.6e}"
            elif result == int(result):
                formatted = str(int(result))
            else:
                formatted = f"{result:.6f}".rstrip("0").rstrip(".")
        else:
            formatted = str(result)

        return ToolResult(
            success=True,
            data={
                "expression": expression,
                "result": result,
                "formatted": formatted,
            },
            summary=f"Calculation: {expression} = {formatted}",
        )

    except ValueError as e:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error=str(e),
        )
    except Exception as e:
        return ToolResult(
            success=False,
            data=None,
            summary="",
            error=f"Calculation error: {e}",
        )
