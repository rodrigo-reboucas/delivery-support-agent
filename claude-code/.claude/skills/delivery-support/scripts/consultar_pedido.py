#!/usr/bin/env python3
"""
consultar_pedido.py — script CLI chamado pelo Claude Code (via tool de Bash)
para consultar os dados de um pedido específico.

Uso: python3 consultar_pedido.py <pedido_id>
"""

import sys

from regras_reembolso import descrever_pedido

PEDIDOS_FAKE = {
    "12345": {
        "id": "12345",
        "restaurante": "Cantina da Vila",
        "valor": 87.50,
        "status": "entregue",
        "prazo_estimado_min": 40,
        "tempo_real_min": 95,  # atrasou 55 minutos
    },
    "67890": {
        "id": "67890",
        "restaurante": "Sushi Express",
        "valor": 220.00,
        "status": "em_preparo",
        "prazo_estimado_min": 50,
        "tempo_real_min": 20,
    },
    "55555": {
        "id": "55555",
        "restaurante": "Churrascaria Boi na Brasa",
        "valor": 220.00,
        "status": "entregue",
        "prazo_estimado_min": 40,
        "tempo_real_min": 130,  # atrasou 90 min: integral, acima do limite
    },
}


def main():
    if len(sys.argv) != 2:
        print("Uso: python3 consultar_pedido.py <pedido_id>", file=sys.stderr)
        sys.exit(1)

    pedido_id = sys.argv[1]
    pedido = PEDIDOS_FAKE.get(pedido_id)

    if not pedido:
        print(f"Pedido {pedido_id} não encontrado.")
        sys.exit(0)

    print(descrever_pedido(pedido))


if __name__ == "__main__":
    main()
