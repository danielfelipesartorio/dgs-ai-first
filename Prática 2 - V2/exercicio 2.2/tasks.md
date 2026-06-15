# Tasks — Query Endpoint

> Derivado de [plan.md](./plan.md). Cada task é atômica e pode ser implementada/revisada de forma independente dentro de seu grupo de dependências.

---

## QE-01 — Definir tipos compartilhados

**Descrição:** Declarar as interfaces TypeScript em `src/shared/types.ts` que serão usadas por todo o endpoint: `QueryRequest`, `QueryResponse`, `ChunkResult` e `SourceDocument`.

**Critérios de aceite:**
- `QueryRequest` contém `question: string` e `attendantId?: string`
- `QueryResponse` contém `answer: string`, `sourceDocuments: SourceDocument[]` e `latencyMs: number`
- `ChunkResult` contém `content: string`, `documentId: string`, `score: number` e `vigencia?: string`
- `SourceDocument` contém `documentId: string` e `title: string`
- Nenhum `any` — todos os campos têm tipo explícito
- Arquivo compila sem erros com `tsc --noEmit`

**Dependências:** nenhuma

**Estimativa:** P

---

## QE-02 — Implementar schema Zod do input/output

**Descrição:** Criar schemas Zod em `src/functions/query/validator.ts` para validar o body do request e a forma do response antes de enviar ao cliente.

**Critérios de aceite:**
- `QueryRequestSchema` rejeita body sem `question` com mensagem descritiva
- `QueryRequestSchema` rejeita `question` vazia ou com mais de 1000 caracteres
- `QueryResponseSchema` valida que `sourceDocuments` é array (podendo ser vazio)
- Funções exportadas: `validateQueryRequest(body: unknown): QueryRequest` e `validateQueryResponse(data: unknown): QueryResponse`
- Erros de validação lançam `ZodError` — não são suprimidos
- Cobertura via QE-10

**Dependências:** QE-01

**Estimativa:** P

---

## QE-03 — Implementar utilitário de retry com exponential backoff

**Descrição:** Criar função utilitária `withRetry<T>(fn, opts)` em `src/shared/errors.ts` (ou arquivo dedicado) para envolver chamadas às APIs Azure com retry automático.

**Critérios de aceite:**
- Aceita `maxAttempts` (padrão: 3) e `baseDelayMs` (padrão: 300)
- Delay entre tentativas segue fórmula `baseDelayMs * 2^(tentativa - 1)` com jitter ±10%
- Faz retry apenas em erros com status HTTP 429 ou 5xx; erros 4xx (exceto 429) são relançados imediatamente
- Loga cada retry em `warn` com número da tentativa e `errorCode`
- Tipado genericamente — não força nenhum tipo de retorno

**Dependências:** nenhuma

**Estimativa:** P

---

## QE-04 — Implementar logger estruturado com pino

**Descrição:** Configurar instância de logger em `src/shared/logger.ts` usando pino, com campos obrigatórios por request.

**Critérios de aceite:**
- Exporta `logger` singleton configurado com `pino`
- Nível de log configurável via variável de ambiente `LOG_LEVEL` (padrão: `info`)
- Em produção (`NODE_ENV=production`) serializa como JSON; em dev usa `pino-pretty` se disponível, senão JSON
- Nenhum `console.log` / `console.error` restante no código do endpoint
- Campos obrigatórios em cada log do handler: `requestId`, `question` (truncada em 100 chars), `durationMs`

**Dependências:** nenhuma

**Estimativa:** P

---

## QE-05 — Implementar serviço de busca vetorial (Azure AI Search)

**Descrição:** Implementar `src/services/search.ts` com duas responsabilidades: gerar embedding da pergunta via Azure OpenAI e buscar os top-5 chunks no Azure AI Search.

**Critérios de aceite:**
- Exporta função `searchChunks(question: string): Promise<ChunkResult[]>`
- Gera embedding chamando Azure OpenAI Embeddings API com modelo configurado em `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`
- Executa busca vetorial no índice `AZURE_SEARCH_INDEX_NAME` retornando exatamente 5 chunks (ou menos se o índice tiver menos)
- Cada `ChunkResult` inclui o campo `vigencia` quando presente nos metadados do índice
- Usa `withRetry` para ambas as chamadas (embedding e search)
- Loga `info` ao término com `chunksFound` e `embeddingLatencyMs`

**Dependências:** QE-01, QE-03, QE-04

**Estimativa:** M

---

## QE-06 — Implementar prompt builder com context budget

**Descrição:** Implementar `src/services/prompt-builder.ts` que monta o prompt final respeitando o context budget definido na ADR-0002 (~4K tokens para system prompt, ~8K para chunks).

**Critérios de aceite:**
- Exporta `buildPrompt(question: string, chunks: ChunkResult[]): string`
- Lê o system prompt de `prompts/system-prompt.md` (leitura em runtime, não em build-time)
- Inclui chunks em ordem decrescente de `score` até atingir 8K tokens (~32K chars); chunks excedentes são descartados
- Prompt final tem estrutura: `[SYSTEM]\n{systemPrompt}\n\n[CONTEXT]\n{chunks}\n\n[QUESTION]\n{question}`
- Quando um chunk tem `vigencia`, inclui `(vigente até: {vigencia})` após o conteúdo do chunk
- Lança `PromptBuildError` se o system prompt não for encontrado

