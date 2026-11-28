"""Drop unsolicited CDB/LCI equivalence arguments before tool validation."""

import re
import unicodedata
from collections.abc import Mapping
from typing import Any

from langchain.agents.middleware import wrap_tool_call
from langchain.messages import HumanMessage

from investiq.tools.compare_investments import compare_investments


_EQUIVALENCE_REQUEST = re.compile(
    r"\b(?:equival\w*|igual\w*)\b|\bmesm[oa]\s+(?:taxa|rendimento|retorno)\b"
)
_NEGATED_EQUIVALENCE = re.compile(
    r"\b(?:nao|sem)\b.{0,45}\b(?:equival\w*|igual\w*)\b|"
    r"\b(?:dispenso|desconsider\w*)\b.{0,45}\b(?:equival\w*|igual\w*)\b"
)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def user_requested_equivalence(messages: list[Any]) -> bool:
    """Return whether the latest user message explicitly asks for equivalence."""
    latest = next((message for message in reversed(messages) if isinstance(message, HumanMessage)), None)
    if latest is None or not isinstance(latest.content, str):
        return False
    text = _normalize(latest.content)
    if _NEGATED_EQUIVALENCE.search(text):
        return False
    return _EQUIVALENCE_REQUEST.search(text) is not None


async def _guard_comparison_equivalence(request, handler):
    call = request.tool_call
    if call.get("name") != compare_investments.name:
        return await handler(request)

    args = call.get("args")
    if not isinstance(args, Mapping) or "equivalent_lci_for" not in args:
        return await handler(request)

    state = request.state
    messages = state.get("messages", []) if isinstance(state, Mapping) else []
    if user_requested_equivalence(messages):
        return await handler(request)

    # Copy both levels so the original model call remains available unchanged.
    updated_call = {**call, "args": {**args}}
    updated_call["args"].pop("equivalent_lci_for", None)
    return await handler(request.override(tool_call=updated_call))


guard_comparison_equivalence = wrap_tool_call(_guard_comparison_equivalence)
