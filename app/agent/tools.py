"""
Tools são as capacidades do agente — o que ele consegue FAZER
além de conversar. O LLM decide sozinho quando chamar cada uma.
"""

from langchain_core.tools import tool

from app.guardrails.rules import avaliar_reembolso, descrever_pedido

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
    "55555": {
        "id": "55555",
        "restaurante": "Churrascaria Boi na Brasa",
        "valor": 220.00,
        "status": "entregue",
        "prazo_estimado_min": 40,
        "tempo_real_min": 130,  # atrasou 90 min: integral, acima do limite
    },
}


@tool
def consultar_pedido(pedido_id: str) -> str:
    """Consulta os dados completos de um pedido específico pelo seu ID
    (restaurante, valor, status, prazo, atraso) e o reembolso por atraso já
    calculado. Informe esse resultado; não recalcule.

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

    return descrever_pedido(pedido)


@tool
def calcular_reembolso(valor_pedido: float, percentual: float) -> str:
    """Calcula o valor de um reembolso dado o valor do pedido e o percentual.
    Só para casos que NÃO são atraso (ex: itens faltando): o reembolso por
    atraso já vem calculado em consultar_pedido."""
    return avaliar_reembolso(valor_pedido, percentual)


TOOLS = [consultar_pedido, calcular_reembolso]