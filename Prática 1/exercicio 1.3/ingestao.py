"""
Pipeline de RAG — Etapa 1: Ingestão

Estratégia de chunking: seção-por-seção (header-based) com fallback por tamanho.

Justificativa:
  Os documentos da NovaTech são markdown estruturado com headers ## e ###, onde
  cada seção já delimita um tópico coerente (ex: "Prazo geral", "Exceções",
  "Multiplicadores regionais"). Dividir por seção preserva a unidade semântica
  e evita cortar no meio de uma regra ou tabela.

  Se uma seção exceder MAX_CHUNK_CHARS (~800 chars ≈ 200 tokens), ela é
  fatiada com janela deslizante e sobreposição de 20%, evitando perda de
  contexto nas fronteiras.

  Cada chunk carrega metadados (documento de origem, título da seção, índice)
  para rastreabilidade na resposta final.

Uso:
  pip install -r requirements.txt
  python ingestao.py
"""

import re
from pathlib import Path
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

DOCS_DIR = Path(__file__).parent.parent  # pasta "Prática 1"
DOC_FILES = [
    "POL-001-politica-devolucao.md",
    "PROC-042-frete-especial-v1.md",
    "PROC-042-v2-frete-especial-revisado.md",
    "SLA-2024-tabela-sla-clientes.md",
    "FAQ-atendimento.md",
]

CHROMA_PATH = str(Path(__file__).parent / "chroma_db")
COLLECTION_NAME = "novatech_docs"
# multilingual para suporte ao português
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

MAX_CHUNK_CHARS = 800   # ~200 tokens; acima disso aplica sliding window
OVERLAP_RATIO = 0.2     # 20% de sobreposição entre sub-chunks


def split_by_sections(text: str) -> list[dict]:
    """Divide o markdown em seções pelos headers ## e ###."""
    pattern = re.compile(r"^(#{2,3})\s+(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(text))

    sections = []
    for i, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if content:
            sections.append({"title": title, "content": content})

    # conteúdo antes do primeiro header (frontmatter/cabeçalho do doc)
    if matches:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.insert(0, {"title": "Cabeçalho", "content": preamble})
    else:
        sections.append({"title": "Documento completo", "content": text.strip()})

    return sections


def sliding_window(text: str, max_chars: int, overlap_ratio: float) -> list[str]:
    """Fatia um texto longo com sobreposição para não perder contexto nas bordas."""
    step = int(max_chars * (1 - overlap_ratio))
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start += step
    return chunks


def chunk_document(doc_id: str, source_file: str, text: str) -> list[dict]:
    """Aplica a estratégia de chunking e devolve lista de chunks com metadados."""
    sections = split_by_sections(text)
    chunks = []
    chunk_index = 0

    for section in sections:
        content = section["content"]
        title = section["title"]

        if len(content) <= MAX_CHUNK_CHARS:
            chunks.append({
                "id": f"{doc_id}_{chunk_index:03d}",
                "text": f"[{title}]\n{content}",
                "metadata": {
                    "doc_id": doc_id,
                    "source": source_file,
                    "section": title,
                    "chunk_index": chunk_index,
                },
            })
            chunk_index += 1
        else:
            sub_chunks = sliding_window(content, MAX_CHUNK_CHARS, OVERLAP_RATIO)
            for sub_i, sub in enumerate(sub_chunks):
                chunks.append({
                    "id": f"{doc_id}_{chunk_index:03d}",
                    "text": f"[{title} — parte {sub_i + 1}/{len(sub_chunks)}]\n{sub}",
                    "metadata": {
                        "doc_id": doc_id,
                        "source": source_file,
                        "section": f"{title} (parte {sub_i + 1})",
                        "chunk_index": chunk_index,
                    },
                })
                chunk_index += 1

    return chunks


def ingest():
    ef = SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=CHROMA_PATH)

    # recria a collection para garantir ingestão limpa
    client.delete_collection(COLLECTION_NAME) if COLLECTION_NAME in [
        c.name for c in client.list_collections()
    ] else None
    collection = client.create_collection(
        name=COLLECTION_NAME, embedding_function=ef
    )

    total_chunks = 0
    for filename in DOC_FILES:
        filepath = DOCS_DIR / filename
        if not filepath.exists():
            print(f"[AVISO] Arquivo não encontrado: {filepath}")
            continue

        text = filepath.read_text(encoding="utf-8")
        doc_id = filepath.stem
        chunks = chunk_document(doc_id, filename, text)

        collection.add(
            ids=[c["id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            metadatas=[c["metadata"] for c in chunks],
        )

        print(f"[OK] {filename}: {len(chunks)} chunks ingeridos")
        total_chunks += len(chunks)

    print(f"\nTotal: {total_chunks} chunks armazenados em '{CHROMA_PATH}'")


if __name__ == "__main__":
    ingest()
