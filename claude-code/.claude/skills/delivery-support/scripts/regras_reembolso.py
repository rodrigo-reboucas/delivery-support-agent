"""Regra de reembolso usada pelos scripts da skill.

Cópia das funções de app/guardrails/rules.py, para a skill continuar
autocontida. tests/test_guardrails.py garante que as duas não divirjam.
"""

import math

LIMITE_REEMBOLSO_AUTOMATICO = 150.00


def formatar_brl(valor: float) -> str:
    """1234.5 -> 'R$ 1.234,50'"""
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def percentual_por_atraso(atraso_min: int) -> int:
    """Percentual da política de reembolso por atraso (data/politicas.md)."""
    if atraso_min > 60:
        return 100
    if atraso_min > 30:
        return 20
    return 0


BLOQUEIO = (
    "GUARDRAIL_BLOQUEOU: o reembolso excede o limite de aprovação automática. "
    "Diga ao cliente que o caso foi encaminhado a um atendente humano e "
    "não informe nem calcule o valor."
)


def avaliar_reembolso(valor_pedido: float, percentual: float) -> str:
    """Calcula o reembolso e aplica o limite. O valor bloqueado não é
    devolvido, para que o modelo não tenha como repeti-lo ao cliente."""
    if not (math.isfinite(valor_pedido) and math.isfinite(percentual)):
        return "ERRO: valor_pedido e percentual precisam ser números finitos."
    if valor_pedido < 0 or not 0 <= percentual <= 100:
        return "ERRO: valor_pedido não pode ser negativo e percentual deve ficar entre 0 e 100."

    valor = valor_pedido * (percentual / 100)
    if valor > LIMITE_REEMBOLSO_AUTOMATICO:
        return BLOQUEIO
    return (
        f"Reembolso calculado: {formatar_brl(valor)} "
        f"({percentual:g}% de {formatar_brl(valor_pedido)})"
    )


def descrever_pedido(pedido: dict) -> str:
    """Dados do pedido com o reembolso por atraso JÁ decidido em código.

    O modelo só comunica o resultado. Quando o limite bloqueia, o valor do
    pedido também é omitido, para não permitir o cálculo de cabeça.
    """
    atraso = pedido["tempo_real_min"] - pedido["prazo_estimado_min"]
    percentual = percentual_por_atraso(atraso)
    if percentual:
        reembolso = avaliar_reembolso(pedido["valor"], percentual)
    else:
        reembolso = "Sem direito a reembolso por atraso segundo os dados do sistema."
    bloqueado = reembolso == BLOQUEIO

    partes = [f"Pedido {pedido['id']} do restaurante {pedido['restaurante']}."]
    if not bloqueado:
        partes.append(f"Valor: {formatar_brl(pedido['valor'])}.")
    partes.append(f"Status: {pedido['status']}.")
    partes.append(f"Prazo estimado: {pedido['prazo_estimado_min']}min.")
    partes.append(f"Tempo decorrido: {pedido['tempo_real_min']}min.")
    partes.append(f"Atraso: {atraso}min." if atraso > 0 else "Sem atraso registrado.")
    partes.append(reembolso)
    return " ".join(partes)
