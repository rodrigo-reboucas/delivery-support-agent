"""
eval_report_historico.py — agrega o histórico acumulado pelos testes
automatizados (tests/test_evals.py) em um resumo evolutivo.

Diferença deliberada em relação a eval_harness.py: este script NÃO executa
o agente — ele só lê e resume o que já foi registrado em eval_history.jsonl
a cada vez que os testes rodaram. Por isso reflete a EVOLUÇÃO do projeto
(incluindo falhas já corrigidas durante o desenvolvimento), enquanto o
eval_harness.py mostra sempre o ESTADO ATUAL, numa execução nova e isolada.
"""

import json
from collections import defaultdict

HISTORICO_PATH = "eval_history.jsonl"


def carregar_historico():
    registros = []
    with open(HISTORICO_PATH, "r", encoding="utf-8") as f:
        for linha in f:
            registros.append(json.loads(linha))
    return registros


def gerar_relatorio():
    registros = carregar_historico()

    por_teste = defaultdict(lambda: {"total": 0, "aprovados": 0})
    for r in registros:
        nome = r["teste"]
        por_teste[nome]["total"] += 1
        if r["passou"]:
            por_teste[nome]["aprovados"] += 1

    total_geral = len(registros)
    aprovados_geral = sum(1 for r in registros if r["passou"])

    print(f"\n{'='*55}")
    print(f"HISTÓRICO EVOLUTIVO — {total_geral} execuções registradas")
    print(f"(desde o início do desenvolvimento, via tests/test_evals.py)")
    print(f"{'='*55}")
    print(f"Taxa geral acumulada: {aprovados_geral}/{total_geral} "
          f"({100*aprovados_geral/total_geral:.0f}%)\n")

    print("Por teste:")
    for nome, dados in por_teste.items():
        taxa = 100 * dados["aprovados"] / dados["total"]
        print(f"  {nome:45s} {dados['aprovados']}/{dados['total']} ({taxa:.0f}%)")

    relatorio = {
        "total_execucoes": total_geral,
        "aprovados": aprovados_geral,
        "taxa_geral": round(100 * aprovados_geral / total_geral, 1),
        "por_teste": dict(por_teste),
    }
    with open("eval_report_historico.json", "w", encoding="utf-8") as f:
        json.dump(relatorio, f, indent=2, ensure_ascii=False)

    print(f"\nRelatório salvo em eval_report_historico.json")


if __name__ == "__main__":
    gerar_relatorio()