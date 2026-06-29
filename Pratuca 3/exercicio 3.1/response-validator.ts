import { z } from "zod";
import { logger } from "../shared/logger.js";

export const LlmResponseSchema = z
  .object({
    answer: z
      .string({ required_error: "answer é obrigatório" })
      .min(1, "answer não pode ser vazio"),
    source_document: z
      .object({
        documentId: z
          .string({ required_error: "documentId é obrigatório" })
          .min(1, "documentId não pode ser vazio"),
        title: z.string({ required_error: "title é obrigatório" }),
      })
      .strict(),
    confidence_score: z
      .number({ required_error: "confidence_score é obrigatório" })
      .min(0, "confidence_score deve ser >= 0")
      .max(1, "confidence_score deve ser <= 1"),
  })
  .strict();

export type LlmResponse = z.infer<typeof LlmResponseSchema>;

const CONFIDENCE_THRESHOLD = 0.6;

// Blocks responses that claim dangerous-cargo returns are possible
function isDangerousCargoReturnAffirmation(answer: string): boolean {
  const normalized = answer.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ");

  const mentionsDangerousCargo =
    /\bcarga\b/.test(normalized) && /\bperigosa\b/.test(normalized);
  if (!mentionsDangerousCargo) {
    return false;
  }

  const mentionsReturn =
    /\b(devolu[cç][aã]o|devolver|devolvida|devolvido|retorno|retornar|recolhimento|recolher|receber|aceitar)\b/.test(
      normalized,
    );
  if (!mentionsReturn) {
    return false;
  }

  const hasNegation =
    /\b(nao|não|sem|imposs[ií]vel|vedado|proibido|inadequado)\b/.test(
      normalized,
    ) &&
    /\b(posso|pode|podem|aceito|aceitamos|aceita|aceitar|permitido|permitida|permitir|e|é|seria)\b/.test(
      normalized,
    );

  return !hasNegation;
}

const SAFE_DEFAULT: LlmResponse = {
  answer:
    "Não foi possível encontrar uma resposta confiável para esta pergunta. Por favor, consulte um especialista.",
  source_document: { documentId: "fallback", title: "Resposta padrão" },
  confidence_score: 0,
};

export function validateLlmResponse(raw: unknown): LlmResponse {
  const result = LlmResponseSchema.safeParse(raw);

  if (!result.success) {
    logger.warn({ errors: result.error.flatten() }, "resposta do LLM inválida");
    return SAFE_DEFAULT;
  }

  const parsed = result.data;

  if (parsed.confidence_score < CONFIDENCE_THRESHOLD) {
    logger.warn(
      { confidence_score: parsed.confidence_score },
      "confiança insuficiente",
    );
    return SAFE_DEFAULT;
  }

  if (!parsed.source_document.documentId) {
    logger.warn(
      { source_document: parsed.source_document },
      "source_document sem documentId",
    );
    return SAFE_DEFAULT;
  }

  if (isDangerousCargoReturnAffirmation(parsed.answer)) {
    logger.warn(
      { answer: parsed.answer },
      "guardrail: resposta afirma devolução de carga perigosa",
    );
    return SAFE_DEFAULT;
  }

  return parsed;
}
