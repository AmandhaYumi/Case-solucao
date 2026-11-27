# Diagnóstico, prevenção e dúvidas

## Resumo executivo

Os números podem divergir por quatro causas principais: reprocessamento sem idempotência, eventos inválidos ignorados sem aviso, formatos diferentes entre os arquivos e divergências reais entre tribunal e hub. Há também prazos incorretos ou ambíguos por causa da regra de 2 de abril e dos fusos horários.

## Problemas priorizados

### 1. Importação não idempotente - crítico

`pagamentos.json` contém `ev-002` repetido e duas versões de `ev-001`. O fluxo soma novamente quando o script é executado após uma falha. O schema não possui unicidade para `evento_id`. Consequência: pagamentos podem ser contabilizados mais de uma vez e o total fica inflado. A correção é usar `evento_id` como chave idempotente, registrar lotes e fazer upsert/histórico.

### 2. Eventos inválidos são ignorados sem alerta - crítico

`ev-004` tem valor nulo, `ev-009` tem valor negativo e `ev-010` tem processo vazio. O processo atual ignora esses eventos e segue. Consequência: o sistema fica incompleto sem que a operação saiba. A limpeza os rejeita e registra motivo, registro e evento.

### 3. Divergências reais de cadastro - alto

O processo `0023456-21.2020.8.26.0053` tem valor de face 30.000,00 no tribunal e 31.000,00 no hub. O processo `0045678-43.2021.5.02.0011` tem ente `União` no tribunal e `Município de Santos` no hub. `0067890-65.2016.8.26.0053` existe no tribunal mas não no hub; `0056789-54.2017.4.03.6100` existe no hub mas não no tribunal. Essas diferenças não devem ser corrigidas automaticamente.

### 4. Contrato de arquivo incompatível - alto

O tribunal documenta CSV separado por vírgulas, UTF-8 e valores numéricos com ponto decimal. O arquivo real usa ponto e vírgula, valores como `45.000,00` e texto com encoding incompatível. A documentação está desatualizada ou o arquivo foi exportado incorretamente.

### 5. Comparação literal de processos e entes - alto

O processo `0023456...` aparece com máscara no tribunal e sem máscara no hub. Os nomes também variam por acentos e capitalização. A comparação literal cria falsos desaparecimentos e divergências. A solução é normalizar processos e usar uma chave de comparação sem acentos e sem diferença de caixa, mantendo o valor original para exibição.

### 6. Prazo de pagamento incorreto ou ambíguo - alto

Para apresentação em `2025-04-02`, o prazo é `2026-12-31`; o hub informa `2027-12-31` para o primeiro processo. Datas com horário também exigem política de fuso: `0056789...` é 3 de abril em UTC, mas 2 de abril no horário de São Paulo. O script assume `America/Sao_Paulo` e registra essa premissa.

### 7. Schema inadequado para o identificador CNJ - médio

`CHAR(20)` não comporta o CNJ formatado, que possui 25 caracteres. O tipo deve ser `VARCHAR(25)` com validação por expressão regular.

### 8. Documentação contradiz o schema - médio

A documentação diz que o tipo é sempre `pagamento`, mas o schema permite `estorno` e o arquivo contém `ev-007` como estorno. A regra de estorno precisa ser formalizada.

## O que foi implementado

`limpar_dados.py` detecta separador e encoding do CSV, normaliza processos, converte valores, trata datas, deduplica eventos, registra rejeições, reconcilia tribunal e hub e recalcula prazos. A saída é auditável e os originais não são modificados.

## Prevenção recomendada

1. Registrar cada arquivo recebido em uma tabela de lote com hash, status e contagens.
2. Usar `evento_id` único e transação por lote.
3. Fazer validação antes da gravação e persistir rejeitados com o payload original.
4. Fazer upsert idempotente, sem somar duas vezes o mesmo evento.
5. Padronizar o layout do tribunal ou versionar o parser por layout.
6. Normalizar o processo para o formato CNJ antes de comparar.
7. Usar tabela de referência de entes ou uma regra de reconciliação aprovada.
8. Calcular prazos em uma função única, com fuso e regra documentados.
9. Criar alertas quando houver rejeições, duplicidades ou divergências.

O SQL preventivo está em `schema_proposto.sql`.

## Duvidas

- Um `evento_id` com valor alterado representa correção/substituição? Deve prevalecer o `atualizado_em` mais recente?
- Estorno deve ser armazenado com valor positivo e tipo `estorno`, ou como valor negativo?
- O prazo usa a data local de São Paulo ou a data civil enviada pelo tribunal?
- O arquivo real deve ser oficialmente semicolon/Windows-1252, ou o tribunal deve corrigir o layout?
- Qual fonte é autoritativa para ente e valor de face quando tribunal e hub divergem?
- O registro `0056789...` do hub é legítimo, mesmo não estando no arquivo semanal do tribunal?
- O que fazer com pagamentos de processos ainda ausentes do hub?
- A operação deseja manter uma versão histórica de cada evento alterado?
