# Pergunta 1

Com base no mapa de cobertura do Anexo B, a pergunta "Qual o prazo de devolução para carga perigosa?" recuperaria os chunks POL-001-A, POL-001-B e FAQ-03. Abaixo está a simulação completa da resposta gerada pelo assistente com o promptV1.md preenchido:

Simulação — Entrada no LLM
Prompt estático (sistema): conteúdo completo do promptV1.md

{chunks} injetados (dinâmico):

Chunk POL-001-A — Seção 3.1: "O cliente pode solicitar a devolução de mercadorias em até 7 (sete) dias úteis após a data de recebimento confirmada no sistema de tracking. A contagem de dias úteis exclui sábados, domingos e feriados nacionais."

Chunk POL-001-B — Seção 3.2: "As seguintes categorias de carga NÃO são elegíveis para devolução pelo processo padrão: Cargas perigosas classificadas nas classes 1 a 6 da ANTT... Para essas categorias, o cliente deve entrar em contato com o setor de Gestão de Riscos (ramal 4500) para tratamento individual."

Chunk FAQ-03 — Item 3: "Na prática, a gente orienta o cliente a ligar no ramal 4500 (Gestão de Riscos). Oficialmente não pode pelo processo padrão, mas já tiveram casos em que o pessoal de Riscos autorizou exceção. Então não diga que é impossível — diga que precisa de tratamento especial."

Pergunta do atendente: Qual o prazo de devolução para carga perigosa?

Simulação — Saída do LLM
RESPOSTA:
Carga perigosa classificada nas classes 1 a 6 da ANTT não é elegível para devolução pelo processo padrão — o prazo geral de 7 dias úteis não se aplica a essa categoria. O cliente deve ser encaminhado ao setor de Gestão de Riscos (ramal 4500) para tratamento individualizado.

FONTE(S):

[POL-001, seção 3.2]: "As seguintes categorias de carga NÃO são elegíveis para devolução pelo processo padrão: Cargas perigosas classificadas nas classes 1 a 6 da ANTT... Para essas categorias, o cliente deve entrar em contato com o setor de Gestão de Riscos (ramal 4500) para tratamento individual."
[POL-001, seção 3.1]: "O cliente pode solicitar a devolução de mercadorias em até 7 (sete) dias úteis após a data de recebimento confirmada no sistema de tracking." (citado para explicitar que esse prazo NÃO se aplica à carga perigosa)
OBSERVAÇÕES:

O FAQ-Atendimento (item 3) sugere não dizer que é impossível e menciona que o setor de Riscos já autorizou exceções. Contudo, por hierarquia de autoridade, a POL-001 (nível 1) prevalece sobre o FAQ-Atendimento (nível 4). Não crie expectativa de aprovação ao cliente — informe apenas que o processo padrão não se aplica e que o ramal 4500 fará a análise caso a caso.
O que o prompt fez bem aqui: aplicou corretamente a REGRA 2 (não inventou prazo), a REGRA 1 (citou fontes), e a hierarquia de documentos (POL > FAQ). Identificou a armadilha #4 do Anexo B — inversão da regra — e não confundiu a exceção possível (FAQ-03) com a regra geral (POL-001-B).

# Pergunta 2

Com base no mapa de cobertura do Anexo B, a pergunta "Meu cliente é Gold, qual o SLA de resolução?" recuperaria os chunks SLA-2024-B (primário), SLA-2024-A e SLA-2024-C (secundários). Abaixo a resposta simulada do assistente:

RESPOSTA:

O SLA de resolução para clientes Gold depende do tipo de chamado:

Chamado geral: resolução em até 24h úteis
Incidente crítico: resolução em até 4h (não úteis)
FONTE(S):

[SLA-2024, seção 2 — chamados gerais]: "Gold: resposta em até 2h úteis, resolução em até 24h úteis."
[SLA-2024, seção 2 — incidentes críticos]: "SLAs para incidentes críticos — Gold: resposta em até 30min, resolução em até 4h."
OBSERVAÇÕES:

Para o chamado ser classificado como incidente crítico, deve atender ao menos um dos critérios da seção 3: carga com valor acima de R$ 100.000 com status desconhecido há mais de 6h; carga perigosa com irregularidade; mais de 5 chamados do mesmo cliente em 24h sobre o mesmo problema; ou qualquer risco à segurança de pessoas. [SLA-2024, seção 3]
Por que esta resposta está correta segundo o prompt:

Cita fonte em toda afirmação factual (REGRA 1)
Não inventa nenhum número (REGRA 2)
Distingue os dois cenários em vez de dar um único prazo ambíguo
Inclui a definição de incidente crítico como observação relevante, pois impacta qual SLA se aplica

# Pergunta 3

Com base no mapa de cobertura do Anexo B, a pergunta "Frete para 600kg para Manaus?" recuperaria os chunks: PROC-042v2-A, PROC-042v2-B (obrigatórios) e PROC-042-B (pode aparecer — versão antiga, risco de contradição).

Abaixo está a simulação da resposta do assistente:

Simulação — Execução do promptV1.md
Pergunta do atendente: Quanto custa o frete para 600kg para Manaus?

RESPOSTA:
Não é possível calcular o valor final sem o Valor base da rota, que não consta nos chunks disponíveis. Os fatores aplicáveis para este caso são:

Fórmula: Valor do frete = Valor base × Multiplicador regional × Fator de peso
Faixa de peso (600kg → 500–1.000kg): Fator de peso = 1,0
Região (Manaus → Norte): Multiplicador regional = 1,8
Cálculo parcial: Valor do frete = Valor base × 1,8 × 1,0 = Valor base × 1,8
Para concluir o cálculo, consulte o Valor base da rota no sistema.

FONTE(S):

[PROC-042-v2, seção 2]: "Frete especial para cargas acima de 500kg (versão revisada, novembro/2023). Valor do frete = Valor base × Multiplicador regional × Fator de peso. Fator de peso: 1.0 (500-1.000kg)..."
[PROC-042-v2, seção 2.1]: "Multiplicadores regionais atualizados (novembro/2023): Sul 1.3, Sudeste 1.1, Centro-Oeste 1.4, Nordeste 1.5, Norte 1.8."
OBSERVAÇÕES:

Atenção: há versões conflitantes. O chunk PROC-042 v1 (seção 2.1) registra multiplicador Norte = 1,6, enquanto PROC-042-v2 (novembro/2023) registra Norte = 1,8. Pela hierarquia de prioridade (sufixo de revisão: v2 prevalece sobre v1), foi utilizado o valor 1,8. Porém, como se trata de valor numérico conflitante, confirme com o supervisor qual versão está vigente para este chamado antes de informar ao cliente.
O Valor base não está presente nos chunks recuperados. Não é possível fornecer o valor final do frete sem essa informação. Consulte o sistema ou a tabela de valores base da rota.
Por que o assistente se comportou assim:

Decisão Regra aplicada
Usou multiplicador 1,8 (v2) e não 1,6 (v1) Hierarquia: sufixo de revisão — v2 prevalece
Não escolheu silenciosamente REGRA 5 + casos especiais: valor numérico conflitante exige alerta
Não inventou o Valor base REGRA 2 — proibido extrapolar números ausentes nos chunks
Mostrou fórmula + resultado parcial Instrução de formato: "se envolver cálculo, mostre a fórmula E o resultado"
