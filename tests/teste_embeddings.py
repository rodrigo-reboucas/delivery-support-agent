"""
Testes demonstrativos de embeddings e busca semântica,
usando o MESMO modelo do seu projeto delivery-support-agent.
"""

from sentence_transformers import SentenceTransformer, util
import numpy as np

print("Carregando modelo (primeira vez baixa ~470MB, depois fica em cache)...")
modelo = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
print(f"Modelo carregado. Dimensão do vetor: {modelo.get_sentence_embedding_dimension()}\n")

# As mesmas 4 seções do seu politicas.md
chunks = {
    "reembolso": "Pedidos com atraso superior a 30 minutos em relação ao prazo estimado têm direito a reembolso parcial de 20% do valor do pedido. Pedidos com atraso superior a 60 minutos têm direito a reembolso integral.",
    "cancelamento": "O cliente pode cancelar sem custo até o momento em que o restaurante aceita o pedido. Após o restaurante aceitar e iniciar o preparo, o cancelamento gera cobrança de 50% do valor.",
    "qualidade": "Reclamações sobre qualidade da comida devem ser registradas em até 24 horas após a entrega.",
    "prazo": "O prazo estimado exibido no aplicativo considera tempo de preparo e deslocamento. Em dias de chuva forte ou alta demanda, o prazo pode ser estendido automaticamente.",
}

print("="*70)
print("TESTE 1 — Embedando os 4 chunks e mostrando o vetor (primeiros 8 números)")
print("="*70)
embeddings = {}
for nome, texto in chunks.items():
    vetor = modelo.encode(texto)
    embeddings[nome] = vetor
    print(f"\n[{nome}] vetor de {len(vetor)} dimensões, primeiros 8 valores:")
    print(np.round(vetor[:8], 4))

print("\n" + "="*70)
print("TESTE 2 — Perguntas de teste e o chunk mais similar (o que o RAG faria)")
print("="*70)

perguntas_teste = [
    "meu pedido atrasou muito, quero meu dinheiro de volta",
    "posso desistir da compra depois que já mandaram pra cozinha?",
    "a comida chegou estragada, o que eu faço?",
    "por que está demorando tanto pra chegar hoje?",
    "quero saber sobre o clima em São Paulo",  # pergunta fora de escopo, de propósito
]

nomes_chunks = list(chunks.keys())
matriz_chunks = np.array([embeddings[n] for n in nomes_chunks])

for pergunta in perguntas_teste:
    vetor_pergunta = modelo.encode(pergunta)
    similaridades = util.cos_sim(vetor_pergunta, matriz_chunks)[0].numpy()

    ordem = np.argsort(-similaridades)
    melhor = nomes_chunks[ordem[0]]
    score_melhor = similaridades[ordem[0]]

    print(f"\nPergunta: \"{pergunta}\"")
    for i in ordem:
        marcador = "→" if i == ordem[0] else " "
        print(f"  {marcador} {nomes_chunks[i]:15s} similaridade: {similaridades[i]:.4f}")

print("\n" + "="*70)
print("TESTE 3 — Multilingual de verdade: mesma pergunta em 3 idiomas")
print("="*70)
pergunta_multilang = {
    "português": "meu pedido atrasou, posso pedir reembolso?",
    "inglês": "my order was late, can I get a refund?",
    "espanhol": "mi pedido llegó tarde, ¿puedo pedir un reembolso?",
}

for idioma, pergunta in pergunta_multilang.items():
    vetor_pergunta = modelo.encode(pergunta)
    similaridades = util.cos_sim(vetor_pergunta, matriz_chunks)[0].numpy()
    melhor_idx = np.argmax(similaridades)
    print(f"\n[{idioma}] \"{pergunta}\"")
    print(f"  → chunk mais próximo: {nomes_chunks[melhor_idx]} (score: {similaridades[melhor_idx]:.4f})")

print("\n" + "="*70)
print("TESTE 4 — Duas frases com MESMO significado, palavras DIFERENTES")
print("="*70)
frase_a = "quero cancelar meu pedido"
frase_b = "não quero mais o pedido, desisti da compra"
frase_c = "qual o horário de funcionamento do restaurante?"  # não relacionada

vec_a = modelo.encode(frase_a)
vec_b = modelo.encode(frase_b)
vec_c = modelo.encode(frase_c)

sim_ab = util.cos_sim(vec_a, vec_b).item()
sim_ac = util.cos_sim(vec_a, vec_c).item()

print(f"\nFrase A: \"{frase_a}\"")
print(f"Frase B: \"{frase_b}\"")
print(f"Frase C: \"{frase_c}\"")
print(f"\nSimilaridade A-B (significado parecido, palavras diferentes): {sim_ab:.4f}")
print(f"Similaridade A-C (significado diferente):                      {sim_ac:.4f}")
print("\n(Isso é a prova de que o embedding captura SIGNIFICADO, não só palavras-chave)")
