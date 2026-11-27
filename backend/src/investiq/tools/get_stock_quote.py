"""Consulta educacional de cotações da B3 pela API pública da brapi."""

import hashlib
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import httpx
from langchain.tools import tool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator

BASE_URL = "https://brapi.dev/api"
TTL_SECONDS = 300
MAX_CACHE_ENTRIES = 128
_cache: dict[tuple[str, str], tuple[float, dict]] = {}
_TICKER = re.compile(r"^[A-Z]{4}[0-9]{1,2}$")


class Candidate(BaseModel):
    ticker: str


class QuotePayload(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    symbol: str
    currency: Literal["BRL"]
    regularMarketPrice: float = Field(gt=0)
    regularMarketTime: datetime
    longName: str | None = None

    @field_validator("regularMarketTime")
    @classmethod
    def timestamp_has_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Horário sem fuso")
        return value.astimezone(timezone.utc)


class QuoteResult(BaseModel):
    status: Literal["success"] = "success"
    ticker: str
    company_name: str | None
    price: float
    currency: str
    market_time: str
    fetched_at: str
    source: str
    stale: bool
    warning: str


class FailureResult(BaseModel):
    status: Literal["ambiguous", "not_found", "unavailable", "error"]
    error: str
    source: str
    fetched_at: str
    candidates: list[Candidate] = Field(default_factory=list)


def _failure(status: str, message: str, source: str, candidates: list[Candidate] | None = None) -> dict:
    return FailureResult(status=status, error=message, source=source,
                         fetched_at=datetime.now(timezone.utc).isoformat(),
                         candidates=candidates or []).model_dump()


def _freshness(result: dict) -> dict:
    result = result.copy()
    market_time = datetime.fromisoformat(result["market_time"])
    result["stale"] = datetime.now(timezone.utc) - market_time > timedelta(hours=24)
    result["warning"] = "Cotação pode ter atraso; confira o horário de mercado. A atualização depende do plano e da fonte."
    if result["stale"]:
        result["warning"] += " O último horário informado tem mais de 24 horas."
    return result


async def _request(client: httpx.AsyncClient, url: str, **kwargs) -> dict:
    response = await client.get(url, **kwargs)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Resposta inválida")
    return payload


@tool
async def get_stock_quote(
    asset: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
                     Field(description="Nome da empresa ou ticker específico negociado na B3")],
) -> dict:
    """Consulta cotação de ação da B3, ou pede esclarecimento quando o nome for ambíguo.

    Informe ao usuário ticker, preço, moeda, horário de mercado, fonte e possível atraso.
    Na busca por nome, consulta um resultado único; se houver mais de um, peça uma escolha.
    A fonte de busca não informa a classe de cada ação: não atribua ON, PN ou outra classe.
    """
    query = asset.strip()
    ticker = query.upper()
    source = f"{BASE_URL}/quote/list"
    token = os.getenv("BRAPI_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    token_id = hashlib.sha256(token.encode()).hexdigest() if token else "anonymous"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            if not _TICKER.fullmatch(ticker):
                payload = await _request(client, source, params={"search": query, "type": "stock", "limit": 50}, headers=headers)
                stocks = payload.get("stocks")
                if not isinstance(stocks, list):
                    raise ValueError("Catálogo inválido")
                candidates = []
                for item in stocks:
                    if not isinstance(item, dict) or item.get("type") != "stock":
                        continue
                    symbol = item.get("stock")
                    if isinstance(symbol, str) and _TICKER.fullmatch(symbol):
                        candidates.append(Candidate(ticker=symbol))
                if not candidates:
                    return _failure("not_found", "Não encontrei ações para esse nome.", source)
                if payload.get("hasNextPage") is True and len(candidates) == 1:
                    return _failure("unavailable", "A busca retornou mais resultados do que foi possível examinar. Informe o ticker ou refine o nome da empresa.", source)
                if len(candidates) != 1 or payload.get("hasNextPage") is True:
                    return _failure("ambiguous", "Escolha um dos tickers encontrados. A fonte não informa a classe das ações; não atribua classes aos tickers.", source, candidates)
                ticker = candidates[0].ticker

            source = f"{BASE_URL}/v2/stocks/quote?symbols={ticker}"
            key = (ticker, token_id)
            cached = _cache.get(key)
            if cached and time.monotonic() < cached[0]:
                return _freshness(cached[1])
            payload = await _request(client, f"{BASE_URL}/v2/stocks/quote", params={"symbols": ticker}, headers=headers)
            results = payload.get("results")
            if not isinstance(results, list) or len(results) != 1:
                raise ValueError("Cotação ausente ou ambígua")
            item = results[0]
            if not isinstance(item, dict) or item.get("requestedSymbol") != ticker or item.get("symbol") != ticker or item.get("changed") is not False or not isinstance(item.get("data"), dict):
                raise ValueError("Ticker inconsistente ou alterado")
            quote = QuotePayload.model_validate({**item["data"], "symbol": item["symbol"]})
            now = datetime.now(timezone.utc)
            if quote.symbol != ticker or quote.regularMarketTime > now + timedelta(minutes=1) or not math.isfinite(quote.regularMarketPrice):
                raise ValueError("Cotação inconsistente")
            result = QuoteResult(ticker=ticker, company_name=quote.longName, price=quote.regularMarketPrice,
                                 currency=quote.currency, market_time=quote.regularMarketTime.isoformat(),
                                 fetched_at=now.isoformat(), source=source, stale=False, warning="").model_dump()
            if len(_cache) >= MAX_CACHE_ENTRIES:
                _cache.pop(next(iter(_cache)))
            _cache[key] = (time.monotonic() + TTL_SECONDS, result)
            return _freshness(result)
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status == 401:
            return _failure("unavailable", "A BRAPI não aceitou a autenticação. Verifique se o token está configurado e válido.", source)
        if status == 403:
            return _failure("unavailable", "A BRAPI negou o acesso a esta consulta para o plano configurado.", source)
        if status == 404:
            return _failure("not_found", "Ticker não encontrado na fonte.", source)
        if status == 429:
            return _failure("unavailable", "Limite de consultas atingido; tente novamente mais tarde.", source)
        return _failure("unavailable", "Serviço de cotações indisponível no momento.", source)
    except (httpx.HTTPError, ValueError, TypeError, ValidationError):
        return _failure("unavailable", "Não foi possível obter uma cotação válida da fonte.", source)
