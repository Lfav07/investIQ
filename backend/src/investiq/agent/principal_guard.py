"""Fail closed when a CDB simulation principal is not user-grounded."""

import json
import math
import re
from collections.abc import Mapping
from typing import Any

from langchain.agents.middleware import wrap_tool_call
from langchain.messages import HumanMessage, ToolMessage

from investiq.tools.simulate_cdb import simulate_cdb, simulate_cdb_cdi
from investiq.tools.simulate_cdb_contributions import simulate_cdb_contributions


_NUMBER = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
_SCALE = r"(?:mil|milh(?:ão|ões)|k)?"
_AMOUNT = rf"(?P<amount>{_NUMBER})\s*(?P<scale>{_SCALE})"
_CURRENCY_AMOUNT = re.compile(rf"R\$\s*{_AMOUNT}(?![\w%])", re.IGNORECASE)
_REAIS_AMOUNT = re.compile(rf"\b{_AMOUNT}\s+reais\b", re.IGNORECASE)
_LABELED_AMOUNT = re.compile(
    rf"\b(?:principal|valor|aporte|aplicação|aplicacao|investimento)"
    rf"\s+(?:(?:no\s+)?valor\s+de\s+|de\s+|em\s+)?"
    rf"(?:R\$\s*)?{_AMOUNT}(?![\w%])",
    re.IGNORECASE,
)
_ACTION_AMOUNT = re.compile(
    rf"\b(?:aplicar(?:ei|ia)?|investir(?:ei|ia)?|aportar(?:ei|ia)?)"
    rf"\s+(?:(?:até|por|de|em)\s+)?(?:R\$\s*)?{_AMOUNT}(?![\w%])",
    re.IGNORECASE,
)
_WITH_AMOUNT = re.compile(
    rf"\bcom\s+(?:R\$\s*)?{_AMOUNT}"
    rf"(?!\s*(?:%|por\s+cento|mes(?:es)?|anos?|dias?\b|dias\s+úteis))",
    re.IGNORECASE,
)
_TEXT_NUMBER = (
    r"(?:um|uma|dois|duas|três|tres|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|"
    r"treze|quatorze|catorze|quinze|dezesseis|dezassete|dezessete|dezoito|dezenove|"
    r"vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|cento)"
)
_TEXT_AMOUNT = re.compile(
    rf"\b(?P<words>{_TEXT_NUMBER}(?:\s+e\s+{_TEXT_NUMBER})?)"
    r"\s+(?P<scale>mil|milhão|milhões|reais)\b",
    re.IGNORECASE,
)
_UNKNOWN_PRINCIPAL = re.compile(
    r"\b(?:não\s+sei|não\s+defini|não\s+decidi|não\s+tenho\s+(?:um\s+)?valor)"
    r"\b.{0,80}\b(?:quanto|valor|principal|aplicar|investir|aporte)\b",
    re.IGNORECASE | re.DOTALL,
)
_SIMULATION_TOOLS = {simulate_cdb.name, simulate_cdb_cdi.name, simulate_cdb_contributions.name}
_CLARIFICATION = "Qual valor você pretende aplicar no CDB? Preciso do principal para fazer a simulação."


def _message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            block["text"] for block in content
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        )
    return ""


def _parse_amount(number: str, scale: str | None) -> float | None:
    normalized_scale = (scale or "").casefold().strip()
    multiplier = (1_000_000 if normalized_scale.startswith("milh") else
                  1_000 if normalized_scale in {"mil", "k"} else 1)
    normalized = number
    if "." in normalized and "," in normalized:
        normalized = normalized.replace(".", "").replace(",", ".")
    elif "," in normalized:
        normalized = normalized.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", normalized):
        normalized = normalized.replace(".", "")
    try:
        value = float(normalized) * multiplier
    except ValueError:
        return None
    return value if math.isfinite(value) and value > 0 else None


def _parse_text_amount(words: str, scale: str) -> float | None:
    values = {
        "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3,
        "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
        "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14,
        "catorze": 14, "quinze": 15, "dezesseis": 16, "dezassete": 17,
        "dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20,
        "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60,
        "setenta": 70, "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100,
    }
    number = sum(values.get(part, 0) for part in re.split(r"\s+e\s+", words.casefold()))
    normalized_scale = scale.casefold()
    multiplier = 1_000_000 if normalized_scale.startswith("milh") else 1_000 if normalized_scale == "mil" else 1
    value = number * multiplier
    return float(value) if value > 0 else None


def _explicit_principals(text: str) -> set[float]:
    """Extract only currency or principal/action-context amounts, never naked rates/terms."""
    values: set[float] = set()
    for pattern in (_CURRENCY_AMOUNT, _REAIS_AMOUNT, _LABELED_AMOUNT, _ACTION_AMOUNT, _WITH_AMOUNT):
        for match in pattern.finditer(text):
            value = _parse_amount(match.group("amount"), match.group("scale"))
            if value is not None:
                values.add(value)
    for match in _TEXT_AMOUNT.finditer(text):
        value = _parse_text_amount(match.group("words"), match.group("scale"))
        if value is not None:
            values.add(value)
    return values


def principal_is_user_supplied(messages: list[Any], principal: Any) -> bool:
    """Check tool input against principal amounts explicitly stated by the user."""
    if isinstance(principal, bool) or not isinstance(principal, (int, float)) or not math.isfinite(principal):
        return False
    human_texts = [_message_text(message) for message in messages if isinstance(message, HumanMessage)]
    if not human_texts or _UNKNOWN_PRINCIPAL.search(human_texts[-1]):
        return False
    candidates = set().union(*(_explicit_principals(text) for text in human_texts))
    return any(math.isclose(float(principal), candidate, rel_tol=0, abs_tol=0.005) for candidate in candidates)


async def _guard_simulation_principal(request, handler):
    tool_call = request.tool_call
    if tool_call.get("name") not in _SIMULATION_TOOLS:
        return await handler(request)
    args = tool_call.get("args")
    args = args if isinstance(args, Mapping) else {}
    messages = request.state.get("messages", []) if isinstance(request.state, Mapping) else []
    if principal_is_user_supplied(messages, args.get("principal")):
        return await handler(request)

    blocked = {
        "error": _CLARIFICATION,
        "blocked_principal": True,
    }
    return ToolMessage(
        content=json.dumps(blocked, ensure_ascii=False),
        name=tool_call["name"],
        tool_call_id=tool_call["id"],
        status="success",
    )


guard_simulation_principal = wrap_tool_call(_guard_simulation_principal)
