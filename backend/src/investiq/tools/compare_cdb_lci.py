"""Comparação educacional com CDI constante e premissas explícitas."""

import calendar
import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated

from langchain.tools import tool
from pydantic import Field

from investiq.tools.get_cdi_rate import get_cdi_rate

TAX_SOURCE = "https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/livro-top-planejamento-financeiro-pessoal/"
FGC_SOURCE = "https://www.fgc.org.br/sobre-garantia-fgc"


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _end_date(start: date, months: int) -> date:
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1]))


def _income_tax_rate(days: int) -> Decimal:
    return Decimal("0.225") if days <= 180 else Decimal("0.20") if days <= 360 else Decimal("0.175") if days <= 720 else Decimal("0.15")


@tool
async def compare_cdb_lci(
    principal: Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False, description="Valor em reais aplicado separadamente em cada alternativa")],
    cdb_cdi_percent: Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False, description="Percentual do CDI do CDB")],
    lci_cdi_percent: Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False, description="Percentual do CDI da LCI")],
    months: Annotated[int, Field(ge=2, le=360, description="Prazo em meses, começando hoje")],
) -> dict:
    """Compare CDB e LCI pós-fixados em CDI para pessoa física, com o mesmo valor em cada alternativa.

    Consulta o CDI diário e calcula os dois resultados sem usar taxas estimadas pelo modelo.
    Usa 21 dias úteis por mês como aproximação e início na data atual.
    """
    cdi = await get_cdi_rate.ainvoke({})
    if "error" in cdi:
        return {"error": "Não foi possível consultar o CDI; a comparação não foi realizada.", "cdi": cdi}
    try:
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        reference = date.fromisoformat(cdi["reference_date"])
        daily = float(cdi["value"])
        if cdi["unit"] != "% ao dia" or not math.isfinite(daily) or daily < 0 or not 0 <= (today - reference).days <= 7:
            raise ValueError("CDI inválido ou desatualizado")
        end = _end_date(today, months)
        days = (end - today).days
        tax_rate = _income_tax_rate(days)
        amount = Decimal(str(principal))
        daily_decimal = Decimal(str(cdi["value"])) / 100
        results = {}
        for name, percent in (("cdb", cdb_cdi_percent), ("lci", lci_cdi_percent)):
            growth = (Decimal(1) + daily_decimal * Decimal(str(percent)) / 100) ** (months * 21)
            gross = (amount * (growth - 1)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            tax = (gross * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if name == "cdb" else Decimal(0)
            results[name] = {"cdi_percent": percent, "gross_return": _money(gross),
                             "income_tax": _money(tax), "net_return": _money(gross - tax),
                             "net_total": _money(amount + gross - tax)}
        return {"principal": principal, "months": months, "start_date": today.isoformat(),
                "end_date": end.isoformat(), "calendar_days": days, "business_days_assumed": months * 21,
                "cdb_ir_percent": float(tax_rate * 100), "results": results, "cdi": cdi,
                "tax_source": TAX_SOURCE, "fgc_source": FGC_SOURCE}
    except (KeyError, TypeError, ValueError, OverflowError, ArithmeticError):
        return {"error": "Não foi possível calcular a comparação com o CDI disponível.", "cdi": cdi}
