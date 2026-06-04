"""
Pipeline de RAG — Etapa 2: Busca por Similaridade

Recebe uma pergunta, gera o embedding via o mesmo modelo usado na ingestão,
consulta o ChromaDB e retorna os N chunks mais similares com seus scores.
"""

from dataclasses import dataclass
from pathlib import Path
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

CHROMA_PATH = str(Path(__file__).parent / "chroma_db")
COLLECTION_NAME = "novatech_docs"
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"


@dataclass
class ChunkResult:
    chunk_id: str
    text: str
    score: float       # distância L2; quanto menor, mais similar
    source: str
    section: str
    doc_id: str


def buscar(pergunta: str, n_results: int = 4) -> list[ChunkResult]:
    """
    Busca os N chunks mais similares à pergunta no ChromaDB.

    Args:
        pergunta:  Texto da pergunta do usuário.
        n_results: Número de chunks a retornar (default 4).

    Returns:
        Lista de ChunkResult ordenada do mais ao menos similar.
    """
    ef = SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_collection(name=COLLECTION_NAME, embedding_function=ef)

    results = collection.query(
        query_texts=[pergunta],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    chunks: list[ChunkResult] = []
    for i in range(len(results["ids"][0])):
        meta = results["metadatas"][0][i]
        chunks.append(
            ChunkResult(
                chunk_id=results["ids"][0][i],
                text=results["documents"][0][i],
                score=results["distances"][0][i],
                source=meta.get("source", ""),
                section=meta.get("section", ""),
                doc_id=meta.get("doc_id", ""),
            )
        )

    return chunks


if __name__ == "__main__":
    pergunta = "Qual o prazo para devolver uma mercadoria?"
    print(f"Pergunta: {pergunta}\n")

    resultados = buscar(pergunta, n_results=4)
    for i, r in enumerate(resultados, 1):
        print(f"--- Resultado {i} (score={r.score:.4f}) ---")
        print(f"Fonte : {r.source} | Seção: {r.section}")
        print(f"Trecho: {r.text[:200]}...")
        print()
