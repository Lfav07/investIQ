"""Simulação educacional de aplicações mensais em CDB atrelado ao CDI."""

import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Annotated

from langchain.tools import tool
from pydantic import Field

from investiq.tools.compare_cdb_lci import _end_date, _income_tax_rate
from investiq.tools.get_cdi_rate import get_cdi_rate

IOF_LIMITS = (96, 93, 90, 86, 83, 80, 76, 73, 70, 66, 63, 60, 56, 53, 50, 46, 43, 40, 36, 33, 30, 26, 23, 20, 16, 13, 10, 6, 3)
TAX_SOURCE = "https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=67494"
IOF_SOURCE = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306compilado.htm"


def _round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_contributions(principal: float, monthly_contribution: float, cdi_percent: float,
                            months: int, daily_cdi_percent: float, start: date) -> dict:
    """Cada aporte é uma aplicação separada; resgate comum no fim do prazo."""
    end = _end_date(start, months)
    daily = Decimal(str(daily_cdi_percent)) / 100 * Decimal(str(cdi_percent)) / 100
    lots = []
    with localcontext() as ctx:
        ctx.prec = 50
        for index in range(months + 1):
            amount = Decimal(str(principal if index == 0 else monthly_contribution))
            if not amount:
                continue
            invested_at = start if index == 0 else _end_date(start, index)
            days = (end - invested_at).days
            business_days = (months - index) * 21
            gross = _round_money(amount * ((1 + daily) ** business_days - 1))
            iof = Decimal(0)
            if 0 < days < 30:
                iof = _round_money(min(gross * Decimal(IOF_LIMITS[days - 1]) / 100,
                                       (amount + gross) * Decimal(days) / 100))
            income_tax = _round_money((gross - iof) * _income_tax_rate(days))
            lots.append({"application_date": invested_at.isoformat(), "calendar_days": days,
                         "business_days_assumed": business_days, "amount": float(amount),
                         "gross_return": float(gross), "iof": float(iof),
                         "income_tax_rate_percent": float(_income_tax_rate(days) * 100),
                         "income_tax": float(income_tax)})
        total = sum((Decimal(str(lot["amount"])) for lot in lots), Decimal(0))
        gross = sum((Decimal(str(lot["gross_return"])) for lot in lots), Decimal(0))
        iof = sum((Decimal(str(lot["iof"])) for lot in lots), Decimal(0))
        tax = sum((Decimal(str(lot["income_tax"])) for lot in lots), Decimal(0))
        return {"start_date": start.isoformat(), "end_date": end.isoformat(),
                "principal": principal, "monthly_contribution": monthly_contribution,
                "contribution_count": months if monthly_contribution else 0, "months": months,
                "cdi_percent": cdi_percent, "annual_rate_percent": float(((1 + daily) ** 252 - 1) * 100),
                "total_contributed": float(total), "gross_return": float(gross),
                "gross_total": float(total + gross), "iof": float(iof), "income_tax": float(tax),
                "net_return": float(gross - iof - tax), "net_total": float(total + gross - iof - tax),
                "lots": lots}


@tool
async def simulate_cdb_contributions(
    principal: Annotated[float, Field(gt=0, le=1e9, allow_inf_nan=False, description="Valor inicial em reais informado pelo usuário")],
    monthly_contribution: Annotated[float, Field(gt=0, le=1e9, allow_inf_nan=False, description="Valor de cada aporte mensal em reais")],
    cdi_percent: Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False, description="Percentual do CDI do CDB; 100 significa 100% do CDI")],
    months: Annotated[int, Field(ge=1, le=360, description="Prazo inteiro em meses e número de aportes mensais")],
) -> dict:
    """Simule CDB em percentual do CDI com valor inicial e aportes mensais iguais.

    Use para aportes recorrentes; consulta CDI atual e calcula cada aplicação separadamente.
    Os aportes ocorrem no fim de cada mês, inclusive no último; resgate no fim do prazo.
    """
    cdi = await get_cdi_rate.ainvoke({})
    if not isinstance(cdi, dict) or "error" in cdi:
        return {"error": "Não foi possível consultar o CDI; a simulação não foi realizada.", "cdi": cdi}
    try:
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        reference = date.fromisoformat(cdi["reference_date"])
        daily = float(cdi["value"])
        if cdi["unit"] != "% ao dia" or not math.isfinite(daily) or daily < 0 or not 0 <= (today-reference).days <= 7:
            raise ValueError("CDI inválido ou desatualizado")
        result = calculate_contributions(principal, monthly_contribution, cdi_percent, months, daily, today)
        return {**result, "cdi": cdi, "tax_source": TAX_SOURCE, "iof_source": IOF_SOURCE,
                "assumptions": ["Pessoa física; CDI diário observado constante durante todo o prazo; 21 dias úteis por mês e 252 por ano.",
                                "Aporte no fim de cada mês, inclusive o último, que não rende nesta simulação; resgate integral ao final.",
                                "Cada aporte é uma aplicação separada; IR e IOF estimados pelo prazo individual em dias corridos, com arredondamento por aplicação.",
                                "O calendário de dias úteis, o CDI, taxas e condições reais podem variar; não há garantia de resultado.",
                                "Não verifica disponibilidade de CDB, liquidez, carência ou vencimento de cada aplicação."]}
    except (KeyError, TypeError, ValueError, OverflowError, ArithmeticError):
        return {"error": "CDI inválido ou desatualizado; não foi possível realizar a simulação.", "cdi": cdi}
