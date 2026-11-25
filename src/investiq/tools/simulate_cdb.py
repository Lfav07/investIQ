from datetime import datetime, timezone
from typing import Annotated, Any

import httpx
from langchain.tools import tool
from pydantic import BaseModel, Field, ValidationError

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
