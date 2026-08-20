"""
eval_harness.py — mede a qualidade e a latência do agente de forma sistemática,
executando-o diretamente (sem depender do pytest ou de histórico prévio).

Diferença deliberada em relação a tests/test_evals.py: aquele arquivo é um
conjunto de testes automatizados (trava o desenvolvimento se algo quebrar).
Este harness é autossuficiente — dispara as perguntas, mede tempo de resposta
e gera um relatório de qualidade, útil para acompanhar a saúde do agente ao
longo do tempo, independentemente de rodar dentro de um pipeline de testes.

O dataset de acurácia factual é IMPORTADO de casos_avaliacao.py — o mesmo
usado por tests/test_evals.py — para evitar divergência entre os dois,
incluindo a checagem dupla (deve_conter / nao_deve_conter). Um caso extra
(tool-calling) é definido só aqui, porque o objetivo específico deste
harness é medir a diferença de latência entre uma resposta direta e uma
que passa por um ciclo de tool-calling.
"""

import json
import time

from langchain_core.messages import HumanMessage

from app.agent.graph import AGENTE
from app.guardrails.rules import validar_saida
from casos_avaliacao import CASOS_ACURACIA_FACTUAL

CASO_TOOL_CALLING = {
    "pergunta": "O pedido 12345 atrasou, tenho direito a reembolso?",
    "deve_conter": ["reembolso"],
    "nao_deve_conter": [],
}

DATASET = CASOS_ACURACIA_FACTUAL + [CASO_TOOL_CALLING]


def rodar_evals():
    resultados = []
    for caso in DATASET:
        inicio = time.time()
        r = AGENTE.invoke({
            "messages": [HumanMessage(content=caso["pergunta"])],
            "contexto": "",
        })
        resposta = validar_saida(r["messages"][-1].content).lower()
        latencia = int((time.time() - inicio) * 1000)

        contem_esperado = all(t.lower() in resposta for t in caso["deve_conter"])
        nao_contem_indevido = all(t.lower() not in resposta for t in caso["nao_deve_conter"])
        passou = contem_esperado and nao_contem_indevido

        resultados.append({
            "pergunta": caso["pergunta"],
            "passou": passou,
            "latencia_ms": latencia,
            "resposta": resposta[:200],
        })

    aprovados = sum(1 for r in resultados if r["passou"])
    latencia_media = sum(r["latencia_ms"] for r in resultados) // len(resultados)

    print(f"\n{'='*50}")
    print(f"EVAL HARNESS — execução direta do agente")
    print(f"{'='*50}")
    print(f"Taxa de aprovação: {aprovados}/{len(resultados)} "
          f"({100*aprovados/len(resultados):.0f}%)")
    print(f"Latência média: {latencia_media}ms\n")

    for r in resultados:
        status = "PASSOU" if r["passou"] else "FALHOU"
        print(f"[{status}] ({r['latencia_ms']}ms) {r['pergunta']}")

    relatorio = {
        "total": len(resultados),
        "aprovados": aprovados,
        "taxa_aprovacao": round(100 * aprovados / len(resultados), 1),
        "latencia_media_ms": latencia_media,
        "resultados": resultados,
    }
    with open("eval_report.json", "w", encoding="utf-8") as f:
        json.dump(relatorio, f, indent=2, ensure_ascii=False)

    print(f"\nRelatório salvo em eval_report.json")


if __name__ == "__main__":
    rodar_evals()