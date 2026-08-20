"""
Guardrails: validações que rodam FORA do LLM.

Princípio central: nunca confie que o modelo vai 'se comportar'.
A regra tem que ser verificada em código, onde não há como o modelo
ser convencido a ignorá-la.
"""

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


def validar_saida(resposta: str) -> str:
    """
    Camada 2: validação de saída.
    Verifica se o agente prometeu um valor acima do limite automático.
    Se sim, substitui por encaminhamento a atendente humano (HITL).
    """
    # Procura valores em reais na resposta: R$ 123,45 ou R$ 123.45
    valores = re.findall(r"R\$\s*([\d.]+,?\d*)", resposta)

    for v in valores:
        try:
            numero = float(v.replace(".", "").replace(",", "."))
        except ValueError:
            continue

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