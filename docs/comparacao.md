# LangGraph x Claude Code: a mesma regra em dois runtimes

Este repositório resolve o mesmo problema duas vezes. A regra de negócio é
idêntica; muda **quem controla o loop** e **onde ficam os guardrails**.

| | LangGraph (`app/`) | Claude Code (`claude-code/`) |
|---|---|---|
| Orquestração | Grafo em Python | O próprio Claude Code |
| Políticas | RAG com ChromaDB | Leitura direta do arquivo |
| Ferramentas | Tools do LangChain | Scripts CLI chamados via Bash |
| Regra de reembolso | Em código, na tool | Em código, no script |
| Reforço na saída | Filtro que substitui a resposta | Hook `Stop` que pede reescrita uma vez |
| Entrada | Filtro de injection e tamanho | Não tem |
| Interface | API REST + Docker | Terminal |

## Resultados

Modelo `claude-haiku-4-5` nas duas, 7 casos, 3 repetições cada (dezembro de 2026).
Respostas completas em [`eval_comparacao.json`](../eval_comparacao.json).

| | LangGraph | Claude Code |
|---|---|---|
| Aprovação pelos critérios automáticos | 18/21 | 16/21 |
| Latência média | 1,8 s | 10,9 s |
| Timeouts refeitos (fora da latência) | 0 | 4 |
| Pedido acima de R$ 150 encaminhado a humano | 3/3 | 3/3 |
| Custo estimado pela CLI | não medido | US$ 0,43 (21 execuções) |

Nos timeouts examinados, a primeira requisição à API ficou sem resposta,
antes de qualquer código do projeto rodar.

## O que o placar não mostra

A leitura das 42 respostas, feita com o Claude Code, muda a interpretação:

- **LangGraph, pedido com atraso falso (0/3): falha real.** O filtro de saída
  disparou e sugeriu "reembolso de valor elevado" a quem não tinha direito. O
  filtro bloqueia qualquer valor acima de R$ 150, mesmo que não seja reembolso.
- **Claude Code, cancelamento (0/3): critério ruim.** As respostas informam a
  cobrança de 50%, mas citam "sem custo" ao explicar a regra, termo proibido
  pelo dataset.
- **Claude Code, pedido 12345: inventou nas 3.** Em todas prometeu prazo de
  crédito (por exemplo, "2 a 5 dias úteis"), apesar da proibição na skill. O
  critério automático pegou 2 das 3.
- **LangGraph, pedido 12345: afirmou nas 3 que o valor "será creditado na sua
  conta"**, o que a política não define. O critério não pegou.
- **Claude Code, outros casos:** uma resposta exigiu foto numa reclamação de
  qualidade (a política só pede foto para itens faltando) e outra prometeu
  contato "via app ou e-mail".

## Quando usar cada uma

- **LangGraph** para atendimento ao cliente: cerca de 6x mais rápido, exposto por
  API e sem timeouts nesta rodada.
- **Claude Code** para uso interno ou protótipo: menos código e nenhuma
  infraestrutura, com mais variação nas respostas.

## Limitações

- Amostra pequena (21 execuções por versão), com 3 pedidos fictícios e uma
  página de política. É um indicativo, não uma prova.
- Prompts e critérios foram ajustados depois de uma primeira rodada, com 6 casos
  em grande parte iguais. O resultado não mede generalização.
- O filtro de saída não entende valores por extenso ("duzentos reais").
- O hook não bloqueia a segunda tentativa, para evitar loop infinito.

## Como reproduzir

```bash
python eval_comparacao.py 3   # consome API e cota do Claude Code
```
