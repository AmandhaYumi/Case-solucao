# Case técnico — limpeza e reconciliação

Autora: Amanda Toyota

## Objetivo

Limpar os arquivos recebidos, identificar divergências entre tribunal e sistema e gerar uma base confiável sem alterar os dados originais.

## Estrutura

- `original/`: enunciado, documentação, schema original e arquivos recebidos.
- `solucao/`: diagnóstico, código, testes, schema proposto e resultados.

## Como executar
Na pasta principal do projeto:

```powershell
python solucao/limpar_dados.py
python -m unittest discover -s solucao/tests -v
```

As entradas são lidas de `original/dados/`. Os resultados são gravados em `solucao/dados_saida/`:

- `precatorios_limpos.csv`: base canônica dos precatórios;
- `pagamentos_validos.csv`: eventos aceitos após validação e deduplicação;
- `reconciliacao.csv`: comparação entre tribunal e sistema;
- `relatorio_limpeza.json`: rejeições, duplicidades, conflitos e totais.

Os arquivos originais nunca são alterados.

## Principais decisões

- Processos são comparados no formato CNJ canônico, aceitando versões sem máscara.
- Valores brasileiros são convertidos para `Decimal` antes dos cálculos.
- Eventos repetidos são deduplicados por `evento_id`.
- Conflitos de um mesmo evento mantêm a versão mais recente e são registrados.
- Registros inválidos são rejeitados com motivo, arquivo e número do registro.
- Estornos permanecem positivos no arquivo de eventos e reduzem o total líquido.
- Datas com horário são convertidas para `America/Sao_Paulo`.

## Uso de IA

Comecei lendo os arquivos do case e levantando os pontos que poderiam explicar as divergências. Usei IA como apoio para discutir ideias de solução, como normalizar o número CNJ, evitar duplicidades por `evento_id` e conferir o cálculo do prazo de pagamento. A partir das sugestões, adaptei o código ao formato real dos arquivos em `original/dados/` e conferi os resultados gerados. As decisões sobre conflitos, rejeições e estornos foram revisadas por mim; a IA serviu como apoio, não como fonte final dos dados.
