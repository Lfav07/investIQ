"""Acesso HTTP limitado e cache de indicadores públicos."""

import math
import time
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import BaseModel, ValidationError


class Indicator(BaseModel):
    data: str
    valor: str


_cache: dict[int, tuple[float, dict]] = {}
TTL_SECONDS = 3600


async def get_indicator(code: int, name: str, unit: str) -> dict:
    cached = _cache.get(code)
    if cached and time.monotonic() < cached[0]:
        return cached[1].copy()

    source = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
    today = datetime.now(timezone(timedelta(hours=-3))).date()
    params = {
        "formato": "json",
        "dataInicial": (today - timedelta(days=90)).strftime("%d/%m/%Y"),
        "dataFinal": today.strftime("%d/%m/%Y"),
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(source, params=params)
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, list) or not payload:
            raise ValueError("Série vazia ou inválida")
        item = Indicator.model_validate(payload[-1])
        reference = datetime.strptime(item.data, "%d/%m/%Y").date()
        if reference > today:
            raise ValueError("Data de referência futura")
        reference_date = reference.isoformat()
        value = float(item.valor)
        if not math.isfinite(value):
            raise ValueError("Valor inválido")
    except (httpx.HTTPError, ValueError, TypeError, ValidationError):
        return {"error": f"Não foi possível consultar {name} no Banco Central.", "source": source, "fetched_at": datetime.now(timezone.utc).isoformat()}

    result = {"indicator": name, "value": value, "unit": unit, "reference_date": reference_date, "source": source, "fetched_at": datetime.now(timezone.utc).isoformat()}
    _cache[code] = (time.monotonic() + TTL_SECONDS, result)
    return result.copy()
