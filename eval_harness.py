"""
eval_harness.py — gera um relatório de qualidade a partir do histórico
de execuções já registrado pelos testes em tests/test_evals.py.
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

    print(f"\n{'='*50}")
    print(f"RELATÓRIO DE QUALIDADE — {total_geral} execuções registradas")
    print(f"{'='*50}")
    print(f"Taxa geral: {aprovados_geral}/{total_geral} "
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
    with open("eval_report.json", "w", encoding="utf-8") as f:
        json.dump(relatorio, f, indent=2, ensure_ascii=False)

    print(f"\nRelatório salvo em eval_report.json")


if __name__ == "__main__":
    gerar_relatorio()