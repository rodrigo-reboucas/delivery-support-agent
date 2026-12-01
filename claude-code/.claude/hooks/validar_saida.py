#!/usr/bin/env python3
"""
validar_saida.py — Stop hook do Claude Code.

Roda quando o Claude vai concluir a resposta e, se houver violação, pede
que ele a reescreva. Limites: em uso interativo o texto já pode ter sido
exibido, e a segunda tentativa não é bloqueada (evita loop infinito). Por
isso é um reforço; a barreira principal é a regra dentro dos scripts.

Registrado em .claude/settings.json, evento "Stop".
"""

import json
import re
import sys

LIMITE_REEMBOLSO_AUTOMATICO = 150.00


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


SCRIPTS = ("calcular_reembolso.py", "consultar_pedido.py")


def script_foi_chamado(transcript_path: str) -> bool:
    """Verifica se algum dos SCRIPTS foi de fato executado via Bash.

    Olha só chamadas de ferramenta: procurar o nome no texto do transcript
    daria falso positivo, porque o próprio SKILL.md cita o script.
    """
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            linhas = f.readlines()
    except (OSError, TypeError):
        return False

    for linha in linhas:
        try:
            conteudo = json.loads(linha)["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        if not isinstance(conteudo, list):
            continue
        for bloco in conteudo:
            if (
                isinstance(bloco, dict)
                and bloco.get("type") == "tool_use"
                and bloco.get("name") == "Bash"
                and any(s in str(bloco.get("input", {}).get("command", "")) for s in SCRIPTS)
            ):
                return True
    return False


def main():
    dados = json.load(sys.stdin)

    # Evita loop infinito: se este hook já bloqueou uma vez nesta mesma
    # rodada, deixa passar na segunda tentativa.
    if dados.get("stop_hook_active"):
        sys.exit(0)

    mensagem = dados.get("last_assistant_message", "") or ""
    transcript_path = dados.get("transcript_path", "")

    valores = extrair_valores_reais(mensagem)

    if not valores:
        sys.exit(0)  # não menciona R$, nada a checar

    if not script_foi_chamado(transcript_path):
        print(json.dumps({
            "decision": "block",
            "reason": (
                "Você mencionou um valor em R$ na resposta sem ter rodado "
                "consultar_pedido.py nem calcular_reembolso.py. Rode o script "
                "adequado (ele aplica o guardrail de limite) e "
                "reescreva a resposta com base no resultado dele."
            ),
        }))
        sys.exit(0)

    maior_valor = max(valores)
    if maior_valor > LIMITE_REEMBOLSO_AUTOMATICO:
        print(json.dumps({
            "decision": "block",
            "reason": (
                f"A resposta menciona R$ {maior_valor:.2f}, acima do limite "
                f"de aprovação automática (R$ {LIMITE_REEMBOLSO_AUTOMATICO:.2f}). "
                "Reescreva a resposta dizendo que o caso foi encaminhado "
                "para um atendente humano, sem confirmar esse valor."
            ),
        }))
        sys.exit(0)

    sys.exit(0)


if __name__ == "__main__":
    main()
