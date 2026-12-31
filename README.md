# Pipeline de energia e clima

Projeto de engenharia de dados para responder: **quanto a temperatura influencia o consumo de
energia em cada região do Brasil?**

## Resultados

**Nos dias úteis, cada 1 °C a mais está associado a 1% a 3% a mais de carga, conforme a região**:
cerca de 3% no Norte e no Nordeste, 1,7% no Sudeste/Centro-Oeste e 1% no Sul, comparando dias do
mesmo mês.

![Quatro gráficos de dispersão, um por região, mostram a carga de energia aumentando com a temperatura média do dia](docs/temperatura_carga.png)

| Subsistema | Correlação (todos os dias) | Correlação (dias úteis) | Carga por °C, no período | Carga por °C, no mesmo mês |
|---|---|---|---|---|
| Sudeste/Centro-Oeste | 0,65 | 0,85 | +2,6% | +1,7% (+795 MW médios) |
| Sul | 0,55 | 0,74 | +1,8% | +1,0% (+146 MW médios) |
| Nordeste | 0,70 | 0,81 | +6,1% | +3,0% (+425 MW médios) |
| Norte | 0,83 | 0,88 | +6,8% | +3,0% (+262 MW médios) |

Período: 01/01/2025 a 25/12/2026.

- **Por que duas variações por °C:** a do período mistura temperatura, estação do ano e crescimento
  do consumo. A do mesmo mês reduz essa mistura, por isso é menor e mais confiável.
- **Sul:** a relação só aparece no calor. Abaixo de cerca de 18 °C a carga quase não muda, então a
  média por °C subestima o efeito dos dias quentes.
- **Dias úteis:** a relação fica mais forte sem fins de semana, feriados e pontos facultativos.
  O Dia do Servidor e os pontos facultativos de meio período contam como dias úteis; retirá-los
  quase não muda o resultado.
- **Clima da região:** média das capitais, com peso igual à população do estado. Com uma só cidade
  por região, o efeito no mesmo mês parecia menor (0,8% a 1,2%), porque ela representava mal o resto.
- **Correlação não prova causa.** Umidade, chuva e atividade econômica também influenciam a carga.

## Situação atual

- [x] Coleta de clima pela API histórica da Open-Meteo
- [x] Coleta da carga de energia diária (ONS)
- [x] Coleta das bandeiras tarifárias mensais (ANEEL)
- [x] Transformações e testes com dbt
- [x] Gráfico e tabela de resultados
- [x] Orquestração com Prefect

## Arquitetura

```mermaid
flowchart LR
    prefect([Prefect<br/>fluxo diário])
    subgraph fontes[Fontes públicas]
        meteo[Open-Meteo<br/>clima por hora, API]
        ons[ONS<br/>carga diária, CSV]
        aneel[ANEEL<br/>bandeira mensal, CSV]
    end

    coleta[Coleta em Python<br/>retentativas e validação]

    subgraph banco[PostgreSQL]
        raw[(raw<br/>dados brutos)]
        staging[staging<br/>limpeza, feriados e pesos]
        intermediate[intermediate<br/>clima por cidade e região]
        mart[(analytics<br/>fct_energy_weather_daily)]
    end

    grafico[Gráfico e tabela<br/>de resultados]

    meteo --> coleta
    ons --> coleta
    aneel --> coleta
    coleta --> raw
    raw -->|dbt| staging
    staging -->|dbt| intermediate
    staging -->|dbt| mart
    intermediate -->|dbt| mart
    mart --> grafico
    prefect -.->|executa| coleta
    prefect -.->|executa o dbt| banco
```

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/) e PostgreSQL.

```bash
createdb energia_clima
uv sync
uv run energia-clima                                          # carga incremental das três fontes
uv run energia-clima carga                                    # só o ONS (ou: clima, bandeira)
uv run energia-clima --start 2025-01-01 --end 2025-12-31      # carrega ou reprocessa um período
```

A primeira carga traz só 30 dias de clima. Para o histórico dos resultados, use
`uv run energia-clima --start 2025-01-01`.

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
| `int_weather__subsystem_daily` | subsistema e dia | média das capitais, ponderada pela população dos estados |
| `fct_energy_weather_daily` | subsistema e dia | carga, clima, fim de semana, feriados e bandeira |

## Orquestração (Prefect)

O fluxo executa as três coletas, o `dbt build` e a verificação de atualidade dos dados:

```bash
uv run energia-clima-fluxo
```

Se uma etapa falhar, as outras continuam com os dados disponíveis, e o fluxo termina como falho.
Cada coleta tem mais duas tentativas, com 5 minutos de intervalo.

Para executar todo dia às 8h (horário de Brasília), deixe dois terminais abertos:

```bash
uv run prefect server start                                                      # painel em http://127.0.0.1:4200
PREFECT_API_URL=http://127.0.0.1:4200/api uv run energia-clima-fluxo --agendar
```

## Gráfico e tabela de resultados

Depois do dbt, este comando recria a imagem e imprime a tabela da seção Resultados:

```bash
uv run --group docs python scripts/grafico_resultados.py
```

## Testes

```bash
createdb energia_clima_teste   # usado pelos testes de banco, que apagam o schema raw
uv run pytest                  # os testes do fluxo iniciam um servidor temporário do Prefect
uv run ruff check .
```

## Decisões de projeto

- **Idempotência:** chave `(city, date)` com upsert; rodar duas vezes não duplica registros.
- **Revisões do ONS:** o arquivo do ano é relido e só valores alterados são atualizados.
- **Bandeiras da ANEEL:** a fonte oferece CSV oficial, então não é preciso raspar páginas.
- **Carga incremental (clima):** começa na primeira data que falta. A primeira carga traz 30 dias.
- **Qualidade:** dias com horas faltando não são gravados e são buscados de novo depois.
- **Fontes independentes:** a falha de uma não impede as outras, e o comando termina com erro.
- **Orquestração leve:** o Prefect só chama a coleta e o dbt, que continuam funcionando sem ele.
- **Camada bruta em JSONB:** preserva a série horária para as transformações futuras.

## Limitações

- Revisões do ONS em anos anteriores só entram ao reprocessar o período com `--start`.
- Um dia de clima já carregado não é buscado de novo, a não ser com `--start`.
- O agendamento só funciona com o computador e os dois processos do Prefect ligados.
- A lista de feriados vai até 2027 e segue o calendário federal. Feriados estaduais e municipais
  ficam de fora.
- A bandeira é nacional e mensal: não explica diferenças entre regiões, e seu efeito se mistura
  com o da estação do ano. Serve como contexto, não como prova de efeito no consumo.

O clima de cada subsistema vem de 26 capitais, com pesos em `dbt/seeds/capitais.csv`. É uma
aproximação: o interior não é medido, e a população não é o mesmo que o consumo. A divisão é a do
ONS: o Maranhão fica no Norte; Acre e Rondônia, no Sudeste/Centro-Oeste. Roraima fica de fora porque
só entrou no sistema interligado em setembro de 2025. Um dia só entra na tabela final quando há
clima de todas as capitais do subsistema; o dbt avisa quando falta alguma.

Dados de clima: [Open-Meteo](https://open-meteo.com/). Carga de energia:
[ONS Dados Abertos](https://dados.ons.org.br/dataset/carga-energia) (CC BY).
Bandeiras tarifárias: [ANEEL Dados Abertos](https://dadosabertos.aneel.gov.br/dataset/bandeiras-tarifarias)
(ODbL).
População dos estados: [IBGE, Censo 2022](https://sidra.ibge.gov.br/tabela/4714).
