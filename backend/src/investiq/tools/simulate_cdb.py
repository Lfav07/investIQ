import math
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any

import httpx
from langchain.tools import tool
from pydantic import BaseModel, Field, ValidationError

from investiq.tools.get_cdi_rate import get_cdi_rate

SOURCE = "https://api.falazuki.com/v1/calc/investment-return"


class SimulationResponse(BaseModel):
    answer: dict[str, Any]
    breakdown: list[dict[str, Any]]
    assumptions: list[str]
    caveats: list[str]
    currency: str


@tool
async def simulate_cdb(
    principal: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Valor investido em reais")],
    annual_rate: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Taxa anual efetiva hipotética do CDB em porcentagem, não percentual do CDI")],
    months: Annotated[int, Field(gt=0, le=360, description="Prazo inteiro em meses")],
) -> dict:
    """Simula CDB com taxa anual hipotética constante; não calcula percentual do CDI.

    Informe a taxa efetiva anual do investimento, não a taxa CDI diária nem o percentual do CDI.
    A simulação não inclui IOF em resgates antes de 30 dias e não garante rendimento futuro.
    """
    fetched_at = datetime.now(timezone.utc).isoformat()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(SOURCE, json={"principal": principal, "annual_rate": annual_rate, "months": months, "type": "cdb"})
            response.raise_for_status()
            result = SimulationResponse.model_validate(response.json()).model_dump()
    except (httpx.HTTPError, ValueError, ValidationError):
        return {"error": "Não foi possível simular o CDB na FalaZuki.", "source": SOURCE, "fetched_at": fetched_at}
    return {**result, "source": SOURCE, "fetched_at": datetime.now(timezone.utc).isoformat(), "inputs": {"principal": principal, "annual_rate_percent": annual_rate, "months": months}, "warning": "Estimativa com taxa hipotética constante; não inclui IOF para resgates antes de 30 dias. Não é rendimento garantido."}


@tool
async def simulate_cdb_cdi(
    principal: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Valor investido em reais")],
    cdi_percent: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Percentual contratado do CDI; por exemplo, 110 para 110% do CDI")],
    months: Annotated[int, Field(gt=0, le=360, description="Prazo inteiro em meses")],
) -> dict:
    """Simula CDB pós-fixado em percentual do CDI, consultando e convertendo a taxa automaticamente."""
    cdi = await get_cdi_rate.ainvoke({})
    if "error" in cdi:
        return {"error": "Não foi possível consultar o CDI; a simulação não foi realizada.", "cdi": cdi}
    try:
        reference = date.fromisoformat(cdi["reference_date"])
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        daily = float(cdi["value"])
        if cdi["unit"] != "% ao dia" or not math.isfinite(daily) or daily < 0 or not 0 <= (today - reference).days <= 7:
            raise ValueError("CDI inválido ou desatualizado")
        annual_rate = math.expm1(252 * math.log1p((daily / 100) * (cdi_percent / 100))) * 100
        if not math.isfinite(annual_rate) or annual_rate <= 0:
            raise ValueError("Taxa equivalente inválida")
    except (KeyError, TypeError, ValueError, OverflowError):
        return {"error": "CDI inválido ou com mais de 7 dias; a simulação não foi realizada.", "cdi": cdi}
    result = await simulate_cdb.ainvoke({"principal": principal, "annual_rate": annual_rate, "months": months})
    return {**result, "cdi": cdi, "cdi_percent": cdi_percent,
            "annual_rate_percent": annual_rate,
            "cdi_assumption": "O CDI diário observado é mantido constante durante toda a simulação; a taxa efetiva anual equivalente usa 252 dias úteis."}
