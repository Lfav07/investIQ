from langchain.tools import tool

from backend.src.investiq.tools._http import get_indicator


@tool
async def get_cdi_rate() -> dict:
    """Consulta a taxa CDI diária, em percentual por dia útil, não anualizada."""
    return await get_indicator(12, "CDI", "% ao dia")
