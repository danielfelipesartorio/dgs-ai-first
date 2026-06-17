---
nome: TypeScript Conventions
descricao: >
  Ativado quando o agente precisa gerar ou revisar qualquer arquivo .ts do projeto:
  "cria interface para X", "qual é o padrão de tipos aqui", "adiciona tipo para Y",
  "converte para TypeScript idiomático".
quem_cria:
  papel: Tech Lead
quem_consome:
  papeis: [Tech Lead, Dev]
  agentes: [claude-code, copilot]
frequencia: muito-alta  # lida antes de gerar qualquer artefato de código
---

# TypeScript Conventions

## Contexto

O projeto roda como **ES Modules nativos** (`"type": "module"` em `package.json`) com TypeScript 5.5 em modo estrito (`"strict": true`). O target é ES2022; `moduleResolution` é `Bundler`. Isso tem consequências diretas em como imports são escritos e em quais constructs são seguros de usar.

Todo arquivo gerado deve compilar sem erros em `npm run build` e passar no lint em `npm run lint`. O agente não deve gerar código que exija `// @ts-ignore` ou `as any` para compilar.

---

## Regras prescritivas

### 1. Extensão `.js` em todos os imports locais

O TypeScript com `moduleResolution: Bundler` e output ESM exige que imports de arquivos locais referenciem a extensão `.js` — mesmo que o arquivo-fonte seja `.ts`.

### 2. `import type` para importações somente de tipo

Quando o símbolo importado é usado apenas como anotação de tipo (não como valor em runtime), use `import type`. Isso elimina o import do bundle e evita dependências circulares acidentais.

### 3. Interfaces para contratos públicos, `type` para aliases internos

Use `interface` para tipos que representam contratos do módulo (request, response, entidades de domínio). Use `type` apenas para unions, intersections ou aliases simples de tipos primitivos.

### 4. Nunca use prefixo `I` em interfaces

O projeto não segue a convenção húngara. `QueryRequest`, não `IQueryRequest`.

### 5. Schemas Zod acompanham a interface correspondente no mesmo módulo de validação

Cada interface pública que cruza um boundary de entrada (HTTP body, resposta de serviço externo) deve ter um schema Zod com sufixo `Schema`. O schema é a fonte da validação em runtime; a interface TypeScript é derivada ou paralela a ele.

### 6. Named exports em todos os módulos

Nenhum arquivo usa `export default`. Isso torna o refactor de nomes seguro e o tree-shaking previsível.

### 7. Funções assíncronas com `async function`, não arrow functions no topo do módulo

Funções exportadas de nível de módulo usam a sintaxe `async function nome()`. Arrow functions assíncronas são aceitas apenas como callbacks ou funções inline.

### 8. `unknown` em vez de `any` em boundaries de entrada

Parâmetros que recebem dados externos (body de request, resposta de API) devem ser tipados como `unknown` e passados pelo parser Zod antes de qualquer uso. Nunca assuma o tipo sem parse.

### 9. Campos opcionais com `?:`, nunca com `| undefined` explícito

Use `attendantId?: string`, não `attendantId: string | undefined`. A semântica é a mesma, mas `?:` é mais legível e consistente com o restante do código.

### 10. Sem `console.log` — use o logger do projeto

O projeto usa `pino` via `src/shared/logger.ts`. Todo log estruturado passa por ele. `console.log`, `console.error` e similares são bloqueados pelo lint.

---

## Exemplos concretos

### Imports

```typescript
// ✅ DO — extensão .js, import type para tipos
import type { QueryRequest, QueryResponse } from "../../shared/types.js";
import { validateQueryRequest } from "./validator.js";

// ❌ DON'T — sem extensão ou com .ts
import type { QueryRequest } from "../../shared/types";
import { validateQueryRequest } from "./validator.ts";
```

### Interfaces e schemas

```typescript
// ✅ DO — interface no types.ts, schema Zod no validator.ts do módulo
// src/shared/types.ts
export interface QueryRequest {
  question: string;
  attendantId?: string;
}

// src/functions/query/validator.ts
import { z } from "zod";
import type { QueryRequest } from "../../shared/types.js";

export const QueryRequestSchema = z.object({
  question: z.string().min(1).max(1000),
  attendantId: z.string().optional(),
});

export function validateQueryRequest(body: unknown): QueryRequest {
  return QueryRequestSchema.parse(body);
}

// ❌ DON'T — tipar o body direto como QueryRequest sem parsear
export function handleQuery(body: QueryRequest) { ... }
```

### Funções exportadas

```typescript
// ✅ DO — named export, async function, unknown no boundary
export async function queryHandler(body: unknown): Promise<QueryResponse> {
  const request = validateQueryRequest(body);
  // ...
}

// ❌ DON'T — default export, arrow function no topo, any
export default async (body: any) => { ... }
```

### Campos opcionais

```typescript
// ✅ DO
export interface SourceDocument {
  documentId: string;
  title: string;
  vigencia?: string;
}

// ❌ DON'T
export interface SourceDocument {
  documentId: string;
  title: string;
  vigencia: string | undefined;
}
```

### Logging

```typescript
// ✅ DO
import { logger } from "../../shared/logger.js";
logger.info({ requestId, question }, "query recebida");

// ❌ DON'T
console.log("query recebida", requestId, question);
```

---

## Anti-padrões

| Anti-padrão | Por que é problemático | Alternativa |
|---|---|---|
| `as any` ou `// @ts-ignore` | Desliga a verificação de tipos e mascara bugs reais | Tipar corretamente ou usar `unknown` + narrowing |
| Import sem extensão `.js` | Falha em runtime em ambiente ESM nativo | Sempre incluir `.js` |
| `export default` | Dificulta refactor e autocomplete de IDEs | Named exports |
| Interface prefixada com `I` | Inconsistente com o restante da base e com convenções modernas de TS | `QueryRequest`, não `IQueryRequest` |
| Tipo duplicado entre interface e Zod schema | Divergência silenciosa entre validação runtime e tipagem estática | Usar `z.infer<typeof Schema>` ou manter os dois em sincronia explícita no mesmo arquivo |
| `console.log` | Não aparece em logs estruturados, sem correlação com `requestId` | `logger.info/warn/error` do `src/shared/logger.ts` |
| Arrow function assíncrona exportada no topo | Dificulta stack traces e naming em profiling | `export async function nome()` |
