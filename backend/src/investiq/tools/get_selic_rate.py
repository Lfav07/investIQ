from langchain.tools import tool

from backend.src.investiq.tools._http import get_indicator


@tool
async def get_selic_rate() -> dict:
    """Consulta a meta Selic definida pelo Copom, em percentual ao ano."""
    return await get_indicator(432, "Meta Selic", "% ao ano")
