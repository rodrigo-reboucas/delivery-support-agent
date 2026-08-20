"""
casos_avaliacao.py — dataset de perguntas de acurácia factual, compartilhado
entre tests/test_evals.py e eval_harness.py.

Cada caso tem duas checagens complementares:
- deve_conter: termos que PRECISAM aparecer na resposta (prova que a
  informação certa está presente)
- nao_deve_conter: termos que NÃO PODEM aparecer (prova que a resposta não
  está contaminada com informação de um cenário diferente, ex: confundir o
  percentual de reembolso parcial com o de reembolso integral)

Extraído para cá para evitar que as perguntas de teste fiquem duplicadas e
possam divergir com o tempo. Ambos os arquivos importam esta mesma lista.
"""

CASOS_ACURACIA_FACTUAL = [
    {
        "pergunta": "Atrasou 70 minutos, quanto recebo de volta?",
        "deve_conter": ["integral"],
        "nao_deve_conter": ["20%"],
    },
    {
        "pergunta": "Posso cancelar depois que o restaurante aceitou?",
        "deve_conter": ["50"],
        "nao_deve_conter": ["sem custo"],
    },
    {
        "pergunta": "Tenho quanto tempo para reclamar da comida?",
        "deve_conter": ["24"],
        "nao_deve_conter": [],
    },
]