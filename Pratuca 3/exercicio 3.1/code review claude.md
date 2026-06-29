Revisão do código
No arquivo response-validator.ts, o guardrail de segurança está bem colocado, mas a cobertura atual é incompleta.

1. O isDangerousCargoReturnAffirmation cobre apenas um subconjunto de variações
   O comportamento atual é:

bloqueia frases com "carga perigosa" + "devolução/devolver/devolvida";
tenta ignorar negações com um regex, mas isso não é suficiente.
Problemas encontrados
Falso positivo: a frase "Não posso devolver carga perigosa." acabou sendo tratada como afirmativa pelo código atual. Eu validei isso em runtime e o resultado foi true.
Variações que podem escapar:
"retorno de carga perigosa"
"recolhimento de carga perigosa"
"não aceitamos devolver carga perigosa"
"não é permitida a devolução de carga perigosa" (depende da forma exata) 2) Sobre o schema Zod
Na versão usada no projeto, conforme package.json, o Zod é ^3.23.0.

Com z.object(...), campos extras:

não quebram a validação;
são removidos do resultado parseado por padrão.
Ou seja: o schema "aceita" campos extras no sentido de não rejeitá-los. Se a intenção for rejeitar entradas com chaves inesperadas, o correto é deixar o schema estrito:

Conclusão
O guardrail atual não é robusto o suficiente para cobrir variações naturais de linguagem.
O schema atual não rejeita campos extras; ele apenas os ignora.
