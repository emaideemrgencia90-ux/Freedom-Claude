from __future__ import annotations

import ast
import math
import operator
import re
from typing import Any


_ALLOWED_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_ALLOWED_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class ToolInputError(ValueError):
    pass


def calculate(expression: str) -> float | int:
    if not expression or len(expression) > 200:
        raise ToolInputError("Expression must contain 1–200 characters.")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ToolInputError("Invalid mathematical expression.") from exc

    def visit(node: ast.AST, depth: int = 0) -> float | int:
        if depth > 20:
            raise ToolInputError("Expression is too complex.")
        if isinstance(node, ast.Expression):
            return visit(node.body, depth + 1)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
            if abs(value) > 1e12:
                raise ToolInputError("Number is outside the allowed range.")
            return value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINARY:
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)
            if isinstance(node.op, ast.Pow) and abs(right) > 12:
                raise ToolInputError("Exponent magnitude must be at most 12.")
            try:
                value = _ALLOWED_BINARY[type(node.op)](left, right)
            except (ArithmeticError, OverflowError, ValueError) as exc:
                raise ToolInputError("Calculation is undefined or outside the allowed range.") from exc
            if not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 1e100:
                raise ToolInputError("Result is outside the allowed range.")
            return value
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
            return _ALLOWED_UNARY[type(node.op)](visit(node.operand, depth + 1))
        raise ToolInputError("Only basic arithmetic, parentheses and numeric values are allowed.")

    return visit(tree)


def text_stats(text: str) -> dict[str, Any]:
    if len(text) > 20000:
        raise ToolInputError("Text must be at most 20,000 characters.")
    words = re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE)
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    return {
        "characters": len(text),
        "characters_without_spaces": len(re.sub(r"\s", "", text)),
        "words": len(words),
        "sentences": len(sentences),
        "lines": len(text.splitlines()) if text else 0,
    }
