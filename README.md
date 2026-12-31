# Pipeline de energia e clima

Projeto de engenharia de dados para responder: **quanto a temperatura influencia o consumo de
energia em cada região do Brasil?**

## Situação atual

- [x] Coleta de clima pela API histórica da Open-Meteo
- [x] Coleta da carga de energia diária (ONS)
- [ ] Raspagem de dados da ANEEL
- [ ] Transformações e testes com dbt
- [ ] Orquestração com Prefect

## Arquitetura

```
Open-Meteo (API) --+
                   +--> extração (retentativas) -> validação -> PostgreSQL (raw)
ONS (CSV anual) ---+
```

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/) e PostgreSQL.

```bash
createdb energia_clima
uv sync
uv run energia-clima                                          # carga incremental das duas fontes
uv run energia-clima carga                                    # só o ONS (ou: clima)
uv run energia-clima --start 2025-01-01 --end 2025-12-31      # reprocessa um período
```

Para usar outra conexão, defina a variável `DATABASE_URL`.

## Testes

```bash
createdb energia_clima_teste   # usado pelos testes de banco, que apagam o schema raw
uv run pytest
uv run ruff check .
```

## Decisões de projeto

- **Idempotência:** chave `(city, date)` com upsert; rodar duas vezes não duplica registros.
- **Revisões do ONS:** o arquivo do ano é relido e só valores alterados são atualizados.
- **Carga incremental (clima):** começa na primeira data que falta. A primeira carga traz 30 dias.
- **Qualidade:** dias com horas faltando não são gravados e são buscados de novo depois.
- **Fontes independentes:** a falha de uma não impede a outra, e o comando termina com erro.
- **Camada bruta em JSONB:** preserva a série horária para as transformações futuras.

## Limitações

- Revisões do ONS em anos anteriores só entram ao reprocessar o período com `--start`.
- Um dia de clima já carregado não é buscado de novo, a não ser com `--start`.

Cada subsistema do ONS é representado por uma única cidade (São Paulo, Porto Alegre, Recife e
Manaus). É uma aproximação, não a média climática da região.

Dados de clima: [Open-Meteo](https://open-meteo.com/). Carga de energia:
[ONS Dados Abertos](https://dados.ons.org.br/dataset/carga-energia) (CC BY).
