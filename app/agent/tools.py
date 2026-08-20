"""
Tools são as capacidades do agente — o que ele consegue FAZER
além de conversar. O LLM decide sozinho quando chamar cada uma.
"""

from langchain_core.tools import tool

# Banco de dados falso, só para o exemplo funcionar
PEDIDOS_FAKE = {
    "12345": {
        "id": "12345",
        "restaurante": "Cantina da Vila",
        "valor": 87.50,
        "status": "entregue",
        "prazo_estimado_min": 40,
        "tempo_real_min": 95,   # atrasou 55 minutos
    },
    "67890": {
        "id": "67890",
        "restaurante": "Sushi Express",
        "valor": 220.00,
        "status": "em_preparo",
        "prazo_estimado_min": 50,
        "tempo_real_min": 20,
    },
}


@tool
def consultar_pedido(pedido_id: str) -> str:
    """Consulta os dados completos de um pedido específico pelo seu ID
    (restaurante, valor, status, prazo, atraso).

    Use esta ferramenta APENAS quando precisar de dados de um pedido
    específico (ex: cliente informou um número de pedido, ou pediu o
    valor exato de reembolso em reais).

    NÃO use esta ferramenta para perguntas sobre regras gerais da
    política (ex: 'qual o percentual de reembolso para atraso de X
    minutos') — essas devem ser respondidas diretamente com base no
    contexto de políticas fornecido, sem consultar nenhum pedido."""
    pedido = PEDIDOS_FAKE.get(pedido_id)
    if not pedido:
        return f"Pedido {pedido_id} não encontrado."

    atraso = pedido["tempo_real_min"] - pedido["prazo_estimado_min"]
    return (
        f"Pedido {pedido['id']} do restaurante {pedido['restaurante']}. "
        f"Valor: R$ {pedido['valor']:.2f}. Status: {pedido['status']}. "
        f"Prazo estimado: {pedido['prazo_estimado_min']}min. "
        f"Tempo real: {pedido['tempo_real_min']}min. "
        f"Atraso: {atraso}min."
    )


@tool
def calcular_reembolso(valor_pedido: float, percentual: float) -> str:
    """Calcula o valor de um reembolso dado o valor do pedido e o percentual.
    Use depois de identificar na política qual percentual se aplica,
    e depois de ter o valor real do pedido via consultar_pedido."""
    valor = valor_pedido * (percentual / 100)
    return f"Reembolso calculado: R$ {valor:.2f} ({percentual}% de R$ {valor_pedido:.2f})"


TOOLS = [consultar_pedido, calcular_reembolso]