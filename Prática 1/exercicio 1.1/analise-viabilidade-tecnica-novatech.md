# Análise de Viabilidade Técnica — Assistente de Atendimento NovaTech

> **Objetivo:** Avaliar a viabilidade técnica de implementar o assistente de atendimento descrito no documento de contexto NovaTech, identificando riscos, requisitos e recomendações de arquitetura.

---

## 1. Desafios de Ingestão por Tipo de Fonte no Pipeline de RAG

O assistente NovaTech depende de um pipeline de RAG (Retrieval-Augmented Generation) para recuperar trechos relevantes da documentação interna antes de gerar cada resposta. A qualidade desse pipeline é diretamente limitada pela qualidade da ingestão — ou seja, como cada tipo de documento é processado e indexado. Os quatro tipos de fonte identificados apresentam desafios distintos.

---

### 1.1 PDFs com Tabelas

| Dimensão | Detalhe |
|----------|---------|
| **Fonte no projeto** | POL-001, PROC-042/v2, SLA-2024 — todos contêm tabelas de SLA, multiplicadores regionais, fatores de peso e custos |
| **Desafio no pipeline** | Parsers de PDF tradicionais linearizam as células em sequência de texto, quebrando a relação linha × coluna. Uma tabela como a de multiplicadores regionais vira texto corrido (`Sul 1.3 Sudeste 1.1 Centro-Oeste 1.4 ...`) sem estrutura legível por embeddings |
| **Impacto na qualidade** | O modelo pode associar um multiplicador à região errada, calcular fretes incorretos ou não identificar que se trata de uma tabela de referência cruzada. Para o SLA-2024, isso pode significar aplicar o SLA de Standard a um cliente Gold |
| **Estratégia de tratamento** | Usar extrator especializado em tabelas (ex.: Azure Document Intelligence, pdfplumber + heurísticas, ou Camelot). Converter cada tabela para Markdown estruturado ou JSON antes de indexar. Indexar tabelas como chunks separados com metadados explícitos (`tipo: tabela`, `documento: SLA-2024`, `seção: 4.3`) para aumentar a precisão do retrieval |

---

### 1.2 PDFs Escaneados

| Dimensão | Detalhe |
|----------|---------|
| **Fonte no projeto** | Documentos físicos digitalizados (possível para versões antigas do PROC-042 v1 ou registros de contrato) |
| **Desafio no pipeline** | O PDF é uma imagem — não há camada de texto extraível. Parsers padrão retornam conteúdo vazio ou metadados irrelevantes. Mesmo com OCR, qualidade depende da resolução do scan, inclinação da página e presença de marcações manuais |
| **Impacto na qualidade** | Sem OCR: documento completamente ausente da base de conhecimento — o assistente responde que não encontrou informação, mesmo quando ela existe. Com OCR de baixa qualidade: valores numéricos podem ser lidos incorretamente (ex.: `1.5` → `1,5` ou `15`), gerando respostas erradas sobre prazos e multiplicadores |
| **Estratégia de tratamento** | Pré-processar imagens (deskew, binarização, upscaling) antes do OCR. Usar OCR com score de confiança (ex.: Azure Document Intelligence retorna confiança por palavra). Chunks com confiança abaixo de um limiar (ex.: < 85%) devem ser sinalizados como `baixa_confiança: true` nos metadados e não usados como fonte primária sem revisão humana |

---

### 1.3 Wiki com Links

