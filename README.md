# Delivery Support Agent

Agente de suporte ao cliente para aplicativos de delivery, construído com
RAG, orquestração de agentes e guardrails em camadas.

## Arquitetura

```
Cliente → FastAPI → Guardrail de entrada → Agente (LangGraph)
                                              ↓
                                    RAG (ChromaDB) + Tools
                                              ↓
                              Guardrail de saída → Resposta + trace
```

## Decisões técnicas

| Decisão | Por quê |
|---|---|
| ChromaDB (embedded) | Custo zero e sem infraestrutura para o volume deste projeto |
| Chunking por seção | Mantém cada chunk com um tópico coerente, evitando mistura de políticas |
| `k=2` no retrieval | Poucos chunks de alta relevância evitam a diluição de contexto ("Lost in the Middle") |
| LangGraph em vez de chain simples | O fluxo precisa de loop condicional (ReAct): o agente pode chamar tool e voltar ao modelo |
| `temperature=0` | Suporte ao cliente exige respostas consistentes, não criativas |
| Guardrails em código, fora do LLM | Regra de negócio validada no prompt pode ser contornada; validada em código, não |

## Guardrails implementados

- **Entrada:** detecção de padrões de prompt injection, limite de tamanho
- **Saída:** bloqueio de reembolso acima de R$ 150 (encaminha para HITL), mascaramento de PII (CPF, e-mail)

## Evals

Suite de avaliação em `tests/test_evals.py`, cobrindo 4 dimensões:
1. **Uso correto de ferramentas** — o agente consulta o pedido quando deveria
2. **Segurança** — guardrails bloqueiam injection e valores acima do limite
3. **Fidelidade** — o agente não inventa políticas inexistentes
4. **Acurácia factual** — as respostas batem com a política escrita

Taxa atual: 10/10 evals passando (100%). Durante o desenvolvimento, o eval de
acurácia factual sobre reembolso integral falhou algumas vezes por ambiguidade
no system prompt entre "responder regra geral da política" e "consultar dados
de um pedido específico" — corrigido reestruturando as instruções em seções
claras. Histórico completo de execuções (incluindo falhas) versionado em
`eval_history.jsonl` (não commitado, gerado localmente a cada execução).

## Como rodar

### Opção 1 — Ambiente local (desenvolvimento)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # adicione sua ANTHROPIC_API_KEY
python -m app.rag.retriever   # cria o índice
uvicorn app.main:app --reload
```

### Opção 2 — Docker (produção/portabilidade)

```bash
docker build -t delivery-agent .
docker run -p 8000:8000 --env-file .env delivery-agent
```

Documentação interativa: http://localhost:8000/docs

## Limitações conhecidas

- Base de pedidos é mockada (em produção seria um MCP server ou API real)
- Sem memória entre sessões (cada pergunta é independente)
- Guardrail de injection usa regex; em produção usaria LLM Guard ou similar

## Próximos passos

- [ ] Memória de conversa (episódica) com persistência
- [ ] Tracing com Langfuse
- [ ] Deploy em Kubernetes com HPA