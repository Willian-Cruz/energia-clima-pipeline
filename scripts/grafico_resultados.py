"""Gera o gráfico e a tabela de resultados do README a partir da tabela final do dbt.

Uso: uv run --group docs python scripts/grafico_resultados.py
"""

from pathlib import Path

import matplotlib
import psycopg

from energia_clima.config import DATABASE_URL

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "temperatura_carga.png"

REGIONS = {
    "SE": "Sudeste/Centro-Oeste (São Paulo)",
    "S": "Sul (Porto Alegre)",
    "NE": "Nordeste (Recife)",
    "N": "Norte (Manaus)",
}
BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

# Carga em % da média dos dias úteis de cada subsistema, para comparar regiões na mesma escala.
POINTS = """
SELECT subsystem, is_business_day, temperature_avg_c::float,
       (100 * load_mwmed / avg(load_mwmed) FILTER (WHERE is_business_day)
           OVER (PARTITION BY subsystem))::float
FROM analytics.fct_energy_weather_daily
"""

# Média por faixa de 2 °C nos dias úteis; faixas com menos de 5 dias ficam de fora.
CURVE = """
WITH days AS (
    SELECT subsystem, temperature_avg_c AS t, load_mwmed,
           avg(load_mwmed) OVER (PARTITION BY subsystem) AS mean_load
    FROM analytics.fct_energy_weather_daily
    WHERE is_business_day
)
SELECT subsystem, avg(t)::float, avg(100 * load_mwmed / mean_load)::float
FROM days
GROUP BY subsystem, floor(t / 2)
HAVING count(*) >= 5
ORDER BY 1, 2
"""

# A variação "no mesmo mês" compara cada dia útil com a média do seu mês. Isso reduz a influência
# da estação do ano e do crescimento do consumo.
SUMMARY = """
WITH days AS (
    SELECT *,
           load_mwmed - avg(load_mwmed) FILTER (WHERE is_business_day) OVER month AS load_diff,
           temperature_avg_c
               - avg(temperature_avg_c) FILTER (WHERE is_business_day) OVER month AS temp_diff
    FROM analytics.fct_energy_weather_daily
    WINDOW month AS (PARTITION BY subsystem, date_trunc('month', date))
)
SELECT subsystem,
       corr(load_mwmed, temperature_avg_c),
       corr(load_mwmed, temperature_avg_c) FILTER (WHERE is_business_day),
       100 * regr_slope(load_mwmed, temperature_avg_c) FILTER (WHERE is_business_day)
           / avg(load_mwmed) FILTER (WHERE is_business_day),
       regr_slope(load_diff, temp_diff) FILTER (WHERE is_business_day),
       100 * regr_slope(load_diff, temp_diff) FILTER (WHERE is_business_day)
           / avg(load_mwmed) FILTER (WHERE is_business_day)
FROM days
GROUP BY subsystem
"""


def decimal_comma(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def draw(points: list, curve: list, summary: dict, period: str) -> None:
    plt.rcParams["font.family"] = ["DejaVu Sans"]
    figure, axes = plt.subplots(2, 2, figsize=(10, 8.4), sharex=True, sharey=True)
    for axis, (code, title) in zip(axes.flat, REGIONS.items(), strict=True):
        for business, color, label in ((False, ORANGE, "Outros dias"), (True, BLUE, "Dias úteis")):
            chosen = [p for p in points if p[0] == code and p[1] == business]
            axis.scatter(
                [p[2] for p in chosen],
                [p[3] for p in chosen],
                s=20,
                color=color,
                alpha=0.5,
                linewidths=0,
                label=label,
            )
        line = [c for c in curve if c[0] == code]
        axis.plot(
            [c[1] for c in line],
            [c[2] for c in line],
            color=INK,
            linewidth=2,
            label="Média dos dias úteis (faixas de 2 °C)",
        )
        overall, same_month = (decimal_comma(summary[code][i], 1) for i in (2, 4))
        axis.set_title(title, loc="left", fontsize=11, fontweight="bold", color=INK, pad=20)
        axis.text(
            0,
            1.025,
            f"Dias úteis, por °C: +{overall}% no período; +{same_month}% no mesmo mês",
            transform=axis.transAxes,
            fontsize=9,
            color=MUTED,
        )
        axis.grid(color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=MUTED, labelsize=9, length=0)
        axis.spines[["top", "right"]].set_visible(False)
        axis.spines[["left", "bottom"]].set_color(AXIS)
    for axis in axes[1]:
        axis.set_xlabel("Temperatura média do dia (°C)", color=MUTED, fontsize=9)
    for axis in axes[:, 0]:
        axis.set_ylabel("Carga (% da média dos dias úteis)", color=MUTED, fontsize=9)

    figure.text(
        0.06,
        0.965,
        "O consumo de energia tende a ser maior nos dias mais quentes",
        fontsize=15,
        fontweight="bold",
        color=INK,
    )
    handles, labels = axes[0, 0].get_legend_handles_labels()
    order = [1, 0, 2]
    legend = figure.legend(
        [handles[i] for i in order],
        [labels[i] for i in order],
        loc="upper left",
        bbox_to_anchor=(0.052, 0.955),
        ncols=3,
        frameon=False,
        fontsize=9,
        labelcolor=MUTED,
    )
    for handle in legend.legend_handles[:2]:
        handle.set_alpha(1)
    figure.text(
        0.06,
        0.015,
        f"Cada ponto é um dia, de {period}. Outros dias: fins de semana, feriados e pontos "
        "facultativos.\nFontes: ONS e Open-Meteo. Clima de uma cidade por região. "
        "Correlação não prova causa.",
        fontsize=8,
        color=MUTED,
    )
    figure.subplots_adjust(left=0.07, right=0.98, top=0.85, bottom=0.115, hspace=0.27, wspace=0.07)
    OUTPUT.parent.mkdir(exist_ok=True)
    figure.savefig(OUTPUT, dpi=160, facecolor="white")
    plt.close(figure)


def main() -> None:
    with psycopg.connect(DATABASE_URL) as connection:
        points = connection.execute(POINTS).fetchall()
        curve = connection.execute(CURVE).fetchall()
        summary = {row[0]: row[1:] for row in connection.execute(SUMMARY)}
        first, last = connection.execute(
            "SELECT min(date), max(date) FROM analytics.fct_energy_weather_daily"
        ).fetchone()
    period = f"{first:%d/%m/%Y} a {last:%d/%m/%Y}"
    draw(points, curve, summary, period)

    print(f"Período: {period}\n")
    print(
        "| Subsistema | Correlação (todos os dias) | Correlação (dias úteis) "
        "| Carga por °C, no período | Carga por °C, no mesmo mês |"
    )
    print("|---|---|---|---|---|")
    for code, title in REGIONS.items():
        every, business, overall, slope, same_month = summary[code]
        print(
            f"| {title.split(' (')[0]} | {decimal_comma(every, 2)} | {decimal_comma(business, 2)} "
            f"| +{decimal_comma(overall, 1)}% "
            f"| +{decimal_comma(same_month, 1)}% (+{slope:.0f} MW médios) |"
        )
    print(f"\nGráfico salvo em {OUTPUT}")


if __name__ == "__main__":
    main()
