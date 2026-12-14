from html import escape
from pathlib import Path


def label(value):
    return escape("—" if value is None else str(value))


def table(title, rows, columns):
    header = "".join(f"<th>{label(name)}</th>" for _, name in columns)
    body = []
    for row in rows:
        cells = "".join(f"<td>{label(row.get(key))}</td>" for key, _ in columns)
        body.append(f"<tr>{cells}</tr>")
    if not body:
        body.append(f'<tr><td colspan="{len(columns)}">Нет записей</td></tr>')
    return f"<section><h2>{label(title)}</h2><div class='scroll'><table><thead><tr>{header}</tr></thead><tbody>{''.join(body)}</tbody></table></div></section>"


def bars(title, pairs):
    peak = max([abs(v) for _, v in pairs] + [0.00001])
    rows = []
    for key, value in pairs:
        width = abs(value) / peak * 100
        rows.append(f'<div class="bar"><span>{label(key)}</span><div><i style="width:{width:.3f}%"></i></div><b>{label(value)}</b></div>')
    return f"<section><h2>{label(title)}</h2>{''.join(rows)}</section>"


STYLE = """
*{box-sizing:border-box}
body{margin:0 auto;max-width:1150px;padding:36px 4%;font:15px/1.55 system-ui;color:#152d40;background:#f2f5f8}
header{border-top:5px solid #16a18a;padding:24px 0}
small,th{letter-spacing:.07em;text-transform:uppercase;font-weight:650;color:#537080}
h1{font-size:clamp(28px,5vw,44px);letter-spacing:-.04em;margin:6px 0}
h2{font-size:18px;margin:0 0 15px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px}
article{background:#122f45;color:white;padding:17px 21px;border-radius:12px}
article b{display:block;font:600 26px/1.6 ui-monospace,monospace;color:#71e4c8}
section{background:white;padding:22px;border-radius:12px;margin:16px 0;border:1px solid #e1e8ed;break-inside:avoid}
.scroll{overflow:auto;max-height:430px}
table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:left;font-variant-numeric:tabular-nums}
td,th{padding:10px 13px;border-bottom:1px solid #e7eef1}
th{font-size:11px;position:sticky;top:0;background:#eff5f7}
tr:hover{background:#ebfbf7}
.bar{display:grid;grid-template-columns:minmax(90px,23%) 1fr 80px;align-items:center;gap:10px;margin:9px 0}
.bar div{background:#edf4f5;border-radius:4px}
i{display:block;height:16px;background:#128d7d;border-radius:4px}
.bar b{text-align:right}
summary{cursor:pointer;font-weight:650;padding:12px}
footer{overflow-wrap:anywhere;color:#617684;font-size:12px}
@media print{.scroll{max-height:none;overflow:visible}body{padding:0}table{font-size:10px}}
"""


def write(report, path):
    title, subtitle, cards, blocks = layout(report)
    stats = "".join(f"<article>{label(k)}<b>{label(v)}</b></article>" for k, v in cards)
    page = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{label(title)}</title><style>{STYLE}</style></head><body>
<header><small>Research portfolio / {label(title)}</small><h1>{label(subtitle)}</h1></header>
<div class="cards">{stats}</div>{''.join(blocks)}
<footer>SHA-256 · {label(report['input_sha256'])}</footer></body></html>"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")


def layout(r):
    s = r["simulation"]
    cards = [("Траектории", s["paths"]), ("Доля с дефицитом", f'{s["breach_fraction"]:.1%}'),
             ("VaR убытка", s["loss"]["var"]), ("ES убытка", s["loss"]["expected_shortfall"])]
    names = {"instant": "Мгновенно", "passive": "Без переводов", "scheduled": "С задержкой"}
    pairs = [(names[k], v["gap_days"]) for k, v in r["policies"].items()]
    blocks = [bars("Заданный путь · сумма дневных дефицитов", pairs),
              table("Переводы с задержкой", r["policies"]["scheduled"]["transfers"],
                    [("day", "Отправка"), ("due", "Зачисление"), ("source", "Откуда"),
                     ("target", "Куда"), ("amount", "Сумма"), ("fee", "Сбор")]),
              table("Чувствительность позиций", r["sensitivities"],
                    [("id", "ID"), ("delta", "Delta"), ("gamma", "Gamma"),
                     ("vega_1pp", "Vega · 1 п.п."), ("theta_day", "Theta · день")])]
    for key, row in [*r["policies"].items(), ("worst", s["worst"])]:
        title = names.get(key, f'Худшая траектория по пику дефицита · seed {s["worst"]["seed"]}')
        blocks.append(table(title, row["days"], [("day", "День"), ("pnl", "P&L"), ("gap", "Дефицит"),
                            ("transit", "В пути"), ("fees", "Сборы")]))
    blocks.append("<details><summary>Все траектории</summary>" +
                  table("Сценарии", s["sample"], [("seed", "Seed"), ("loss", "Убыток"),
                        ("peak", "Пик"), ("passive", "Без переводов"), ("managed", "С переводами")])
                  + "</details>")
    return "Margin Stress Lab", f'Риск ликвидности · {r["stress"]["base_currency"]} · {s["confidence"]:.1%}', cards, blocks
