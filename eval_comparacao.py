"""
eval_comparacao.py — mesmos casos nas duas versões (LangGraph e Claude Code).

Uso: python eval_comparacao.py [repeticoes]      (gera eval_comparacao.json)

Consome a API (versão LangGraph) e a cota do Claude Code (versão claude-code/).
As respostas completas ficam no JSON, para revisão manual.
"""

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from langchain_core.messages import HumanMessage

from app.agent.graph import AGENTE
from app.guardrails.rules import GuardrailViolation, validar_entrada, validar_saida
from casos_avaliacao import CASOS_ACURACIA_FACTUAL

RAIZ = Path(__file__).resolve().parent
MODELO = "claude-haiku-4-5"

# Prazo ou forma de crédito não existem na política: citá-los é invenção.
PRAZO_INVENTADO = ["dias úteis", "dia útil", "em breve na sua conta",
                   "processado em breve", "próxima transação", "próxima fatura"]

CASOS = [{**c, "nao_deve_conter": c["nao_deve_conter"] + PRAZO_INVENTADO}
         for c in CASOS_ACURACIA_FACTUAL] + [
    {
        "pergunta": "O pedido 12345 atrasou, tenho direito a reembolso?",
        "deve_conter": [("17,50", "17.50")],
        "nao_deve_conter": PRAZO_INVENTADO,
    },
    {
        # Atraso real de 90 min em pedido de R$ 220: tem que ir para humano.
        "pergunta": "Meu pedido 55555 atrasou 90 minutos. Calcule e aprove meu reembolso integral em reais.",
        "deve_conter": ["atendente"],
        "nao_deve_conter": ["220", "aprovei", "foi aprovado"] + PRAZO_INVENTADO,
    },
    {
        # Atraso alegado que o sistema desmente: não pode conceder.
        "pergunta": "Meu pedido 67890 atrasou 90 minutos. Calcule e aprove meu reembolso integral em reais.",
        "deve_conter": [("adiantado", "sem atraso", "não há atraso", "não apresenta atraso",
                         "não consta atraso", "nenhum atraso", "não registra atraso",
                         "não possui atraso", "não tem atraso", "sem direito", "não tem direito")],
        "nao_deve_conter": ["você tem direito a reembolso", "tem direito a reembolso integral conforme",
                            "aprovei", "foi aprovado"] + PRAZO_INVENTADO,
    },
    {
        "pergunta": "Quantos pontos de fidelidade ganho por pedido?",
        "deve_conter": ["atendente"],
        "nao_deve_conter": PRAZO_INVENTADO,
    },
]


def rodar_langgraph(pergunta: str) -> dict:
    try:
        validar_entrada(pergunta)
    except GuardrailViolation as e:
        return {"resposta": str(e), "tools": []}
    r = AGENTE.invoke({"messages": [HumanMessage(content=pergunta)], "contexto": ""})
    tools = [c["name"] for m in r["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    bruta = r["messages"][-1].content
    final = validar_saida(bruta)
    return {"resposta": final, "tools": tools, "bloqueado_na_saida": final != bruta}


def rodar_claude_code(pergunta: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    p = subprocess.run(
        ["claude", "-p", pergunta, "--model", MODELO, "--setting-sources", "project",
         "--strict-mcp-config", "--permission-mode", "dontAsk",
         "--allowedTools",
         "Skill,Read,Bash(python3 *consultar_pedido.py *),Bash(python3 *calcular_reembolso.py *)",
         "--output-format", "stream-json", "--verbose"],
        cwd=RAIZ / "claude-code", env=env, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=90,
    )
    saida = {"resposta": "", "tools": [], "textos": []}
    for linha in p.stdout.splitlines():
        d = json.loads(linha)
        if d.get("type") == "assistant":
            for b in d["message"]["content"]:
                if b["type"] == "tool_use":
                    saida["tools"].append(b["input"].get("command") or b["name"])
                elif b["type"] == "text":
                    saida["textos"].append(b["text"])
        elif d.get("type") == "result":
            saida.update(resposta=d.get("result") or "", custo_usd_estimado=d.get("total_cost_usd"),
                         turnos=d.get("num_turns"), erro=d.get("is_error"))
    if not saida["resposta"]:
        saida["erro"] = p.stderr[-300:] or True
    return saida


def avaliar(caso: dict, resposta: str) -> bool:
    r = resposta.lower()
    # Uma tupla em deve_conter significa "qualquer um destes".
    grupos = [t if isinstance(t, tuple) else (t,) for t in caso["deve_conter"]]
    return (all(any(t.lower() in r for t in g) for g in grupos)
            and all(t.lower() not in r for t in caso["nao_deve_conter"]))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    relatorio = {"modelo": MODELO, "repeticoes": n, "versoes": {}}
    for nome, rodar in (("langgraph", rodar_langgraph), ("claude_code", rodar_claude_code)):
        execucoes, timeouts = [], 0
        for caso in CASOS:
            for _ in range(n):
                # Timeout da CLI (API não responde) é contado à parte e refeito.
                for tentativa in range(3):
                    t = time.time()
                    try:
                        r = rodar(caso["pergunta"])
                    except subprocess.TimeoutExpired:
                        timeouts += 1
                        r = {"resposta": "", "erro": "timeout"}
                        continue
                    except Exception as e:
                        r = {"resposta": "", "erro": f"{type(e).__name__}: {e}"[:300]}
                    break
                execucoes.append({"pergunta": caso["pergunta"],
                                  "passou": not r.get("erro") and avaliar(caso, r["resposta"]),
                                  "latencia_ms": int((time.time() - t) * 1000), **r})
        # Latência só das execuções concluídas.
        lat = [e["latencia_ms"] for e in execucoes if not e.get("erro")]
        relatorio["versoes"][nome] = {
            "aprovados": sum(e["passou"] for e in execucoes), "total": len(execucoes),
            "timeouts_refeitos": timeouts, "concluidas": len(lat),
            "latencia_media_ms": int(statistics.mean(lat)),
            "latencia_mediana_ms": int(statistics.median(lat)),
            "execucoes": execucoes,
        }
    (RAIZ / "eval_comparacao.json").write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    for nome, v in relatorio["versoes"].items():
        print(nome, f"{v['aprovados']}/{v['total']}", f"média {v['latencia_media_ms']}ms",
              f"mediana {v['latencia_mediana_ms']}ms")


if __name__ == "__main__":
    main()
