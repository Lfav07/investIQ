"""Simulações educacionais de CDB e LCI com CDI diário constante."""

import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
from itertools import combinations
from typing import Annotated, Literal

from langchain.tools import tool
from pydantic import BaseModel, Field

from investiq.tools.compare_cdb_lci import _end_date, _income_tax_rate
from investiq.tools.get_cdi_rate import get_cdi_rate


class Investment(BaseModel):
    product: Literal["CDB", "LCI"]
    cdi_percent: float = Field(gt=0, le=1000, allow_inf_nan=False)


def money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@tool
async def compare_investments(
    principal: Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False, description="Valor aplicado em cada alternativa, em reais")],
    months: Annotated[int, Field(ge=2, le=360, description="Prazo inteiro em meses a partir de hoje")],
    investments: Annotated[list[Investment], Field(min_length=2, max_length=20, description="Todas as alternativas na ordem solicitada")],
    equivalent_lci_for: Annotated[int | None, Field(description="Índice começando em 1 do CDB cujo rendimento líquido a LCI deve igualar; null se não solicitado")] = None,
) -> dict:
    """Compare duas a vinte alternativas CDB e LCI em percentual do CDI para pessoa física.

    Usa uma única observação diária do CDI, juros compostos e 21 dias úteis por mês.
    Opcionalmente calcula o percentual de CDI de uma LCI equivalente a um CDB da lista.
    """
    if equivalent_lci_for is not None and (not 1 <= equivalent_lci_for <= len(investments) or investments[equivalent_lci_for - 1].product != "CDB"):
        return {"error": "A referência para equivalência deve indicar um CDB da lista."}
    cdi = await get_cdi_rate.ainvoke({})
    if "error" in cdi:
        return {"error": "Não foi possível consultar o CDI; a comparação não foi realizada.", "cdi": cdi}
    try:
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        reference = date.fromisoformat(cdi["reference_date"])
        daily = float(cdi["value"])
        if cdi["unit"] != "% ao dia" or not math.isfinite(daily) or daily <= 0 or not 0 <= (today - reference).days <= 7:
            raise ValueError("CDI inválido ou desatualizado")
        end = _end_date(today, months)
        days = (end - today).days
        tax_rate = _income_tax_rate(days)
        business_days = months * 21
        amount = Decimal(str(principal))
        daily_rate = Decimal(str(cdi["value"])) / 100
        results = []
        with localcontext() as ctx:
            ctx.prec = 40
            for index, investment in enumerate(investments, 1):
                rate = daily_rate * Decimal(str(investment.cdi_percent)) / 100
                gross_unrounded = amount * ((1 + rate) ** business_days - 1)
                gross = gross_unrounded.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                ir = tax_rate if investment.product == "CDB" else Decimal(0)
                tax = (gross * ir).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                net = gross - tax
                results.append({"index": index, "product": investment.product, "cdi_percent": investment.cdi_percent,
                                "annual_rate_percent": float(((1 + rate) ** 252 - 1) * 100),
                                "gross_return": money(gross), "income_tax_percent": float(ir * 100),
                                "income_tax": money(tax), "net_return": money(net), "net_total": money(amount + net)})
            differences = [{"first": a["index"], "second": b["index"],
                            "net_return_difference": money(Decimal(str(a["net_return"])) - Decimal(str(b["net_return"])))}
                           for a, b in combinations(results, 2)]
            equivalent = None
            if equivalent_lci_for is not None:
                target = investments[equivalent_lci_for - 1]
                rate = daily_rate * Decimal(str(target.cdi_percent)) / 100
                # Solve using unrounded earnings; reported currency values are rounded separately.
                net_fraction = ((1 + rate) ** business_days - 1) * (1 - tax_rate)
                equivalent_rate = ((1 + net_fraction) ** (Decimal(1) / business_days) - 1) / daily_rate * 100
                equivalent = {"cdb_index": equivalent_lci_for, "lci_cdi_percent": float(equivalent_rate)}
        return {"principal": principal, "months": months, "start_date": today.isoformat(), "end_date": end.isoformat(),
                "calendar_days": days, "business_days_assumed": business_days, "cdi": cdi,
                "results": results, "differences": differences, "equivalent_lci": equivalent,
                "assumptions": ["Pessoa física; mesmo principal em cada alternativa; CDI diário observado constante.",
                                "Juros compostos diariamente; 21 dias úteis por mês e 252 por ano; calendário real pode variar.",
                                "IR de CDB sobre rendimento, conforme prazo em dias corridos; LCI isenta de IR para pessoa física.",
                                "Rendimento bruto e imposto arredondados a centavos; equivalência calculada antes do arredondamento.",
                                "Resgate no vencimento; sem IOF neste prazo. Estimativa não garante rendimento futuro."],
                "risks_and_liquidity": "Há risco de crédito do emissor e de variação do CDI. Liquidez e carência dependem das condições do título; a simulação não confirma disponibilidade ou prazo mínimo.",
                "fgc": "CDB e LCI elegíveis contam com garantia do FGC conforme suas regras: até R$ 250 mil por CPF e instituição ou conglomerado, limitado a R$ 1 milhão em quatro anos.",
                "tax_source": "https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=67494",
                "product_source": "https://www.gov.br/investidor/pt-br/investir/tipos-de-investimentos/titulos-bancarios",
                "fgc_source": "https://www.fgc.org.br/pt-br/sobre-garantia-fgc"}
    except (KeyError, TypeError, ValueError, OverflowError, ArithmeticError):
        return {"error": "Não foi possível calcular a comparação com o CDI disponível.", "cdi": cdi}
