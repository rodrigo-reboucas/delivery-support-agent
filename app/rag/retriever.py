"""
Este módulo transforma o arquivo de políticas em vetores buscáveis.

Como funciona, em linguagem simples:
1. Quebramos o texto em pedaços (chunks)
2. Cada pedaço vira uma lista de números (embedding) que representa seu significado
3. Quando alguém faz uma pergunta, a pergunta também vira números
4. Buscamos os pedaços cujos números são mais "parecidos" com os da pergunta
"""

import chromadb
from chromadb.utils import embedding_functions
from pathlib import Path

# Onde o banco vetorial vai ficar salvo no disco
DB_PATH = "./chroma_db"
COLLECTION_NAME = "politicas"

# Modelo que transforma texto em vetores. Roda localmente e é gratuito.
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="paraphrase-multilingual-MiniLM-L12-v2"  # funciona bem em português
)


def carregar_chunks(caminho: str = "data/politicas.md") -> list[str]:
    """
    Lê o arquivo de políticas e divide em pedaços.
    Estratégia de chunking: dividimos por seção (cada '#' começa uma nova seção).
    Isso mantém cada chunk com um tópico coerente.
    """
    texto = Path(caminho).read_text(encoding="utf-8")

    chunks = []
    secao_atual = []

    for linha in texto.split("\n"):
        if linha.startswith("# ") and secao_atual:
            # Achou um novo título e já tinha conteúdo acumulado: fecha o chunk anterior
            chunks.append("\n".join(secao_atual).strip())
            secao_atual = [linha]
        else:
            secao_atual.append(linha)

    if secao_atual:
        chunks.append("\n".join(secao_atual).strip())

    # Remove chunks vazios
    return [c for c in chunks if c]


def indexar():
    """
    Cria o índice vetorial. Rode isso UMA VEZ antes de usar o agente.
    """
    client = chromadb.PersistentClient(path=DB_PATH)

    # Se já existe, apaga e recria (útil quando você edita as políticas)
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
    )

    chunks = carregar_chunks()

    collection.add(
        documents=chunks,
        ids=[f"chunk_{i}" for i in range(len(chunks))],
    )

    print(f"✅ Indexados {len(chunks)} chunks.")
    return collection


def buscar(pergunta: str, k: int = 2) -> list[str]:
    """
    Busca os k chunks mais relevantes para a pergunta.

    k=2 é uma escolha deliberada: poucos chunks evitam diluir o contexto
    (o problema do 'Lost in the Middle'). Se as respostas ficarem incompletas,
    aumente para 3. Se ficarem confusas, diminua.
    """
    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
    )

    resultado = collection.query(query_texts=[pergunta], n_results=k)
    return resultado["documents"][0]


if __name__ == "__main__":
    # Permite rodar: python -m app.rag.retriever
    indexar()
    print("\nTeste de busca:")
    for doc in buscar("meu pedido atrasou muito, tenho direito a dinheiro de volta?"):
        print("---")
        print(doc[:200])

        