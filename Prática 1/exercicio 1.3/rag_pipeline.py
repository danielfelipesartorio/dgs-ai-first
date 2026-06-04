"""
Pipeline de RAG — Demonstração completa

Executa as três etapas em sequência:
  1. Ingestão (se a base ainda não existir)
  2. Busca por similaridade
  3. Montagem do prompt

Uso:
  python rag_pipeline.py
  python rag_pipeline.py --reingestao    # força reingestão mesmo se a base já existir
"""

import argparse
from pathlib import Path

CHROMA_PATH = Path(__file__).parent / "chroma_db"

PERGUNTAS_EXEMPLO = [
    "Qual o prazo para devolver uma mercadoria?",
    "Posso devolver uma carga perigosa?",
    "Qual o SLA de atendimento para cliente Gold?",
    "Como é calculado o frete especial para 600kg com destino ao Norte?",
]


def main(reingestao: bool = False):
    # Etapa 1: Ingestão
    if not CHROMA_PATH.exists() or reingestao:
        print(">>> Etapa 1: Ingestão de documentos\n")
        from ingestao import ingest
        ingest()
    else:
        print(f">>> Base ChromaDB já existe em '{CHROMA_PATH}'. Pulando ingestão.")
        print("    (use --reingestao para forçar reingestão)\n")

    # Etapas 2 e 3 para cada pergunta de exemplo
    from busca import buscar
    from montagem_prompt import montar_prompt, exibir_prompt

    for pergunta in PERGUNTAS_EXEMPLO:
        print("\n" + "=" * 70)
        print(f"PERGUNTA: {pergunta}")
        print("=" * 70)

        # Etapa 2: Busca
        chunks = buscar(pergunta, n_results=4)
        print(f"\n>>> Etapa 2: {len(chunks)} chunks recuperados")
        for i, c in enumerate(chunks, 1):
            print(f"  {i}. [{c.source}] {c.section}  (score={c.score:.4f})")

        # Etapa 3: Montagem do prompt
        print("\n>>> Etapa 3: Prompt montado")
        prompt = montar_prompt(pergunta, chunks)
        exibir_prompt(prompt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RAG Pipeline — NovaTech")
    parser.add_argument(
        "--reingestao",
        action="store_true",
        help="Força reingestão dos documentos no ChromaDB",
    )
    args = parser.parse_args()
    main(reingestao=args.reingestao)
