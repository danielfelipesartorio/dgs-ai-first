# Code Review — `src/functions/feedback/handler.ts`

**Data:** 2026-06-29  
**Revisor:** Claude Code (Sonnet 4.6)  
**Critérios aplicados:** TypeScript strict mode · Zod para validação · pino/logger (sem `console.log`) · Sem PII em logs · Imports estáticos no topo · Convenções em `skills/foundation/typescript-conventions.md`

---

## Sumário executivo

O handler possui **dois bloqueadores críticos** que causam falha em runtime antes de qualquer lógica de negócio executar, mais **dois problemas de segurança/conformidade** que expõem dado pessoal. Nenhum dos padrões obrigatórios do projeto (Zod, logger, import estático) foi aplicado.

---

## Achados

### 🔴 CRÍTICO — `require()` dinâmico em módulo ESM

**Linha:** 18  
**Trecho:**
```typescript
const { CosmosClient } = require("@azure/cosmos");
```

`package.json` declara `"type": "module"`, tornando todos os arquivos `.ts` módulos ESM nativos. Em ESM, `require` não existe — esta linha lança `ReferenceError: require is not defined` em runtime, antes de qualquer dado ser persistido.

Além de quebrar a execução, viola a regra do projeto: _"Imports estáticos no topo (nunca `require` dinâmico)"_.

**Correção esperada:** mover para import estático no topo do arquivo:
```typescript
import { CosmosClient } from "@azure/cosmos";
```

---

### 🔴 CRÍTICO — PII (`attendantEmail`) logado em texto plano

**Linha:** 16  
**Trecho:**
```typescript
console.log("Feedback recebido:", JSON.stringify(feedback));
```

`JSON.stringify(feedback)` serializa o objeto inteiro, incluindo `attendantEmail` — e-mail pessoal do atendente, dado protegido pela política do projeto: _"Nunca logar dados pessoais (e-mail, nome)"_.

Mesmo se o `console.log` fosse substituído pelo logger correto, o campo `attendantEmail` **não pode aparecer no payload de log**.

---

### 🔴 CRÍTICO — `console.log` em vez do logger do projeto

**Linha:** 16

O projeto possui `src/shared/logger.ts` com `logger.info / warn / error / debug`. A convenção em `typescript-conventions.md` é explícita:

> _"Sem `console.log` — use o logger do projeto. `console.log`, `console.error` e similares são bloqueados pelo lint."_

`console.log` emite para stdout sem estrutura JSON, sem correlação com `requestId`, e é invisível às ferramentas de observabilidade.

**Correção esperada:**
```typescript
import { logger } from "../../shared/logger.js";
// ...
logger.info({ queryId: feedback.queryId, rating: feedback.rating }, "feedback recebido");
```

---

### 🟠 ALTA — Nenhuma validação de input; `body` tipado como `any`

**Linhas:** 6–14  
**Trecho:**
```typescript
const body = (await request.json()) as any;
const feedback = {
  queryId: body.queryId,
  rating: body.rating,
  // ...
};
```

Dois problemas conjugados:

1. **`as any`** desabilita o type-checker para todo acesso subsequente. A convenção é clara: _"Parâmetros que recebem dados externos devem ser tipados como `unknown` e passados pelo parser Zod antes de qualquer uso. Nunca assuma o tipo sem parse."_

2. **Sem schema Zod:** campos ausentes ou com tipo errado (`rating: "péssimo"`, `queryId: null`) são silenciosamente persistidos no Cosmos sem erro para o cliente. O padrão do projeto está demonstrado em `src/functions/query/validator.ts` e deve ser replicado aqui com um `FeedbackRequestSchema`.

---

### 🟠 ALTA — Sem tratamento de erro; exceptions não capturadas

**Linhas:** 6, 23 (e todo o handler)

O handler não possui `try/catch`. Qualquer falha em:

- `request.json()` com payload malformado → `SyntaxError`
- `container.items.create()` por timeout, quota excedida, credencial inválida → erro do SDK Cosmos

...propagará como exception não tratada. O Azure Functions retornará HTTP 500 sem body controlado. O cliente não recebe indicação do que errou, e o log de erro não terá contexto (nem `queryId`).

Cada ponto de falha externo — parse do body e persistência — deve ter tratamento que retorne respostas HTTP semânticas (`400` para input inválido, `500` para falha de infraestrutura).

---

### 🟡 MÉDIA — `COSMOS_CONNECTION_STRING` pode ser `undefined`

**Linha:** 19  
**Trecho:**
```typescript
const client = new CosmosClient(process.env.COSMOS_CONNECTION_STRING);
```

`process.env.COSMOS_CONNECTION_STRING` é `string | undefined`. Passar `undefined` ao construtor pode resultar em erro na inicialização do SDK ou em tentativa de conexão com string vazia — comportamento silenciosamente incorreto, difícil de diagnosticar.

A variável de ambiente deve ser validada na inicialização do módulo (nível de módulo, não dentro do handler), com falha explícita se ausente.

---

### 🟡 MÉDIA — `CosmosClient` instanciado por requisição (performance)

**Linhas:** 18–22

O `CosmosClient` é criado dentro do corpo do handler, portanto recriado a cada invocação HTTP. O SDK mantém um pool de conexões TCP/TLS interno; recriar o cliente por request descarta esse pool e adiciona latência de handshake em cada chamada.

O padrão correto é instanciar o cliente **uma única vez** no escopo do módulo (singleton), reutilizando-o entre invocações.

---

### 🟢 BAIXA — Interface `Feedback` ausente em `shared/types.ts`

O objeto `feedback` é um contrato de domínio persistido no Cosmos, mas não tem interface declarada em `src/shared/types.ts`. A convenção do projeto determina: _"Interfaces para contratos públicos, `type` para aliases internos"_. Sem interface, o tipo é inferido localmente e não pode ser reutilizado (por exemplo, em testes ou em serviços que leem o container).

---

## Checklist antes do merge

| # | Item | Status |
|---|------|--------|
| 1 | Substituir `require()` por import estático no topo | ❌ |
| 2 | Remover `attendantEmail` (e qualquer outro PII) do payload de log | ❌ |
| 3 | Substituir `console.log` por `logger.info` do projeto | ❌ |
| 4 | Adicionar schema Zod (`FeedbackRequestSchema`) e validar `body: unknown` | ❌ |
| 5 | Adicionar `try/catch` com respostas HTTP semânticas (400, 500) | ❌ |
| 6 | Validar `COSMOS_CONNECTION_STRING` antes de usar | ❌ |
| 7 | Mover `CosmosClient` para escopo de módulo (singleton) | ❌ |
| 8 | Declarar interface `Feedback` em `src/shared/types.ts` | ❌ |

**Recomendação:** não abrir o MR até os itens 1–5 estarem resolvidos. Os itens 6–8 podem ir como follow-up se houver pressão de prazo, mas 6 é fortemente recomendado antes do merge.
