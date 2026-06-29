import { app, HttpRequest, HttpResponseInit } from "@azure/functions";
import { CosmosClient } from "@azure/cosmos";
import { ZodError } from "zod";
import { logger } from "../../shared/logger.js";
import { validateFeedbackRequest } from "./validator.js";

const connectionString = process.env.COSMOS_CONNECTION_STRING;
if (!connectionString) {
  throw new Error("COSMOS_CONNECTION_STRING não configurada");
}

const container = new CosmosClient(connectionString)
  .database("novatech")
  .container("feedbacks");

export async function feedbackHandler(
  request: HttpRequest,
): Promise<HttpResponseInit> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return { status: 400, body: "Payload JSON inválido" };
  }

  let feedback;
  try {
    feedback = validateFeedbackRequest(body);
  } catch (err) {
    if (err instanceof ZodError) {
      return { status: 400, body: JSON.stringify({ errors: err.errors }) };
    }
    throw err;
  }

  const record = { ...feedback, timestamp: new Date().toISOString() };

  try {
    await container.items.create(record);
  } catch (err) {
    logger.error({ err }, "falha ao persistir feedback");
    return { status: 500, body: "Erro interno" };
  }

  logger.info({ queryId: record.queryId, rating: record.rating }, "feedback recebido");

  return { status: 200, body: "OK" };
}

app.http("feedback", {
  methods: ["POST"],
  handler: feedbackHandler,
});
