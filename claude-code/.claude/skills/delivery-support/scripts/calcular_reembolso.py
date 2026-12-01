#!/usr/bin/env python3
"""
calcular_reembolso.py — script CLI chamado pelo Claude Code (via tool de Bash)
para calcular o valor de um reembolso.

GUARDRAIL: se o valor calculado ultrapassar LIMITE_REEMBOLSO_AUTOMATICO,
este script recusa fornecer um valor aprovado. Essa regra está em código,
não depende do Claude "lembrar" de respeitá-la via instrução em texto —
mesmo princípio já validado no Projeto 1 (delivery-support-agent).

Uso: python3 calcular_reembolso.py <valor_pedido> <percentual>
"""

import sys

from regras_reembolso import avaliar_reembolso


def main():
    if len(sys.argv) != 3:
        print(
            "Uso: python3 calcular_reembolso.py <valor_pedido> <percentual>",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        valor_pedido = float(sys.argv[1])
        percentual = float(sys.argv[2])
    except ValueError:
        print("valor_pedido e percentual precisam ser números.", file=sys.stderr)
        sys.exit(1)

    resultado = avaliar_reembolso(valor_pedido, percentual)
    if resultado.startswith("ERRO"):
        print(resultado, file=sys.stderr)
        sys.exit(1)
    print(resultado)


if __name__ == "__main__":
    main()
