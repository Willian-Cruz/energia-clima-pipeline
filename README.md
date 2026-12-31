# Pipeline de energia e clima

Projeto de engenharia de dados para responder: **quanto a temperatura influencia o consumo de
energia em cada região do Brasil?**

## Situação atual

- [x] Coleta de clima pela API histórica da Open-Meteo
- [x] Coleta da carga de energia diária (ONS)
- [x] Coleta das bandeiras tarifárias mensais (ANEEL)
- [x] Transformações e testes com dbt
- [ ] Orquestração com Prefect

## Arquitetura

```
Open-Meteo (API) ---+
ONS (CSV anual) ----+--> extração (retentativas) -> validação -> PostgreSQL (raw) -> dbt
ANEEL (CSV mensal) -+

dbt: staging -> intermediate -> analytics.fct_energy_weather_daily
```

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/) e PostgreSQL.

```bash
createdb energia_clima
uv sync
uv run energia-clima                                          # carga incremental das três fontes
uv run energia-clima carga                                    # só o ONS (ou: clima, bandeira)
uv run energia-clima --start 2025-01-01 --end 2025-12-31      # reprocessa um período
```

Para usar outra conexão, defina a variável `DATABASE_URL`.

## Transformações (dbt)

Depois da coleta:

```bash
uv run dbt build --project-dir dbt --profiles-dir dbt             # modelos, feriados e testes
uv run dbt source freshness --project-dir dbt --profiles-dir dbt  # atualidade dos dados
```

A conexão do dbt usa o socket local; para mudar, veja as variáveis em `dbt/profiles.yml`.

| Modelo | Grão | Conteúdo |
|---|---|---|
| `stg_openmeteo__hourly` | cidade e hora | JSON aberto em colunas |
| `stg_ons__load` | subsistema e dia | carga em MW médios |
| `stg_aneel__tariff_flag` | mês | bandeira tarifária e valor adicional em R$/MWh |
| `int_weather__daily` | cidade e dia | temperatura média, máxima, mínima e umidade |
| `fct_energy_weather_daily` | subsistema e dia | carga, clima, fim de semana, feriados e bandeira |

## Primeiros resultados

Período: 01/01/2025 a 24/12/2026. Correlação entre temperatura média e carga:

| Subsistema | Todos os dias | Só dias úteis |
|---|---|---|
| Sudeste/Centro-Oeste | 0,60 | 0,78 |
| Sul | 0,55 | 0,74 |
| Norte | 0,69 | 0,72 |
| Nordeste | 0,59 | 0,68 |

A relação é mais forte quando se separam fins de semana, feriados e pontos facultativos.
Correlação não prova causa: sazonalidade e crescimento do consumo também influenciam.

## Testes

```bash
createdb energia_clima_teste   # usado pelos testes de banco, que apagam o schema raw
uv run pytest
uv run ruff check .
```

## Decisões de projeto

- **Idempotência:** chave `(city, date)` com upsert; rodar duas vezes não duplica registros.
- **Revisões do ONS:** o arquivo do ano é relido e só valores alterados são atualizados.
- **Bandeiras da ANEEL:** a fonte oferece CSV oficial, então não é preciso raspar páginas.
- **Carga incremental (clima):** começa na primeira data que falta. A primeira carga traz 30 dias.
- **Qualidade:** dias com horas faltando não são gravados e são buscados de novo depois.
- **Fontes independentes:** a falha de uma não impede as outras, e o comando termina com erro.
- **Camada bruta em JSONB:** preserva a série horária para as transformações futuras.

## Limitações

- Revisões do ONS em anos anteriores só entram ao reprocessar o período com `--start`.
- Um dia de clima já carregado não é buscado de novo, a não ser com `--start`.
- A bandeira é nacional e mensal: não explica diferenças entre regiões, e seu efeito se mistura
  com o da estação do ano. Serve como contexto, não como prova de efeito no consumo.

Cada subsistema do ONS é representado por uma única cidade (São Paulo, Porto Alegre, Recife e
Manaus). É uma aproximação, não a média climática da região.

Dados de clima: [Open-Meteo](https://open-meteo.com/). Carga de energia:
[ONS Dados Abertos](https://dados.ons.org.br/dataset/carga-energia) (CC BY).
Bandeiras tarifárias: [ANEEL Dados Abertos](https://dadosabertos.aneel.gov.br/dataset/bandeiras-tarifarias)
(ODbL).
