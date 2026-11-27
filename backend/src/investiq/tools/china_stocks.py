"""Pesquisa e fechamento diário de ações continentais via Alpha Vantage."""

import os
import re
import time
from hashlib import sha256
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

import httpx
from langchain.tools import tool
from pydantic import BaseModel, Field, StringConstraints
from backend.src.investiq.tools import _alpha_vantage

SOURCE = "https://www.alphavantage.co/query"
TTL_SECONDS = 3600
MAX_CACHE = 128
_cache: dict[tuple[str, str, str], tuple[float, dict]] = {}
_SYMBOL = re.compile(r"^\d{6}\.(?:SHH|SHZ)$")


class Candidate(BaseModel):
    symbol: str
    name: str
    market: str
    currency: str | None = None
    type: str | None = None


class Result(BaseModel):
    status: Literal["candidates", "quote", "error"]
    source: str = SOURCE
    fetched_at: str
    candidates: list[Candidate] | None = None
    symbol: str | None = None
    name: str | None = None
    market: str | None = None
    currency: str | None = None
    price: str | None = None
    reference_date: str | None = None
    warning: str | None = None
    error_code: str | None = None
    error: str | None = None


def _result(status: Literal["candidates", "quote", "error"], **kwargs) -> dict:
    return Result(status=status, fetched_at=datetime.now(timezone.utc).isoformat(), **kwargs).model_dump(exclude_none=True)


def _error(code: str, message: str) -> dict:
    return _result("error", error_code=code, error=message)


async def _request(function: str, argument: dict, key: str) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        await _alpha_vantage.pace_request()
        response = await client.get(SOURCE, params={"function": function, **argument, "apikey": key})
        response.raise_for_status()
        payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Resposta inválida")
    return payload


def _provider_error(payload: dict) -> dict | None:
    if "Note" in payload or "Information" in payload:
        return _error("provider_limit_or_access", "O provedor limitou ou recusou o acesso aos dados.")
    if "Error Message" in payload:
        return _error("provider_error", "O provedor recusou a consulta ou a chave informada.")
    return None


@tool
async def get_china_stock(
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), Field(description="Nome da empresa para busca ou ticker exato com sufixo SHH ou SHZ")],
) -> dict:
    """Busca ações de Xangai e Shenzhen ou consulta o fechamento de um ticker exato.

    Por nome, retorna candidatos para o usuário escolher; use o ticker completo escolhido para consultar o preço. O valor é de fechamento diário, não cotação em tempo real. Hong Kong e ADRs não são abrangidos.
    """
    key = os.getenv("ALPHA_VANTAGE_API_KEY", "").strip()
    if not key:
        return _error("missing_api_key", "A chave Alpha Vantage não está configurada.")
    query = query.strip()
    symbol = query.upper()
    exact = bool(_SYMBOL.fullmatch(symbol))
    cache_key = (sha256(key.encode()).hexdigest(), "quote" if exact else "search", symbol if exact else query.casefold())
    cached = _cache.get(cache_key)
    if cached and time.monotonic() < cached[0]:
        return Result.model_validate(cached[1]).model_dump(exclude_none=True)
    try:
        payload = await _request("SYMBOL_SEARCH", {"keywords": symbol if exact else query}, key)
        error = _provider_error(payload)
        if error:
            return error
        matches = payload.get("bestMatches")
        if not isinstance(matches, list):
            raise ValueError("Lista inválida")
        candidates = []
        for item in matches:
            if not isinstance(item, dict):
                continue
            ticker, name = item.get("1. symbol"), item.get("2. name")
            if not isinstance(ticker, str) or not _SYMBOL.fullmatch(ticker) or not isinstance(name, str) or not name.strip():
                continue
            candidates.append(Candidate(symbol=ticker, name=name, market="Shanghai" if ticker.endswith(".SHH") else "Shenzhen", currency=item.get("8. currency") or None, type=item.get("3. type") or None))
        if not exact:
            result = _result("candidates", candidates=candidates, warning="Escolha um ticker completo para consultar o fechamento." if candidates else "Nenhum resultado confirmado para Xangai ou Shenzhen.")
        else:
            selected = [candidate for candidate in candidates if candidate.symbol == symbol]
            if len(selected) != 1:
                return _error("symbol_unverified", "Não foi possível identificar esse ticker de forma inequívoca na busca do provedor.")
            payload = await _request("GLOBAL_QUOTE", {"symbol": symbol}, key)
            error = _provider_error(payload)
            if error:
                return error
            quote = payload.get("Global Quote")
            if not isinstance(quote, dict) or not quote:
                return _error("quote_unavailable", "Não há fechamento disponível para esse ticker.")
            if quote.get("01. symbol") != symbol:
                raise ValueError("Ticker divergente")
            price = Decimal(quote["05. price"])
            reference = date.fromisoformat(quote["07. latest trading day"])
            if not price.is_finite() or price < 0 or reference > datetime.now(timezone(timedelta(hours=8))).date():
                raise ValueError("Preço ou data inválida")
            item = selected[0]
            warning = "Fechamento diário; não é cotação em tempo real. Confira a data do pregão."
            if (datetime.now(timezone(timedelta(hours=8))).date() - reference).days > 7:
                warning += " A data é antiga e o dado pode estar desatualizado."
            result = _result("quote", symbol=symbol, name=item.name, market=item.market, currency=item.currency, price=str(price), reference_date=reference.isoformat(), warning=warning)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            return _error("rate_limit", "O provedor atingiu o limite de consultas.")
        return _error("provider_unavailable", "O provedor está indisponível ou recusou a consulta.")
    except httpx.TimeoutException:
        return _error("timeout", "A consulta ao provedor excedeu o tempo limite.")
    except (httpx.HTTPError, ValueError, TypeError, KeyError, InvalidOperation):
        return _error("unavailable_or_invalid", "Não foi possível obter dados válidos do provedor.")
    if len(_cache) >= MAX_CACHE:
        _cache.pop(next(iter(_cache)))
    _cache[cache_key] = (time.monotonic() + TTL_SECONDS, result)
    return Result.model_validate(result).model_dump(exclude_none=True)