**Dependências:** QE-01

**Estimativa:** M

---

## QE-07 — Implementar serviço de completion (GPT-4o)

**Descrição:** Implementar `src/services/completion.ts` para enviar o prompt montado ao GPT-4o via Azure OpenAI e extrair `answer` + `sourceDocuments` da resposta.

**Critérios de aceite:**
- Exporta `getCompletion(prompt: string, chunks: ChunkResult[]): Promise<{ answer: string; sourceDocuments: SourceDocument[] }>`
- Usa modelo configurado em `AZURE_OPENAI_CHAT_DEPLOYMENT` (padrão: `gpt-4o`)
- `sourceDocuments` é derivado dos `documentId` presentes nos chunks efetivamente incluídos no prompt (não todos os chunks recebidos)
- Usa `withRetry` na chamada ao Azure OpenAI
- Loga `info` ao término com `completionLatencyMs` e `promptTokens`
- Timeout de 30s na chamada HTTP; lança `CompletionTimeoutError` se exceder

**Dependências:** QE-01, QE-03, QE-04

**Estimativa:** M

---

## QE-08 — Implementar response builder

**Descrição:** Implementar `src/functions/query/response-builder.ts` para montar o objeto `QueryResponse` final a partir dos dados de completion e do timestamp de início da request.

**Critérios de aceite:**
- Exporta `buildResponse(answer: string, sourceDocuments: SourceDocument[], startedAt: number): QueryResponse`
- Calcula `latencyMs` como `Date.now() - startedAt`
- `sourceDocuments` deduplica por `documentId` (pode haver repetição de chunks do mesmo documento)
- Retorna objeto validado pelo `QueryResponseSchema` (QE-02) antes de retornar — lança se inválido

**Dependências:** QE-01, QE-02

**Estimativa:** P

---

## QE-09 — Implementar handler principal do endpoint

**Descrição:** Implementar `src/functions/query/handler.ts` como Azure Function HTTP trigger v4 que orquestra todos os serviços e devolve a resposta estruturada.

**Critérios de aceite:**
- Registrado como `POST /api/query` via Azure Functions v4 (`app.http`)
- Fluxo: validar input → buscar chunks → montar prompt → obter completion → construir response → retornar 200
- Erros de validação retornam 400 com `{ error: string }`
- Erros de serviço (Azure) retornam 502 com `{ error: "upstream_error" }` e log `error` com stack trace
- Qualquer erro não mapeado retorna 500 com `{ error: "internal_error" }` — nunca expõe stack ao cliente
- Request ID (gerado no início do handler) incluído no header `X-Request-Id` da response
- Nenhum `console.log`; toda observabilidade via logger (QE-04)

**Dependências:** QE-02, QE-05, QE-06, QE-07, QE-08

**Estimativa:** M

---

## QE-10 — Testes unitários do validator

**Descrição:** Escrever testes unitários para `validator.ts` cobrindo happy path e casos de erro de validação.

**Critérios de aceite:**
- Cobre: `question` ausente, `question` vazia, `question` > 1000 chars, request válido mínimo, request válido completo
- Testa que `validateQueryRequest` lança `ZodError` (não retorna `null`)
- Usa fixtures de `tests/fixtures/queries.ts`
- Todos os testes passam com `vitest run` sem mocks externos

**Dependências:** QE-02

**Estimativa:** P

---

## QE-11 — Testes unitários do prompt builder

**Descrição:** Escrever testes unitários para `prompt-builder.ts` com foco na lógica de context budget e ordenação dos chunks.

**Critérios de aceite:**
- Cobre: prompt com 0 chunks, prompt com chunks dentro do budget, prompt onde chunks excedem 8K tokens (deve truncar descartando os de menor score)
- Cobre: chunk com `vigencia` incluído no texto do prompt na posição correta
- Cobre: system prompt ausente lança `PromptBuildError`
- Usa fixtures de `tests/fixtures/chunks.ts`
- Não faz I/O real — mock do `fs.readFile` para o system prompt

**Dependências:** QE-06

**Estimativa:** M

---

## QE-12 — Testes unitários do response builder

**Descrição:** Escrever testes unitários para `response-builder.ts` cobrindo deduplicação e cálculo de latência.

**Critérios de aceite:**
- Cobre: `sourceDocuments` com documentos duplicados → resultado deduplica por `documentId`
- Cobre: `latencyMs` é positivo e razoável (< 60000ms no teste)
- Cobre: resposta inválida (ex: `answer` nulo) lança erro de validação
- Usa fixtures de `tests/fixtures/expected-responses.ts`

**Dependências:** QE-08

**Estimativa:** P

---

## QE-13 — Teste de integração do handler

**Descrição:** Escrever teste de integração para `handler.ts` que exercita o fluxo completo com os serviços Azure mockados.

**Critérios de aceite:**
- Cobre: POST com body válido retorna 200 com `answer` e `sourceDocuments`
- Cobre: POST sem `question` retorna 400
- Cobre: falha no serviço de search (mock lança 503) retorna 502
- Cobre: header `X-Request-Id` presente em todas as respostas
- Mocks via `vi.mock` para `search.ts` e `completion.ts` — nenhuma chamada real a Azure
- Usa fixtures de `tests/fixtures/queries.ts` e `tests/fixtures/expected-responses.ts`
- Executa em < 2s no CI

**Dependências:** QE-09

**Estimativa:** M
