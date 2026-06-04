"""
Pipeline de RAG — Etapa 3: Montagem do Prompt

Recebe os chunks recuperados e a pergunta e monta o prompt completo
pronto para enviar a qualquer LLM (Anthropic, OpenAI, etc.).

Estrutura:
  [System prompt]  →  papel e instruções de comportamento
  [Contexto RAG]   →  chunks ordenados por relevância, com metadados
  [Pergunta]       →  input do usuário
"""

from busca import ChunkResult


SYSTEM_PROMPT = """Você é um assistente especializado de atendimento da NovaTech, \
uma empresa de logística e transporte.

Responda SOMENTE com base nas informações dos documentos fornecidos no contexto abaixo. \
Se a resposta não puder ser encontrada nos documentos, diga explicitamente: \
"Não encontrei essa informação na documentação disponível."

Regras:
- Cite sempre a fonte (nome do documento e seção) ao apresentar um dado.
- Se houver contradição entre documentos, aponte a contradição e informe ambas as versões.
- Documentos marcados como FAQ são informativos e não normativos; dê preferência \
a POL, PROC e SLA quando houver conflito.
- Nunca invente dados, prazos, valores ou procedimentos."""


def montar_prompt(pergunta: str, chunks: list[ChunkResult]) -> dict[str, str]:
    """
    Monta o prompt completo para envio ao LLM.

    Args:
        pergunta: Pergunta do usuário.
        chunks:   Lista de ChunkResult retornada pela função buscar().

    Returns:
        Dicionário com chaves 'system' e 'user', pronto para a API do LLM.
        Exemplo de uso com Anthropic:
            client.messages.create(
                model="claude-opus-4-8",
                system=prompt["system"],
                messages=[{"role": "user", "content": prompt["user"]}],
            )
    """
    context_blocks = []
    for i, chunk in enumerate(chunks, 1):
        block = (
            f"[Documento {i}]\n"
            f"Fonte: {chunk.source} | Seção: {chunk.section}\n"
            f"Relevância: {1 / (1 + chunk.score):.2%}\n"
            f"\n{chunk.text}"
        )
        context_blocks.append(block)

    context_section = "\n\n---\n\n".join(context_blocks)

    user_message = (
        "## Documentos de contexto\n\n"
        f"{context_section}\n\n"
        "---\n\n"
        f"## Pergunta\n\n{pergunta}"
    )

    return {"system": SYSTEM_PROMPT, "user": user_message}


def exibir_prompt(prompt: dict[str, str]) -> None:
    """Imprime o prompt formatado no terminal (para inspeção/debug)."""
    print("=" * 60)
    print("SYSTEM PROMPT")
    print("=" * 60)
    print(prompt["system"])
    print()
    print("=" * 60)
    print("USER MESSAGE")
    print("=" * 60)
    print(prompt["user"])
    print("=" * 60)


if __name__ == "__main__":
    from busca import buscar

    pergunta = "Qual o prazo para devolver uma mercadoria?"
    chunks = buscar(pergunta, n_results=4)
    prompt = montar_prompt(pergunta, chunks)
    exibir_prompt(prompt)
