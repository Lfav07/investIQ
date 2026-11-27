"""Consulta fechamentos de ações europeias pela Alpha Vantage."""

import asyncio
import os
import re
import time
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal, TypedDict

import httpx
from langchain.tools import tool
from pydantic import Field
from backend.src.investiq.tools import _alpha_vantage

SOURCE = "https://www.alphavantage.co/query"
TTL_SECONDS = 3600
MAX_CACHE_SIZE = 128
BURST_RETRY_DELAY_SECONDS = 1.5
_cache: dict[tuple[str, str], tuple[float, dict]] = {}


class ProviderLimitError(Exception):
    """O fornecedor recusou a solicitação por limite de uso."""


# Regions are the provider's own search labels, not company domiciles.
EUROPEAN_REGIONS = frozenset({
    "united kingdom", "frankfurt", "xetra", "germany", "france", "paris",
    "netherlands", "amsterdam", "belgium", "brussels", "switzerland",
    "italy", "milan", "spain", "madrid", "portugal", "lisbon", "ireland",
    "denmark", "sweden", "norway", "finland", "austria", "greece",
    "poland", "iceland", "luxembourg", "czech republic", "hungary",
})


class Candidate(TypedDict):
    symbol: str
    name: str
    market: str
    currency: str
    instrument_type: str


class ToolResult(TypedDict, total=False):
    status: Literal["ok", "ambiguous", "error"]
    source: str
    fetched_at: str
    error: str
    candidates: list[Candidate]
    symbol: str
    name: str
    market: str
    currency: str
    instrument_type: str
    price: str
    reference_date: str
    quote_time: None
    price_type: str
    warning: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _failure(message: str) -> ToolResult:
    return {"status": "error", "error": message, "source": SOURCE, "fetched_at": _now()}


async def _request(client: httpx.AsyncClient, params: dict[str, str]) -> dict:
    for attempt in range(2):
        await _alpha_vantage.pace_request()
        response = await client.get(SOURCE, params=params)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Resposta inválida")
        messages = [payload[key].casefold() for key in ("Note", "Information") if isinstance(payload.get(key), str)]
        for message in messages:
            # The provider's burst message also advertises the daily quota, so a
            # mere mention of 25/day does not establish that it was exhausted.
            daily_exhausted = bool(re.search(r"(?:daily|per day|per-day|day's)[^.]*\b(?:exceeded|exhausted|reached|used up)\b|\b(?:exceeded|exhausted|reached|used up)\b[^.]*(?:daily|per day|per-day|day's)", message))
            per_second = bool(re.search(r"\b(?:request|requests|calls?)\s+per\s+second\b", message))
            burst = per_second and not daily_exhausted and ("spreading out" in message or not re.search(r"\b(?:daily|per day|per-day)\b", message))
            if burst and attempt == 0:
                await asyncio.sleep(BURST_RETRY_DELAY_SECONDS)
                break
            if any(term in message for term in ("rate limit", "requests per", "request per", "api call frequency", "daily limit")):
                raise ProviderLimitError
        else:
            if any(key in payload for key in ("Note", "Information", "Error Message")):
                raise ValueError("Fornecedor recusou a consulta")
            return payload
    raise ProviderLimitError


@tool
async def get_european_stock_quote(
    query: Annotated[str, Field(min_length=1, max_length=100, description="Nome da empresa ou símbolo exato da Alpha Vantage")],
    market: Annotated[str | None, Field(max_length=80, description="Região ou mercado exatamente como retornado pela busca")]=None,
) -> ToolResult:
    """Consulta o último fechamento disponível de uma ação europeia, não preço em tempo real.

    Se houver múltiplos candidatos, peça ao usuário para escolher símbolo e mercado;
    nunca infira a praça a partir do país da empresa ou de sufixos de outro fornecedor.
    """
    query = query.strip()
    market = market.strip() if market else None
    if not query:
        return _failure("Informe o nome ou símbolo da ação.")
    key = os.getenv("ALPHA_VANTAGE_API_KEY", "").strip()
    if not key:
        return _failure("A chave da Alpha Vantage não está configurada.")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            search = await _request(client, {"function": "SYMBOL_SEARCH", "keywords": query, "apikey": key})
            matches = search.get("bestMatches")
            if not isinstance(matches, list):
                raise ValueError("Busca inválida")
            candidates: list[Candidate] = []
            for item in matches:
                if not isinstance(item, dict):
                    continue
                values = [item.get(k) for k in ("1. symbol", "2. name", "3. type", "4. region", "8. currency")]
                if not all(isinstance(v, str) and v.strip() for v in values):
                    continue
                symbol, name, kind, region, currency = (v.strip() for v in values)
                if region.casefold() not in EUROPEAN_REGIONS or kind.casefold() != "equity":
                    continue
                if market and market.casefold() != region.casefold():
                    continue
                candidates.append({"symbol": symbol, "name": name, "market": region, "currency": currency, "instrument_type": kind})
            if not candidates:
                return _failure("Nenhuma ação europeia correspondente foi encontrada no mercado informado.")
            exact = [c for c in candidates if query.casefold() in (c["symbol"].casefold(), c["name"].casefold())]
            # A partial name is not sufficient evidence to select an instrument.
            selected = exact if exact else candidates
            if len(selected) != 1 or not exact:
                return {"status": "ambiguous", "candidates": selected, "source": SOURCE, "fetched_at": _now(), "warning": "Escolha o símbolo e o mercado desejados; confirme a classe do ativo."}
            candidate = selected[0]
            cache_key = (candidate["symbol"], candidate["market"])
            cached = _cache.get(cache_key)
            if cached and time.monotonic() < cached[0]:
                return cached[1].copy()
            data = await _request(client, {"function": "GLOBAL_QUOTE", "symbol": candidate["symbol"], "apikey": key})
        quote = data.get("Global Quote")
        if not isinstance(quote, dict) or quote.get("01. symbol") != candidate["symbol"]:
            raise ValueError("Cotação inválida")
        price = Decimal(str(quote["05. price"]))
        reference = date.fromisoformat(quote["07. latest trading day"])
        if not price.is_finite() or price <= 0 or reference > datetime.now(timezone.utc).date():
            raise ValueError("Preço ou data inválidos")
    except ProviderLimitError:
        return _failure("A Alpha Vantage recusou a consulta por limite de frequência ou de cota; tente novamente mais tarde.")
    except (httpx.HTTPError, ValueError, TypeError, KeyError, InvalidOperation):
        return _failure("Não foi possível obter uma cotação válida; verifique disponibilidade e limite do fornecedor.")
    result: ToolResult = {
        "status": "ok", **candidate, "price": str(price), "reference_date": reference.isoformat(),
        "quote_time": None, "price_type": "fechamento diário", "source": SOURCE, "fetched_at": _now(),
        "warning": "Último fechamento informado pelo fornecedor, não cotação em tempo real; horário indisponível.",
    }
    if len(_cache) >= MAX_CACHE_SIZE:
        _cache.pop(next(iter(_cache)))
    _cache[cache_key] = (time.monotonic() + TTL_SECONDS, result)
    return result.copy()