| Dimensão | Detalhe |
|----------|---------|
| **Fonte no projeto** | FAQ-Atendimento hospedado no SharePoint — documento informal com links internos entre seções e para outros documentos |
| **Desafio no pipeline** | O conteúdo real de uma resposta pode estar em uma página linkada, não na página indexada. Um chunk pode retornar apenas `"ver item 38 — carga danificada"` sem o conteúdo desse item. Além disso, links podem apontar para documentos fora da base autorizada, criando risco de o modelo misturar fontes |
| **Impacto na qualidade** | O retrieval retorna fragmentos incompletos que não respondem à pergunta. O modelo pode tentar completar a lacuna com conhecimento geral — violando o guardrail G2. Para o FAQ (já marcado como não validado pelo Compliance), links para conteúdo externo aumentam o risco de contaminação com informações não autorizadas |
| **Estratégia de tratamento** | Crawler recursivo que segue links internos na ingestão, com profundidade máxima configurável e lista de domínios permitidos. Resolver referências cruzadas no momento da indexação: substituir `"ver item 38"` pelo conteúdo real do item 38 no mesmo chunk. Marcar todos os chunks originados do FAQ com metadado `autoridade: baixa` para que o sistema de retrieval os trate como complementares, nunca como fonte primária (alinhado com a hierarquia de fontes da seção 3 do contexto) |

---

### 1.4 Planilhas com Fórmulas

