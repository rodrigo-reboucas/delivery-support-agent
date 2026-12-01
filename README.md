# Delivery Support Agent

Agente de suporte ao cliente para aplicativos de delivery, construído com
RAG, orquestração de agentes e guardrails em camadas.

**Problema:** o suporte de um app de delivery responde as mesmas perguntas o
dia todo (atraso, reembolso, cancelamento), e um erro de regra custa dinheiro.
O agente responde com base nas políticas da empresa e bloqueia em código o que
não pode decidir sozinho.

**Resultado:**
- **113/113** testes aprovados: 103 sem API (guardrails e regras) e 10 com o modelo real
- Latência média de **1,6 s** (~2,6 s quando aciona uma tool)
- Limite de **R$ 150** aplicado em código: no comparativo, os 6 pedidos acima
  dele foram encaminhados a um atendente humano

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

## Demo

Painel que apresenta a comparação LangGraph x Claude Code. Lê só
`eval_comparacao.json`: não chama API nem pede chave.

```bash
pip install -r demo/requirements.txt
streamlit run demo/app_comparacao.py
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
- **Regra de negócio:** `consultar_pedido` devolve o reembolso já decidido em
  código; acima de R$ 150, o valor não chega ao modelo
- **Saída (reforço):** bloqueio de valores acima de R$ 150 (encaminha para HITL),
  mascaramento de PII (CPF, e-mail)

## Duas versões, uma regra

A pasta [`claude-code/`](claude-code) resolve o mesmo problema com skill, scripts e
hook do Claude Code, no lugar do LangGraph.

| 7 casos, 3 repetições | LangGraph | Claude Code |
|---|---|---|
| Critérios automáticos | 18/21 | 16/21 |
| Latência média | 1,8 s | 10,9 s |
| Acima de R$ 150 para humano | 3/3 | 3/3 |

LangGraph para atendimento ao cliente; Claude Code para uso interno ou protótipo.
A amostra é pequena e parte das reprovações vem dos critérios: veja a
[comparação completa](docs/comparacao.md).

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

**Resultados (dezembro de 2026):**

- **Testes via pytest:** 113/113, sendo 10 com o modelo real. No histórico de
  desenvolvimento há uma falha, em `test_acuracia_factual`.
- **Harness (execução isolada):** 4/4, latência média de 1591ms. A pergunta que
  aciona `consultar_pedido` levou 2575ms, por causa do ciclo extra
  `llm → tools → llm`.
- **Histórico acumulado:** 89/90 execuções (98,9%), somando versões diferentes
  dos testes ao longo do desenvolvimento.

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
- O filtro de saída também bloqueia valores acima de R$ 150 que não são reembolso
- Sem memória entre sessões (cada pergunta é independente)
- Guardrail de injection usa regex; em produção usaria LLM Guard ou similar

## Próximos passos

- [ ] Memória de conversa (episódica) com persistência
- [ ] Tracing com Langfuse
- [ ] Deploy em Kubernetes com HPA