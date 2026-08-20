"""
API REST que expõe o agente.
"""

import time
import uuid

from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from app.agent.graph import AGENTE
from app.guardrails.rules import (
    GuardrailViolation,
    mascarar_pii,
    validar_entrada,
    validar_saida,
)

app = FastAPI(
    title="Delivery Support Agent",
    description="Agente de suporte com RAG, tools e guardrails",
    version="1.0.0",
)


class PerguntaRequest(BaseModel):
    mensagem: str = Field(..., description="Pergunta do cliente", max_length=2000)


class RespostaResponse(BaseModel):
    resposta: str
    trace_id: str
    latencia_ms: int
    tools_usadas: list[str]


@app.get("/health")
def health():
    """Endpoint de saúde — usado pelo Kubernetes para saber se o serviço está vivo."""
    return {"status": "ok"}


@app.post("/v1/suporte/perguntar", response_model=RespostaResponse)
def perguntar(req: PerguntaRequest):
    trace_id = str(uuid.uuid4())
    inicio = time.time()

    # GUARDRAIL DE ENTRADA
    try:
        validar_entrada(req.mensagem)
    except GuardrailViolation as e:
        raise HTTPException(status_code=400, detail=str(e))

    # EXECUÇÃO DO AGENTE
    resultado = AGENTE.invoke({
        "messages": [HumanMessage(content=req.mensagem)],
        "contexto": "",
    })

    resposta_bruta = resultado["messages"][-1].content

    # Registra quais tools foram chamadas (observabilidade básica)
    tools_usadas = [
        c["name"]
        for m in resultado["messages"]
        if hasattr(m, "tool_calls")
        for c in (m.tool_calls or [])
    ]

    # GUARDRAILS DE SAÍDA
    resposta = validar_saida(resposta_bruta)
    resposta = mascarar_pii(resposta)

    latencia = int((time.time() - inicio) * 1000)

    # Log estruturado — em produção iria para Langfuse/Datadog
    print({
        "trace_id": trace_id,
        "latencia_ms": latencia,
        "tools": tools_usadas,
        "chars_entrada": len(req.mensagem),
        "chars_saida": len(resposta),
    })

    return RespostaResponse(
        resposta=resposta,
        trace_id=trace_id,
        latencia_ms=latencia,
        tools_usadas=tools_usadas,
    )