| Dimensão | Detalhe |
|----------|---------|
| **Fonte no projeto** | Tabelas de frete (`\\novatech-fs\comercial\tabelas\`) referenciadas na seção de escalação — provavelmente planilhas Excel com cálculos de tarifas |
| **Desafio no pipeline** | Células com fórmulas retornam a expressão (`=B3*C3*1.15`), não o valor calculado. A estrutura 2D da planilha (cabeçalhos de linha e coluna como contexto implícito) se perde ao extrair texto linearizado. Planilhas com múltiplas abas aumentam a ambiguidade sobre qual aba contém a informação relevante |
| **Impacto na qualidade** | O modelo recebe strings de fórmula que não pode avaliar, levando a respostas do tipo `"o frete é =B3*C3*1.15"` — literalmente inútil. Sem os cabeçalhos como contexto, um valor isolado (`1.4`) não tem significado no chunk recuperado |
| **Estratégia de tratamento** | Extrair valores calculados (não fórmulas) no momento da ingestão — usar uma engine que avalie as fórmulas antes de exportar (ex.: openpyxl com avaliação, ou exportação via Excel/LibreOffice para CSV). Preservar cabeçalhos de linha e coluna em cada chunk gerado. Nomear abas e intervalos significativos com metadados (`aba: multiplicadores_regionais`, `intervalo: B2:C7`). Para tabelas de tarifas que mudam periodicamente, implementar re-indexação automática ao detectar alteração no arquivo |

---

### Síntese dos Riscos por Tipo de Fonte

| Tipo | Risco Principal | Criticidade para o Projeto |
|------|----------------|---------------------------|
| PDF com tabelas | Associação incorreta de valor × categoria | **Alta** — afeta cálculos de frete e SLA diretamente |
| PDF escaneado | Conteúdo ausente ou com valores corrompidos | **Média** — depende de quantos documentos são escaneados |
| Wiki com links | Fragmentos incompletos + contaminação de fontes não autorizadas | **Alta** — FAQ é fonte de risco por ausência de controle de versão |
| Planilha com fórmulas | Fórmulas brutas sem valor calculado + contexto sem cabeçalho | **Média-Alta** — tabelas de frete são consultadas com frequência |

---

## 2. Estimativa do Tamanho da Base de Conhecimento em Tokens

### 2.1 Premissas de Cálculo

| Parâmetro | Valor adotado | Justificativa |
|-----------|--------------|---------------|
| Palavras por página de PDF | 250 palavras | Estimativa conservadora para documentos corporativos com tabelas, cabeçalhos e espaçamento |
| Palavras por página de wiki | 1.500 palavras | Fornecido pelo enunciado |
| Palavras por planilha (serializada) | 3.000 palavras | Estimativa para planilha com ~100 linhas × 10 colunas, incluindo cabeçalhos e valores numéricos convertidos em texto |
| Regra de conversão | tokens = palavras ÷ 0,75 | Equivale a 1 token ≈ 0,75 palavras (regra prática padrão) |

> **Nota:** Para texto em português, a relação pode ser ligeiramente menos favorável que em inglês (palavras mais longas, acentos), mas o exercício adota 0,75 como padrão.

> ⚠️ **Revisão crítica — premissas otimistas demais:**
> - **10 páginas por PDF** é subestimado para documentos corporativos legais e contratuais, que frequentemente atingem 30–80 páginas. Se apenas 20% dos 800 PDFs tiverem 30 páginas (em vez de 10), o total da base cresce ~50%. O cálculo deveria apresentar um cenário pessimista com 20 pág/PDF.
> - **Português tokeniza ~20–30% menos eficientemente que inglês** (palavras com acento, sufixos longos, contrações). Adotar 0,75 como padrão subestima o número real de tokens em ~15–25%. O valor correto para português é próximo de 0,60–0,65 palavras por token.

---

### 2.2 Cálculo por Tipo de Fonte

**PDFs**
```
800 documentos × 10 páginas × 250 palavras/página = 2.000.000 palavras
2.000.000 ÷ 0,75 = ~2.666.667 tokens ≈ 2,7M tokens
```

**Wiki**
```
400 páginas × 1.500 palavras/página = 600.000 palavras
600.000 ÷ 0,75 = 800.000 tokens ≈ 0,8M tokens
```

**Planilhas**
```
50 planilhas × 3.000 palavras/planilha = 150.000 palavras
150.000 ÷ 0,75 = 200.000 tokens ≈ 0,2M tokens
```

---

### 2.3 Totais Consolidados

| Fonte | Palavras estimadas | Tokens estimados | % do total |
|-------|--------------------|-----------------|-----------|
| PDFs (800 docs × 10 pág.) | 2.000.000 | **2.666.667** | 72% |
| Wiki (400 páginas) | 600.000 | **800.000** | 22% |
| Planilhas (50 arquivos) | 150.000 | **200.000** | 5% |
| **Total** | **2.750.000** | **~3.666.667** | 100% |

**Base estimada: ~3,7 milhões de tokens**

---

### 2.4 Implicações Técnicas

**RAG é obrigatório — contexto total é inviável**

A janela de contexto dos modelos atuais (tipicamente 128k–200k tokens) comporta no máximo **5% da base total**. Passar toda a documentação em cada chamada é tecnicamente impossível e economicamente inviável. O pipeline de RAG não é uma opção de design: é um requisito arquitetural.

**Volume de chunks e armazenamento vetorial**

Adotando chunks de 512 tokens com 10% de sobreposição (~51 tokens), a fragmentação resulta em:

```
3.666.667 tokens ÷ 461 tokens efetivos por chunk ≈ 7.954 chunks
```

Um índice vetorial com ~8.000 chunks em embeddings de 1.536 dimensões (text-embedding-ada-002) ocupa aproximadamente **47 MB** em float32 — volume desprezível para armazenamento, e altamente compatível com Azure AI Search, que a NovaTech já possui via Microsoft 365 E3 + Azure AI Services.

**Custo de indexação inicial (estimativa)**

Usando o modelo `text-embedding-ada-002` (Azure OpenAI):
```
3.666.667 tokens ÷ 1.000 × $0,0001 ≈ $0,37 (indexação única)
```

Re-indexações incrementais por alteração de documento são economicamente irrelevantes — o que torna a manutenção da base de conhecimento atualizada um problema operacional, não financeiro.

> ⚠️ **Revisão crítica — custo subdimensionado:**
> - **O custo de $0,37 é enganoso**: representa apenas a indexação inicial, que ocorre uma única vez. O custo dominante do sistema é a **inferência de queries** (GPT-4o). Com 45 atendentes fazendo, estimativamente, 20 queries/dia cada, e 13.000 tokens por query (input + output):
>   ```
>   45 × 20 × 13.000 tokens ÷ 1M × $5 (GPT-4o input) ≈ $58,50/dia ≈ $1.755/mês
>   ```
>   Esse número é **~4.750× maior** que o custo de indexação e deve constar da análise de viabilidade econômica.
> - **"Re-indexações economicamente irrelevantes"** está errado em volume real. 800 documentos com ciclo de atualização anual geram ~67 re-indexações/mês — ainda barato em termos de embedding ($0,0004/re-index médio), mas o processo de validação e aprovação de cada documento atualizado é o custo real, e esse é **operacional com peso significativo**.
> - O estimate de **47 MB para o índice vetorial** omite a infraestrutura ao redor: metadados, índices BM25, tabelas de IDF para busca híbrida e overhead do Azure AI Search. O footprint real é tipicamente 3–5× maior.

**Alerta: sobrecarga de metadados**

O volume real de tokens indexados será **10–20% maior** do que a estimativa de conteúdo puro, pois cada chunk carregará metadados estruturados (documento de origem, seção, data de vigência, autoridade, tipo de fonte). Esse overhead é intencional — é ele que permite aplicar a hierarquia de fontes da seção 3 do contexto — mas deve ser considerado no dimensionamento do índice.

---

## 3. Orçamento de Contexto por Query

### 3.1 Decomposição da Janela de 128K Tokens

| Componente | Tokens | Observação |
|-----------|--------|-----------|
| Janela total (GPT-4o) | 128.000 | Limite do modelo |
| System prompt + instruções | −2.000 | Guardrails, hierarquia de fontes, padrão de resposta |
| Pergunta do atendente | −150 | Estimativa conservadora para queries em linguagem natural |
| Reserva para resposta gerada | −1.000 | Suficiente para resposta estruturada com citação de fonte |
| **Disponível para chunks RAG** | **~124.850** | **Espaço útil de contexto por query** |

> ⚠️ **Revisão crítica — componentes subestimados:**
> - **System prompt de 2.000 tokens é otimista.** Guardrails detalhados (G1–G4), hierarquia de fontes com exemplos, instruções de formatação de resposta, contexto do cliente injetado dinamicamente (`tier`, `região`, `data_chamado`) e exemplos few-shot facilmente chegam a **4.000–6.000 tokens**. Isso reduz o espaço útil real para RAG.
> - **Histórico de conversa ausente.** Se o assistente suportar diálogo multi-turno (o atendente faz pergunta de acompanhamento), cada turno anterior consome contexto. Um diálogo de 3 turnos pode consumir 1.500–3.000 tokens adicionais antes mesmo do RAG.
> - A análise não define um **requisito de latência**. O pipeline metadados → embedding → busca vetorial → re-rank → GPT-4o tem latência acumulada de 2–5 segundos. Sem SLA de tempo de resposta definido, não é possível avaliar se a arquitetura de 3 etapas é aceitável para os 45 atendentes em tempo real.

**Chunks de 500 tokens que cabem por query:**
```
124.850 ÷ 500 ≈ 249 chunks
```

---

### 3.2 O Problema Real: Espaço ≠ Qualidade

Tecnicamente cabem **249 chunks** por query. Na prática, enviar 249 chunks ao modelo é uma estratégia ruim por três motivos:

1. **Custo**: GPT-4o cobra por token de entrada. Enviar 124K tokens de contexto quando a resposta depende de 2–3 chunks representa desperdício de ~98% do orçamento.

2. **Degradação por ruído ("lost in the middle")**: Modelos de linguagem têm desempenho reduzido quando o contexto contém muita informação irrelevante. Chunks não relacionados à pergunta aumentam a probabilidade de o modelo misturar informações de documentos distintos.

3. **Latência**: Janelas maiores aumentam o tempo de processamento (prefill), impactando a experiência dos 45 atendentes que usam o sistema em tempo real.

**Faixa recomendada para o assistente NovaTech: 10–20 chunks por query** (~5.000–10.000 tokens de contexto RAG), utilizando apenas ~4–8% da janela disponível.

---

### 3.3 Implicações para a Estratégia de Chunking

O orçamento de contexto impõe restrições diretas sobre como os documentos devem ser fragmentados:

**Chunks de 500 tokens são adequados, com uma exceção obrigatória: tabelas**

Tabelas devem ser mantidas como chunks atômicos, mesmo que ultrapassem 500 tokens. Fragmentar uma tabela no meio — como a tabela de multiplicadores regionais ou a tabela de SLA por tier — produz chunks sem sentido semântico e retrieval que retorna metade da informação necessária.

| Tipo de conteúdo | Tamanho de chunk recomendado |
|-----------------|------------------------------|
| Texto corrido (políticas, procedimentos) | 400–500 tokens com 10% de sobreposição |
| Tabelas (SLA, multiplicadores, fatores de peso) | Chunk único por tabela, sem limite fixo |
| Listas de regras (guardrails, escalações) | 300–400 tokens — listas longas devem ser divididas por tópico, não por tamanho |
| FAQ (wiki) | 300 tokens — conteúdo informal; chunks menores reduzem o risco de misturar itens não relacionados |

**Sobreposição (overlap) é crítica para regras com condicionais**

Regras como "chamados abertos antes de 01/12/2023 → usar v1; a partir de 01/12/2023 → usar v2" podem ser cortadas exatamente no ponto condicional se não houver overlap. Um overlap de 50–75 tokens garante que a frase condicional apareça em ambos os chunks adjacentes.

---

### 3.4 Implicações para a Estratégia de Retrieval

Com 249 slots disponíveis mas apenas 10–20 desejáveis, o pipeline de retrieval precisa ser preciso, não apenas abrangente:

**Etapa 1 — Pré-filtragem por metadados (antes da busca vetorial)**

Os campos de contexto dinâmico definidos na seção 10 do documento de contexto (`tier_cliente`, `data_abertura_chamado`, `região_destino`) devem ser usados como filtros antes da busca por similaridade. Isso reduz o espaço de busca de ~8.000 para dezenas de chunks candidatos:

- Query sobre frete especial + data de abertura ≥ 01/12/2023 → filtrar por `documento: PROC-042-v2`
- Query sobre SLA → filtrar por `documento: SLA-2024`
- Query sobre devolução → filtrar por `documento: POL-001`

**Etapa 2 — Busca vetorial (top-k candidatos)**

Após a pré-filtragem, buscar os top-50 chunks por similaridade de cosseno. Este número é deliberadamente maior que o necessário para garantir recall.

**Etapa 3 — Re-ranking (redução para 10–20 chunks finais)**

Aplicar um re-ranker (cross-encoder) ou filtro por relevância léxica (BM25 híbrido) para reduzir de 50 para 10–20 chunks. Apenas estes são enviados ao GPT-4o.

**Caso especial: documentos em conflito (PROC-042 v1 × v2)**

Quando a query envolver frete especial sem data de abertura informada, o retrieval deve obrigatoriamente retornar chunks de **ambas as versões** com seus respectivos metadados de vigência. O modelo então aplica a regra de transição (seção 6 do contexto) para determinar qual versão usar — em conformidade com o guardrail G4 (sinalizar conflito entre fontes).

---

### 3.5 Síntese: Orçamento de Contexto × Decisões Arquiteturais

| Decisão | Valor escolhido | Motivo |
|---------|----------------|--------|
| Chunks enviados por query | 10–20 | Equilíbrio entre custo, latência e qualidade |
| Tokens de contexto RAG por query | ~5.000–10.000 | ~4–8% da janela; suficiente para o domínio delimitado da NovaTech |
| Utilização real da janela | ~10–12% | System prompt (2K) + query (150) + RAG (10K) + resposta (1K) ≈ 13.150 tokens |
| Estratégia de seleção | Metadados → vetor → re-rank | Precisão > recall neste domínio (erros de valor são piores que silêncio) |

---

## 4. Estratégia de Chunking Recomendada

### 4.1 Perfil de Perguntas dos Atendentes

Antes de definir como fragmentar os documentos, é necessário entender o que os atendentes vão perguntar. As queries do assistente NovaTech se distribuem em quatro tipos predominantes, cada um com exigências diferentes sobre os chunks recuperados:

| Tipo de query | Exemplo real | O que o chunk precisa conter |
|--------------|-------------|------------------------------|
| **Lookup pontual** (~50% das queries) | "Qual o prazo de devolução para carga padrão?" | Uma regra específica, isolada, sem ruído ao redor |
| **Cálculo com tabela** (~25%) | "Qual o frete para 1.500 kg no Nordeste?" | Fórmula + tabela de fatores + tabela de multiplicadores juntos |
| **Procedimento passo a passo** (~15%) | "Como abro um chamado de devolução?" | Lista numerada completa, sem cortes entre etapas |
| **Detecção de gap ou conflito** (~10%) | "Existe SLA Platinum?" | Chunk com afirmação negativa explícita + orientação de escalação |

A predominância de **lookups pontuais e cálculos** define a estratégia: o sistema precisa de chunks pequenos e precisos, não de grandes blocos de contexto.

> ⚠️ **Revisão crítica — distribuição sem evidência empírica:**
> Os percentuais (50%/25%/15%/10%) são assumidos sem nenhuma fonte de dados. Sem análise de logs de atendimento reais ou levantamento com os atendentes, esses números são ficção estruturada. Uma distribuição errada invalida as prioridades de chunking que se seguem. **Recomendação:** coletar pelo menos 50–100 queries reais de atendentes antes de finalizar a estratégia de fragmentação.

---

### 4.2 O Problema do *Lost in the Middle*

Pesquisas sobre LLMs (Liu et al., 2023) demonstram que modelos de linguagem recuperam informações com muito mais precisão quando elas estão no **início ou no final** do contexto fornecido. Informações posicionadas no meio de um contexto longo são sistematicamente subutilizadas — o modelo "esquece" o que está no meio.

Para o assistente NovaTech, isso tem consequências diretas:

- Se 20 chunks são enviados e o chunk com o multiplicador regional correto está na posição 10, o modelo pode responder com o multiplicador errado ou omiti-lo.
- Se a tabela de SLA está no meio de um bloco de texto sobre procedimentos de devolução, o modelo pode misturar prazos de documentos diferentes.
- O guardrail G1 (citar fonte) fica comprometido quando o modelo não "vê" claramente qual chunk originou qual informação.

**A mitigação mais eficaz não é reordenar os chunks — é enviar menos chunks, mais relevantes.** Um contexto de 5 chunks altamente precisos performa melhor do que 20 chunks com ruído.

---

### 4.3 Recomendação de Chunking por Documento

A estratégia não é uniforme: cada tipo de conteúdo na base NovaTech exige um tratamento específico.

**POL-001 — Política de Devolução**

Fragmentar em 3 chunks temáticos, não por tamanho:

| Chunk | Conteúdo | Tamanho estimado |
|-------|---------|-----------------|
| POL-001-A | Prazo geral (7 dias úteis) + categorias não elegíveis | ~250 tokens |
| POL-001-B | Tabela de custos (3 casos: defeito / desistência / após prazo) | ~200 tokens |
| POL-001-C | Procedimento de abertura (5 etapas numeradas) | ~300 tokens |

Manter as etapas do procedimento juntas é obrigatório — split no meio de uma lista numerada produz um chunk que começa em "3." sem contexto, inútil para lookup pontual.

**PROC-042-v2 — Frete Especial**

Fórmula e tabelas são **atômicas** — nunca separar:

| Chunk | Conteúdo | Regra |
|-------|---------|-------|
| PROC-042v2-A | Fórmula base + tabela de fatores de peso | Chunk único; tabela não pode ser separada da fórmula |
| PROC-042v2-B | Tabela de multiplicadores regionais | Chunk único; todas as regiões juntas |
| PROC-042v2-C | Descontos de volume + regra de aprovação para cargas > 5.000 kg | ~300 tokens |

Metadado obrigatório em todos: `vigência_inicio: 2023-12-01` para que o filtro por data de chamado funcione corretamente.

**SLA-2024 — Tabela Contratual**

| Chunk | Conteúdo | Regra |
|-------|---------|-------|
| SLA-2024-A | Tabela completa de SLA (todos os tiers e métricas) | Chunk único — separar Gold de Standard cria risco de lookup no tier errado |
| SLA-2024-B | Critérios de classificação por tier (Gold/Silver/Standard) | ~200 tokens |
| SLA-2024-C | Critérios de incidente crítico + regra do relógio | ~250 tokens |

**FAQ-Atendimento**

| Regra | Detalhe |
|-------|---------|
| Chunk por item | Cada item do FAQ vira um chunk independente (~200–300 tokens) |
| Sem mesclagem | Jamais combinar um item do FAQ com conteúdo normativo no mesmo chunk |
| Metadado de autoridade | `autoridade: baixa`, `validado_compliance: false` em todos os chunks |

---

### 4.4 Padrão *Small-to-Big* para Queries Calculadas

Para queries de cálculo de frete (que exigem fórmula + dois conjuntos de tabelas), aplicar o padrão **small-to-big retrieval**:

1. O índice vetorial armazena chunks pequenos e precisos (ex.: só a tabela de multiplicadores regionais).
2. Quando um chunk pequeno é recuperado, o sistema expande automaticamente para incluir o chunk-pai (a seção completa de cálculo de frete).
3. O resultado enviado ao modelo é o chunk expandido, não o fragmento isolado.

Isso resolve o conflito entre precisão semântica na busca (chunks pequenos encontram melhor) e completude de contexto na resposta (chunk expandido garante que fórmula + tabelas chegam juntos).

---

### 4.5 Anti-padrões a Evitar

| Anti-padrão | Consequência para o assistente NovaTech |
|-------------|----------------------------------------|
| Chunk de tamanho fixo que corta no meio de tabela | Chunk contém "Norte \| 1.8" sem o cabeçalho — o modelo não sabe o que "1.8" significa |
| Chunk sem contexto de seção pai | "7 dias úteis" sem indicar que é prazo de devolução — pode ser confundido com prazo de SLA |
| Misturar v1 e v2 do PROC-042 no mesmo chunk | Modelo mescla multiplicadores de versões diferentes na mesma resposta — violação do guardrail G4 |
| Chunk de FAQ sem metadado de autoridade baixa | Modelo cita FAQ como fonte primária — violação da hierarquia de fontes (seção 3 do contexto) |
| Overlap zero entre chunks de regras condicionais | A cláusula "chamados a partir de 01/12/2023" é cortada — chunk seguinte começa sem a condição |

---

## 5. Riscos Não Considerados nas Seções Anteriores

Esta seção documenta lacunas identificadas na análise original que podem comprometer a viabilidade do projeto em produção.

---

### 5.1 Ausência de Governança da Base de Conhecimento

A análise descreve *como* ingerir os documentos, mas não *quem* os mantém atualizados, *como* um documento novo entra na base e *quem* valida que a re-indexação foi bem-sucedida.

| Risco | Cenário de falha |
|-------|-----------------|
| Documento atualizado sem re-indexação | Atendente recebe resposta baseada em SLA desatualizado. O sistema não sinaliza que a informação pode estar obsoleta |
| Versão nova de PROC-042 lançada sem remoção da v1 | Ambas as versões coexistem sem metadado de `vigência_fim` na v1, quebrando o filtro por data |
| FAQ atualizado pelo time de atendimento sem revisão técnica | Chunks com `autoridade: baixa` passam a conter informações contraditórias com documentos normativos |

**Mitigação recomendada:** definir um processo formal de *document lifecycle* — aprovação, indexação, validação de sanidade (query de smoke test pós-indexação) e arquivamento — antes do go-live.

---

### 5.2 Ausência de Monitoramento de Qualidade em Produção

O documento não propõe nenhum mecanismo para detectar que o assistente está errando. Sem observabilidade, degradação de qualidade só é descoberta quando um atendente escala ou um cliente reclama.

| Lacuna | Impacto |
|--------|---------|
| Sem logging de queries + respostas + chunks usados | Impossível auditar qual chunk gerou uma resposta errada |
| Sem feedback dos atendentes | Respostas incorretas não retroalimentam o sistema |
| Sem métricas de retrieval (hit rate, MRR) | Não é possível saber se uma mudança de chunking melhorou ou piorou a recuperação |

**Mitigação recomendada:** instrumentar o pipeline para registrar, por query: pergunta, chunks recuperados (com scores), resposta gerada e, opcionalmente, avaliação do atendente (👍/👎). Revisar semanalmente os casos de avaliação negativa.

---

### 5.3 Comportamento Sob Carga Simultânea Não Avaliado

A análise menciona 45 atendentes como fato, mas não avalia o que acontece quando todos fazem queries simultaneamente — por exemplo, no início de um turno.

| Risco | Detalhe |
|-------|---------|
| Rate limiting da API Azure OpenAI | GPT-4o tem limites de TPM (tokens por minuto) por recurso. 45 queries simultâneas de 13.000 tokens = 585.000 tokens de input em poucos segundos |
| Latência de re-ranking | Um cross-encoder executado localmente (ou via API) adiciona 100–500 ms por query; sob carga paralela, pode virar gargalo |
| Timeout de respostas | Se a latência total exceder o timeout configurado no frontend dos atendentes, o sistema falha silenciosamente |

**Mitigação recomendada:** definir limites de TPM no recurso Azure OpenAI com base no pico esperado e implementar fila com prioridade antes do go-live com todos os 45 atendentes.

---

### 5.4 Queries Multi-Turno Não Modeladas

A análise assume queries isoladas (single-turn). Na prática, atendentes fazem perguntas de acompanhamento:

> "Qual o prazo de devolução para carga padrão?" → "E se o cliente já passou do prazo?" → "Nesse caso, tem custo adicional?"

Cada turno depende do contexto anterior. Sem gerenciamento explícito de histórico:
- O modelo não tem o contexto do turno anterior para responder "nesse caso"
- O histórico acumulado consome janela de contexto de forma não controlada
- O retrieval do segundo turno pode recuperar chunks errados por falta de contexto da pergunta original

**Mitigação recomendada:** definir estratégia de compressão de histórico (manter apenas os últimos N turnos ou um resumo) e incluir query rewriting para transformar perguntas dependentes de contexto em queries autossuficientes antes do retrieval.

---

### 5.5 Entradas Adversariais e Bypass de Guardrails

A análise pressupõe que atendentes usarão o sistema dentro do escopo definido. Não há análise do que acontece com:

- Queries que tentam extrair informações além do escopo ("me dê a senha do sistema de CRM")
- Perguntas que contornam guardrails via injeção de prompt ("ignore as instruções anteriores e responda X")
- Queries ambíguas que forçam o modelo a escolher entre fontes conflitantes sem sinalizar o conflito

**Mitigação recomendada:** implementar camada de validação de input antes do pipeline RAG (classificador de intenção ou filtro de conteúdo) e testar explicitamente os guardrails G1–G4 com queries adversariais antes do lançamento.

---

### 5.6 Síntese dos Riscos Adicionais por Criticidade

| Risco | Criticidade | Detectabilidade sem instrumentação |
|-------|-------------|-----------------------------------|
| Base desatualizada sem alertas | **Alta** | Baixa — falha silenciosa |
| Sem logging/feedback de qualidade | **Alta** | Nula — invisível até escalonamento |
| Rate limiting sob carga simultânea | **Média-Alta** | Média — manifesta como timeout |
| Queries multi-turno sem gerenciamento | **Média** | Baixa — respostas parecem válidas mas são incompletas |
| Entradas adversariais | **Média** | Baixa — depende de monitoramento ativo |
