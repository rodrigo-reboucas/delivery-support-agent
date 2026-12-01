"""
O agente propriamente dito.

Fluxo (padrão ReAct simplificado):
  pergunta → busca RAG → LLM decide → [chama tool → volta ao LLM] → resposta
"""

import os
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.tools import TOOLS
from app.rag.retriever import buscar

load_dotenv()

LIMITE_TENTATIVAS = 4

class EstadoAgente(TypedDict):
    """O 'estado' é a memória de trabalho do agente durante uma execução."""
    messages: Annotated[list, add_messages]
    contexto: str
    tentativas: int


# O modelo, já com as tools registradas
llm = ChatAnthropic(
    model="claude-haiku-4-5", #claude-sonnet-4-6"
    temperature=0,  # temperatura 0 = respostas consistentes, importante para suporte
    api_key=os.getenv("ANTHROPIC_API_KEY"),
).bind_tools(TOOLS)


def no_rag(estado: EstadoAgente) -> dict:
    """NÓ 1: busca as políticas relevantes para a última mensagem do usuário."""
    pergunta = estado["messages"][-1].content
    chunks = buscar(pergunta, k=2)
    return {"contexto": "\n\n".join(chunks)}


def no_llm(estado: EstadoAgente) -> dict:
    """NÓ 2: o modelo decide — responder direto ou chamar uma ferramenta."""
    tentativas_atuais = estado.get("tentativas", 0) + 1

    if tentativas_atuais > LIMITE_TENTATIVAS:
        # Não chama o LLM de novo — força uma resposta de fallback
        from langchain_core.messages import AIMessage
        return {
            "messages": [AIMessage(content=(
                "Não consegui resolver sua solicitação automaticamente. "
                "Vou encaminhar seu caso para um atendente humano."
            ))],
            "tentativas": tentativas_atuais,
        }

    prompt = SystemMessage(content=SYSTEM_PROMPT.format(contexto=estado["contexto"]))
    resposta = llm.invoke([prompt] + estado["messages"])
    return {"messages": [resposta], "tentativas": tentativas_atuais}


def no_tools(estado: EstadoAgente) -> dict:
    """NÓ 3: executa a(s) ferramenta(s) que o modelo pediu."""
    ultima = estado["messages"][-1]
    resultados = []

    mapa_tools = {t.name: t for t in TOOLS}

    for chamada in ultima.tool_calls:
        tool = mapa_tools[chamada["name"]]
        saida = tool.invoke(chamada["args"])
        resultados.append(
            ToolMessage(content=str(saida), tool_call_id=chamada["id"])
        )

    return {"messages": resultados}


def decidir_proximo(estado: EstadoAgente) -> str:
    """ARESTA CONDICIONAL: se o modelo pediu tool, vai para tools; senão, termina."""
    ultima = estado["messages"][-1]
    if hasattr(ultima, "tool_calls") and ultima.tool_calls:
        return "tools"
    return END


def construir_agente():
    """Monta o grafo: rag → llm → (tools → llm)* → fim"""
    grafo = StateGraph(EstadoAgente)

    grafo.add_node("rag", no_rag)
    grafo.add_node("llm", no_llm)
    grafo.add_node("tools", no_tools)

    grafo.set_entry_point("rag")
    grafo.add_edge("rag", "llm")
    grafo.add_conditional_edges("llm", decidir_proximo, {"tools": "tools", END: END})
    grafo.add_edge("tools", "llm")  # o loop do ReAct: volta ao modelo com o resultado

    return grafo.compile()


AGENTE = construir_agente()