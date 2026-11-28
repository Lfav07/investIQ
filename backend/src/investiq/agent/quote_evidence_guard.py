"""Conservative fallback for quote requests that produced no provider evidence."""

import re
from collections.abc import Iterable


_QUOTE_REQUEST = re.compile(
    r"\b(?:pre[cç]o|cota[cç][aã]o|cot[aá]|valor)\b.{0,100}"
    r"\b(?:a[cç][aã]o|a[cç][oõ]es|ticker|papel|ativo|empresa)\b"
    r"|\b(?:a[cç][aã]o|a[cç][oõ]es|ticker|papel|ativo)\b.{0,100}"
    r"\b(?:pre[cç]o|cota[cç][aã]o|cot[aá]|vale)\b",
    re.IGNORECASE,
)

QUOTE_TOOL_NAMES = frozenset({
    "get_stock_quote",
    "get_us_stock_quote",
    "get_china_stock",
    "get_european_stock_quote",
})

MISSING_QUOTE_EVIDENCE = (
    "Não consegui confirmar uma cotação nesta resposta. Nenhuma fonte de cotações "
    "foi consultada, então não posso afirmar se o ticker existe ou não em qualquer mercado. "
    "Tente novamente para consultar uma fonte apropriada."
)


def is_stock_quote_request(text: str) -> bool:
    """Match explicit requests for a stock price or quote, not general stock questions."""
    return bool(_QUOTE_REQUEST.search(text))


def missing_quote_evidence_response(text: str, tool_names: Iterable[str]) -> str | None:
    """Return a safe fallback only when a quote request used no quote provider."""
    if not is_stock_quote_request(text):
        return None
    if QUOTE_TOOL_NAMES.intersection(tool_names):
        return None
    return MISSING_QUOTE_EVIDENCE
