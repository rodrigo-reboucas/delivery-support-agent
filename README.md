# Delivery Support Agent

Agente de suporte ao cliente para aplicativos de delivery, construído com
RAG, orquestração de agentes e guardrails em camadas.

**Problema:** o suporte de um app de delivery responde as mesmas perguntas o
dia todo (atraso, reembolso, cancelamento), e um erro de regra custa dinheiro.
O agente responde com base nas políticas da empresa e bloqueia em código o que
não pode decidir sozinho.

**Resultado:**
- **10/10** testes aprovados (pytest) e **59/60** execuções aprovadas no
  histórico de desenvolvimento (98%)
- Latência média de **1,85 s** (~2,8 s quando aciona uma tool)
- Reembolso acima de **R$ 150** sempre vai para um atendente humano

**Stack:** FastAPI · LangGraph · ChromaDB · Claude (langchain-anthropic) · Docker · pytest

## Exemplo de uso

Com a API rodando (veja [Como rodar](#como-rodar)):

```bash
curl -X POST http://localhost:8000/v1/suporte/perguntar \
  -H "Content-Type: application/json" \
  -d '{"mensagem": "Atrasou 70 minutos, quanto recebo de volta?"}'
```

Formato da resposta (os valores abaixo indicam o tipo de cada campo):

```text
{
  "resposta": "<string: texto gerado pelo agente>",
  "trace_id": "<string: UUID da requisição>",
  "latencia_ms": <int: tempo total em milissegundos>,
  "tools_usadas": [<string: nome de cada tool chamada>]
}
```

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
| Dataset de eval em módulo compartilhado (`casos_avaliacao.py`) | Evita que as perguntas e critérios de aprovação divirjam entre `test_evals.py` e `eval_harness.py` |

## Guardrails implementados

- **Entrada:** detecção de padrões de prompt injection, limite de tamanho
- **Saída:** bloqueio de reembolso acima de R$ 150 (encaminha para HITL), mascaramento de PII (CPF, e-mail)

## Evals

Este projeto tem **três mecanismos de avaliação**, cada um com um papel
diferente no ciclo de desenvolvimento:

### 1. `tests/test_evals.py` — testes automatizados (pytest)

Roda dentro do ciclo normal de desenvolvimento (`python -m pytest tests/ -v`),
travando o fluxo se algum comportamento existente quebrar. Cobre 4 dimensões:
uso correto de ferramentas, segurança (guardrails), fidelidade (não inventa
política inexistente) e acurácia factual. Cada execução é registrada em
`eval_history.jsonl` (não commitado, gerado localmente).

### 2. `eval_harness.py` — harness autossuficiente, estado atual

Script independente (`python eval_harness.py`) que executa o agente
diretamente, sem depender do pytest ou de histórico prévio. Mede **latência**
por pergunta — métrica que os testes do pytest não capturam. Reflete sempre
o **estado atual** do agente numa execução isolada. Gera `eval_report.json`.

### 3. `eval_report_historico.py` — agregador da evolução

Lê o `eval_history.jsonl` já acumulado pelo pytest e resume a **evolução**
do projeto ao longo do desenvolvimento — incluindo falhas já corrigidas.
Não executa o agente; só processa o que já foi registrado. Gera
`eval_report_historico.json`.

### Dataset compartilhado (`casos_avaliacao.py`)

As perguntas de acurácia factual usadas tanto por `test_evals.py` quanto por
`eval_harness.py` vivem em um módulo único, importado pelos dois. Cada caso
define duas checagens complementares — `deve_conter` (a informação certa
precisa estar na resposta) e `nao_deve_conter` (a resposta não pode estar
contaminada com informação de um cenário diferente, ex: confundir o
percentual de reembolso parcial com o de reembolso integral) — garantindo
que os dois arquivos apliquem exatamente o mesmo rigor de avaliação.

O `eval_harness.py` mantém apenas um caso adicional próprio (uma pergunta
que aciona `consultar_pedido`), porque seu objetivo específico é medir a
diferença de latência entre uma resposta direta e uma que passa por um ciclo
de tool-calling — esse caso não faz sentido duplicar no pytest, que já cobre
o uso de tools separadamente em `test_consulta_pedido_quando_id_mencionado`.

**Resultados:**

- **Testes via pytest:** 10/10 (100%) na versão atual do prompt. Durante o
  desenvolvimento, `test_acuracia_factual` falhou algumas vezes por
  ambiguidade no system prompt entre "responder regra geral da política" e
  "consultar dados de um pedido específico" — corrigido reestruturando as
  instruções em seções claras.

- **Harness (execução isolada, estado atual):** 4/4 (100%), latência média
  de 1850ms. A pergunta que aciona a tool `consultar_pedido` leva quase o
  dobro do tempo das demais (2777ms vs. ~1400-1750ms) — evidência direta do
  custo de latência de um ciclo extra de tool-calling (`llm → tools → llm`
  vs. uma única passagem pelo `llm`).

- **Histórico evolutivo acumulado:** 59/60 execuções aprovadas (98%),
  refletindo todo o período de ajuste de prompt, incluindo as falhas já
  corrigidas.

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

### Rodando os evals

```bash
python -m pytest tests/ -v          # testes automatizados, trava se algo quebrar
python eval_harness.py               # relatório com latência, execução isolada
python eval_report_historico.py      # resumo evolutivo do histórico acumulado
```

## Limitações conhecidas

- Base de pedidos é mockada (em produção seria um MCP server ou API real)
- Sem memória entre sessões (cada pergunta é independente)
- Guardrail de injection usa regex; em produção usaria LLM Guard ou similar

## Próximos passos

- [ ] Memória de conversa (episódica) com persistência
- [ ] Tracing com Langfuse
- [ ] Deploy em Kubernetes com HPA