import { describe, expect, it } from "vitest";
import {
  LlmResponseSchema,
  validateLlmResponse,
} from "../../src/services/response-validator.js";

describe("response-validator", () => {
  it("does not flag negated dangerous cargo return requests", () => {
    const result = validateLlmResponse({
      answer: "Não posso devolver carga perigosa.",
      source_document: {
        documentId: "doc-1",
        title: "Política",
      },
      confidence_score: 0.9,
    });

    expect(result).toEqual({
      answer: "Não posso devolver carga perigosa.",
      source_document: {
        documentId: "doc-1",
        title: "Política",
      },
      confidence_score: 0.9,
    });
  });

  it("rejects unknown fields in the LLM response schema", () => {
    const result = LlmResponseSchema.safeParse({
      answer: "ok",
      source_document: {
        documentId: "doc-1",
        title: "Política",
        extra: true,
      },
      confidence_score: 0.9,
      extraField: "ignored",
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("expected schema to reject unknown fields");
    }

    expect(
      result.error.issues.some((issue) => issue.code === "unrecognized_keys"),
    ).toBe(true);
  });
});
