# Skill Tree — NovaTech Assistant

Hierarquia Foundation → Domain → Artifact.  
Cada skill é um arquivo `.md` com metadados YAML e (futuramente) o conteúdo de orientação ao agente.

---

## Foundation
Convenções de linguagem e infraestrutura que valem para qualquer arquivo do projeto.

| Skill | Frequência | Quem cria | Quem consome |
|---|---|---|---|
| [typescript-conventions](foundation/typescript-conventions.md) | muito-alta | Tech Lead | Tech Lead, Dev |
| [project-structure](foundation/project-structure.md) | muito-alta | Tech Lead | Tech Lead, Dev, QA, Product Specialist, Delivery Manager |
| [error-handling](foundation/error-handling.md) | alta | Tech Lead | Tech Lead, Dev, QA |
| [zod-validation](foundation/zod-validation.md) | alta | Tech Lead | Tech Lead, Dev |
| [logging](foundation/logging.md) | alta | Tech Lead | Tech Lead, Dev, QA |

---

## Domain
Padrões específicos de cada bounded context do sistema.

| Skill | Frequência | Quem cria | Quem consome |
|---|---|---|---|
| [testing-patterns](domain/testing-patterns.md) | alta | QA | QA, Dev |
| [azure-functions-endpoint](domain/azure-functions-endpoint.md) | média | Tech Lead | Tech Lead, Dev |
| [react-components](domain/react-components.md) | média | Tech Lead | Tech Lead, Dev |
| [completion-service](domain/completion-service.md) | média | Tech Lead | Tech Lead, Dev, Product Specialist |
| [azure-ai-search-integration](domain/azure-ai-search-integration.md) | baixa-média | Tech Lead | Tech Lead, Dev |
| [teams-bot](domain/teams-bot.md) | baixa-média | Tech Lead | Tech Lead, Dev |
| [rag-pipeline](domain/rag-pipeline.md) | baixa | Tech Lead | Tech Lead, Dev |

---

## Artifact
Receitas passo-a-passo para criação de artefatos recorrentes.  
Cada artifact lista as skills de Foundation e Domain que o agente deve carregar antes de executar.

| Skill | Frequência | Quem cria | Quem consome | Depende de |
|---|---|---|---|---|
| [create-unit-test](artifact/create-unit-test.md) | alta | QA | QA, Dev | typescript-conventions, testing-patterns |
| [create-react-card](artifact/create-react-card.md) | média | Tech Lead | Dev | typescript-conventions, react-components |
| [create-integration-test](artifact/create-integration-test.md) | média | QA | QA | typescript-conventions, error-handling, testing-patterns, azure-functions-endpoint |
| [create-teams-card](artifact/create-teams-card.md) | baixa-média | Tech Lead | Dev | typescript-conventions, teams-bot |
| [create-rag-endpoint](artifact/create-rag-endpoint.md) | baixa | Tech Lead | Dev | typescript-conventions, zod-validation, error-handling, azure-functions-endpoint, azure-ai-search-integration, completion-service |
| [create-pipeline-stage](artifact/create-pipeline-stage.md) | baixa | Tech Lead | Dev | typescript-conventions, error-handling, logging, rag-pipeline |
