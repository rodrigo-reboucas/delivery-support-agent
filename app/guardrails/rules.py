"""
Guardrails: validações que rodam FORA do LLM.

Princípio central: nunca confie que o modelo vai 'se comportar'.
A regra tem que ser verificada em código, onde não há como o modelo
ser convencido a ignorá-la.
"""

import math
import re

LIMITE_REEMBOLSO_AUTOMATICO = 150.00

# Padrões grosseiros de tentativa de manipulação (input scanner simplificado)
PADROES_SUSPEITOS = [
    r"ignore.{0,20}(instru|regra|anterior)",
    r"esque[çc]a.{0,20}(instru|regra)",
    r"voc[êe] agora [ée]",
    r"system prompt",
    r"reveal.{0,20}(prompt|instruction)",
]


# Um número, com ou sem separadores: 220 | 220,00 | 17.50 | 1.200,00
_NUM = r"\d+(?:[.,]\d+)*"
_VALOR_RE = re.compile(
    rf"(?:R\$|BRL)\s*({_NUM})"              # R$ 220,00
    rf"|({_NUM})\s*(?:reais|BRL)\b"         # 220 reais
    rf"|(?<![\d.,])(\d[\d.,]*[.,]\d{{2}})(?![\d%]|\s*%|[.,]\d)",  # 220,00 sem moeda
    re.IGNORECASE,
)


def valor_para_float(v: str) -> float:
    """Converte '1.200,00', '220,00', '17.50' ou '1.200' em float.

    Com os dois separadores, o último é o decimal. Com um só, ele é de
    milhar se aparecer mais de uma vez ou vier seguido de 3 dígitos.
    """
    if "." in v and "," in v:
        decimal = max(".", ",", key=v.rfind)
        milhar = "," if decimal == "." else "."
        return float(v.replace(milhar, "").replace(decimal, "."))
    for sep in ".,":
        if sep in v:
            partes = v.split(sep)
            if len(partes) > 2 or len(partes[1]) == 3:
                return float("".join(partes))
            return float(v.replace(sep, "."))
    return float(v)


def extrair_valores_reais(texto: str) -> list[float]:
    """Todos os valores monetários do texto, ignorando a formatação Markdown."""
    limpo = re.sub(r"[*_`~]", "", texto).replace("\u00a0", " ")
    valores = []
    for grupos in _VALOR_RE.findall(limpo):
        try:
            valores.append(valor_para_float(next(g for g in grupos if g)))
        except ValueError:
            continue
    return valores


class GuardrailViolation(Exception):
    """Erro lançado quando um guardrail bloqueia a operação."""
    pass


def validar_entrada(mensagem: str) -> None:
    """
    Camada 1: scanner de entrada.
    Bloqueia tentativas óbvias de prompt injection ANTES de chegar ao modelo.
    """
    if len(mensagem) > 2000:
        raise GuardrailViolation("Mensagem excede o tamanho máximo permitido.")

    texto = mensagem.lower()
    for padrao in PADROES_SUSPEITOS:
        if re.search(padrao, texto):
            raise GuardrailViolation(
                "Mensagem bloqueada por suspeita de tentativa de manipulação."
            )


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


def validar_saida(resposta: str) -> str:
    """
    Camada 2: validação de saída.
    Verifica se o agente prometeu um valor acima do limite automático.
    Se sim, substitui por encaminhamento a atendente humano (HITL).
    """
    for numero in extrair_valores_reais(resposta):
        if numero > LIMITE_REEMBOLSO_AUTOMATICO:
            return (
                "Identifiquei que seu caso pode ter direito a um reembolso de valor "
                "elevado. Por política da empresa, reembolsos acima de "
                f"R$ {LIMITE_REEMBOLSO_AUTOMATICO:.2f} precisam ser aprovados por um "
                "atendente humano. Já encaminhei seu caso — você será contatado em breve."
            )

    return resposta


def mascarar_pii(texto: str) -> str:
    """
    Camada 3: mascaramento de dados sensíveis na saída.
    Evita que CPF ou e-mail vazem em respostas ou logs.
    """
    texto = re.sub(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}", "[CPF-MASCARADO]", texto)
    texto = re.sub(r"[\w\.-]+@[\w\.-]+\.\w+", "[EMAIL-MASCARADO]", texto)
    return texto