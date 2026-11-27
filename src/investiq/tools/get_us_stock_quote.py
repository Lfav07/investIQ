"""Busca e cotação educativa de ações negociadas nos Estados Unidos."""

import hashlib
import os
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

import httpx
from langchain.tools import tool
from pydantic import BaseModel, Field, StringConstraints, ValidationError

BASE = "https://api.twelvedata.com"
_cache: dict[tuple, tuple[float, dict]] = {}
_calls: dict[str, list[float]] = {}
_daily: dict[tuple[str, str], int] = {}


class Candidate(BaseModel):
    symbol: str
    instrument_name: str
    exchange: str
    mic_code: str
    instrument_type: str
    country: str
    currency: str


class Quote(BaseModel):
    symbol: str
    exchange: str
    currency: str
    close: Decimal = Field(gt=0, allow_inf_nan=False)
    timestamp: int = Field(gt=0)
    last_quote_at: int | None = Field(default=None, gt=0)


class Result(BaseModel):
    status: Literal["ok", "ambiguous", "not_found", "error"]
    source: str
    fetched_at: str
    candidates: list[Candidate] | None = None
    quote: dict | None = None
    quotes: list[dict] | None = None
    error: str | None = None


def _result(status: str, source: str, **kwargs) -> dict:
    return Result(status=status, source=source, fetched_at=datetime.now(timezone.utc).isoformat(), **kwargs).model_dump(exclude_none=True)


async def _request(client: httpx.AsyncClient, endpoint: str, params: dict, key: str) -> dict:
    # Limits are per process; the provider remains authoritative across processes.
    identity = hashlib.sha256(key.encode()).hexdigest()
    now = time.monotonic()
    day = datetime.now(timezone.utc).date().isoformat()
    recent = [t for t in _calls.get(identity, []) if now - t < 60]
    if len(recent) >= 8 or _daily.get((identity, day), 0) >= 800:
        raise ValueError("limite local atingido")
    recent.append(now)
    _calls[identity] = recent
    _daily[(identity, day)] = _daily.get((identity, day), 0) + 1
    response = await client.get(f"{BASE}/{endpoint}", params=params, headers={"Authorization": f"apikey {key}"})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or data.get("status") == "error" or "code" in data:
        raise ValueError("resposta indisponível")
    return data


@tool
async def get_us_stock_quote(
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), Field(description="Nome da empresa ou ticker negociado nos EUA")],
    exchange: Annotated[str | None, Field(description="Bolsa exata para desambiguar, como NASDAQ ou NYSE", max_length=30)] = None,
) -> dict:
    """Consulta cotação de ação dos EUA; peça esclarecimento se houver candidatos ambíguos.

    A cotação pode estar defasada; informe data, horário, moeda e fonte, sem presumir tempo real.
    """
    source = f"{BASE}/quote"
    key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
    if not key:
        return _result("error", source, error="Chave TWELVE_DATA_API_KEY não configurada; cotação indisponível.")
    cache_key = (hashlib.sha256(key.encode()).hexdigest(), query.casefold(), (exchange or "").strip().casefold())
    cached = _cache.get(cache_key)
    if cached and time.monotonic() < cached[0]:
        return Result.model_validate(cached[1]).model_dump(exclude_none=True)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            google_alias = query.casefold() == "google" and not exchange
            search = await _request(client, "symbol_search", {"symbol": "GOOG" if google_alias else query, "outputsize": 120}, key)
            if not isinstance(search.get("data"), list):
                raise ValueError("busca inválida")
            candidates = []
            for item in search["data"]:
                try:
                    candidate = Candidate.model_validate(item)
                except ValidationError:
                    continue
                if (candidate.country.casefold() not in {"united states", "us", "usa"}
                        or candidate.currency.upper() != "USD"
                        or candidate.instrument_type.casefold() not in {"common stock", "ordinary shares"}
                        or (exchange and candidate.exchange.casefold() != exchange.strip().casefold())):
                    continue
                if candidate not in candidates:
                    candidates.append(candidate)
            if google_alias:
                candidates = [c for c in candidates if c.symbol in {"GOOG", "GOOGL"} and c.exchange == "NASDAQ" and "alphabet" in c.instrument_name.casefold()]
                if {c.symbol for c in candidates} != {"GOOG", "GOOGL"} or len(candidates) != 2:
                    return _result("ambiguous", f"{BASE}/symbol_search", candidates=candidates, error="Não foi possível confirmar as duas ações; informe ticker e bolsa.")
            exact = [c for c in candidates if c.symbol.casefold() == query.casefold()]
            if exact:
                candidates = exact
                # Nasdaq and IEX can expose the same stock as separate venues.
                # Prefer Nasdaq only when both entries identify the same instrument.
                nasdaq = [c for c in candidates if c.exchange == "NASDAQ"]
                if len(nasdaq) == 1 and all(c.instrument_name == nasdaq[0].instrument_name and c.exchange in {"NASDAQ", "IEX"} for c in candidates):
                    candidates = nasdaq
            if not candidates:
                return _result("not_found", f"{BASE}/symbol_search", error="Nenhuma ação elegível encontrada; confira nome, código e bolsa.")
            exact_name = len(candidates) == 1 and candidates[0].instrument_name.casefold() == query.casefold()
            if not google_alias and (len(candidates) != 1 or (not exact and (not exact_name or len(search["data"]) >= 120))):
                return _result("ambiguous", f"{BASE}/symbol_search", candidates=candidates[:20], error="Especifique o ticker e a bolsa da ação desejada.")
            quotes = []
            for selected in candidates:
                data = await _request(client, "quote", {"symbol": selected.symbol, "exchange": selected.exchange}, key)
                quote = Quote.model_validate(data)
                if (quote.symbol.casefold() != selected.symbol.casefold() or quote.exchange.casefold() != selected.exchange.casefold()
                        or quote.currency.upper() != "USD"):
                    raise ValueError("cotação não corresponde ao instrumento")
                reference = datetime.fromtimestamp(quote.last_quote_at or quote.timestamp, timezone.utc)
                current = datetime.now(timezone.utc)
                if reference > current:
                    raise ValueError("data futura")
                quotes.append({
                    "symbol": selected.symbol, "instrument_name": selected.instrument_name, "exchange": selected.exchange,
                    "price": str(quote.close), "currency": quote.currency, "reference_at": reference.isoformat(),
                    "reference_kind": "last_quote_at" if quote.last_quote_at else "timestamp_do_periodo",
                    "delay": "desconhecido", "age_seconds": int((current - reference).total_seconds()),
                    "warning": "O atraso não foi confirmado; a cotação pode estar defasada.",
                })
            result = _result("ok", source, candidates=candidates, **({"quotes": quotes} if google_alias else {"quote": quotes[0]}))
            _cache[cache_key] = (time.monotonic() + 60, result)
            return Result.model_validate(result).model_dump(exclude_none=True)
    except (httpx.HTTPError, ValueError, TypeError, OverflowError, OSError, InvalidOperation, ValidationError):
        return _result("error", source, error="Não foi possível obter uma cotação válida; tente novamente mais tarde.")
