import { z } from "zod";
import type { QueryRequest, QueryResponse } from "../../shared/types.js";

export const QueryRequestSchema = z.object({
  question: z
    .string({ required_error: "question é obrigatória" })
    .min(1, "question não pode ser vazia")
    .max(1000, "question não pode exceder 1000 caracteres"),
  attendantId: z.string().optional(),
});

export const QueryResponseSchema = z.object({
  answer: z.string(),
  sourceDocuments: z.array(
    z.object({
      documentId: z.string(),
      title: z.string(),
    })
  ),
  latencyMs: z.number(),
});

export function validateQueryRequest(body: unknown): QueryRequest {
  return QueryRequestSchema.parse(body);
}

export function validateQueryResponse(data: unknown): QueryResponse {
  return QueryResponseSchema.parse(data);
}
