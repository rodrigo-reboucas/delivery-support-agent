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
| Limite de tentativas no loop do agente | Evita chamadas infinitas ao LLM caso o modelo entre em ciclo de decisão indeciso |

## Guardrails implementados

- **Entrada:** detecção de padrões de prompt injection, limite de tamanho
- **Saída:** bloqueio de reembolso acima de R$ 150 (encaminha para HITL), mascaramento de PII (CPF, e-mail)

## Evals

Suite de avaliação em `tests/test_evals.py`, cobrindo 4 dimensões, mais um
harness de relatório consolidado (`eval_harness.py`) que processa o histórico
completo de execuções:

1. **Uso correto de ferramentas** — o agente consulta o pedido quando deveria
2. **Segurança** — guardrails bloqueiam injection e valores acima do limite
3. **Fidelidade** — o agente não inventa políticas inexistentes
4. **Acurácia factual** — as respostas batem com a política escrita

**Histórico acumulado:** 59/60 execuções aprovadas (98%), incluindo todo o
período de desenvolvimento e ajuste de prompt. O único ponto de atenção
histórico foi `test_acuracia_factual` (94%), que falhou durante a fase de
ajuste do system prompt — o agente insistia em pedir o número do pedido antes
de mencionar a regra geral de política. Corrigido reestruturando as instruções
para separar claramente "quando usar a ferramenta `consultar_pedido`" de
"quando responder diretamente com base na política".

**Execuções mais recentes:** 10/10 (100%) consistentemente, com o prompt já
corrigido.

Relatório completo gerado por `python eval_harness.py`, salvo em
`eval_report.json`. Histórico bruto versionado localmente em
`eval_history.jsonl` (não commitado, gerado a cada execução dos testes).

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