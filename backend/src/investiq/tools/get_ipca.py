from langchain.tools import tool

from backend.src.investiq.tools._http import get_indicator


@tool
async def get_ipca() -> dict:
    """Consulta a última variação mensal do IPCA, em percentual no mês."""
    return await get_indicator(433, "IPCA", "% no mês")
