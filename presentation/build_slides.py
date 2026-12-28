r"""Собирает presentation/slides.html. Все числа берёт из того, что сохранил выполненный ноутбук:
data/processed/results.json и data/processed/user_metrics.csv.

Запуск из корня проекта, PowerShell:
    .venv\Scripts\python presentation\build_slides.py

Сохранить slides.html в PDF через Edge:
    & "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" --headless=new --disable-gpu --user-data-dir="$env:TEMP\edge-pdf" --no-pdf-header-footer --print-to-pdf="$PWD\presentation\ab_test_presentation.pdf" "$PWD\presentation\slides.html" | Out-Null
"""
import json
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROCESSED = HERE.parent / "data" / "processed"
R = json.loads((PROCESSED / "results.json").read_text(encoding="utf-8"))
USERS = pd.read_csv(PROCESSED / "user_metrics.csv")

INK, MUTED, GRID, AXIS = "#1a1a1a", "#666666", "#e7e7e7", "#a8a8a8"
GRAY, BLUE, RED, PALE = "#8f8f8f", "#257de0", "#ec4647", "#84b9f3"  # A, B, ухудшение, раскатка на всех
METRICS = {"completion_share": "Доля выполненных домашек", "return_d7": "Возврат на 7-й день", "return_d14": "Возврат на 14-й день"}
JUNIOR, SENIOR = R["bands"]["5–9"], R["bands"]["10–11"]
GRADES = range(5, 12)

# Тексты слайдов верны только при таких результатах. Если ноутбук изменится, сборка остановится здесь
assert R["rollout"] == [5, 6, 7, 8, 9] and R["rework"] == [10, 11]
assert all(m["p_holm"] < 0.001 and m["diff"] > R["threshold"][k] for k, m in R["main"].items())
assert all(R["interaction"][k]["p_holm"] < 0.001 for k in METRICS)
assert all(m["low"] > 0 and m["p_holm"] < 0.05 for m in JUNIOR.values())
assert all((SENIOR[k]["p_holm"] < 0.05) == (k in ("completion_share", "module_done")) and SENIOR[k]["diff"] < 0 for k in SENIOR)
CONFIRMED = {k: {g: R["grades"][k][str(g)]["p_holm"] < 0.05 for g in GRADES} for k in METRICS}
assert all(CONFIRMED["completion_share"].values())
assert all([g for g in GRADES if CONFIRMED[k][g]] == [5, 6, 7] for k in ("return_d7", "return_d14"))


# ---------------------------------------------------------------- числа и рисунки
def ru(x, digits=1, sign=False):
    return f"{x:{'+' if sign else ''},.{digits}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def pct(x, digits=1):
    return ru(x * 100, digits) + "%"


def pp(x, digits=1):
    return ru(x * 100, digits, sign=True)


def text(x, y, s, size=17, anchor="start", weight=400, fill=INK):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}">{s}</text>'


def line(x1, y1, x2, y2, color=GRID, width=1.0, dash=""):
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{extra}/>'


def bar(x, y, w, h, color, r=4):
    """Горизонтальный столбик: прямой у нуля, скруглённый на конце."""
    return f'<path d="M{x:.1f} {y:.1f}h{w - r:.1f}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r:.1f}a{r} {r} 0 0 1 -{r} {r}h-{w - r:.1f}z" fill="{color}"/>'


def column(x, base, height, w, color, r=4):
    """Вертикальный столбик от линии base: вверх при height > 0, вниз при height < 0."""
    s = -1 if height > 0 else 1
    h, sweep = abs(height) - r, 1 if height > 0 else 0
    return (f'<path d="M{x:.1f} {base:.1f}v{s * h:.1f}a{r} {r} 0 0 {sweep} {r} {s * r}h{w - 2 * r:.1f}'
            f'a{r} {r} 0 0 {sweep} {r} {-s * r}v{-s * h:.1f}z" fill="{color}"/>')


def dot(x, y, color, r=7, hollow=False):
    fill = "#fff" if hollow else color
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{color}" stroke-width="{2 if hollow else 0}"/>'


def svg(w, h, body, label):
    return f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">{body}</svg>'


def key(color, label):
    return f'<span class="key"><i style="background:{color}"></i><span>{label}</span></span>'


AB_LEGEND = f'<p class="legend">{key(GRAY, "A — старый интерфейс")}{key(BLUE, "B — с достижениями")}</p>'


def cover_chart():
    base, unit, slot, w = 318, 12.6, 82, 46
    out = []
    for i, g in enumerate(GRADES):
        d, x = R["grades"]["completion_share"][str(g)]["diff"] * 100, i * slot + (slot - w) / 2
        out.append(column(x, base, d * unit, w, BLUE if d > 0 else RED))
        out.append(text(x + w / 2, base - d * unit + (-12 if d > 0 else 26), ru(d, 0, True), 20, "middle", 600))
        out.append(text(x + w / 2, 446, f"{g} класс", 16, "middle", fill=MUTED))
    out.append(line(0, base, 7 * slot, base, AXIS))
    return svg(7 * slot, 452, "".join(out), "Разница в доле выполненных домашек по классам: рост в 5–9, спад в 10–11")


def main_chart():
    x0, unit, top, step = 560, 50, 64, 96
    X = lambda v: x0 + v * unit
    bottom = top + 3 * step
    out = [text(0, 22, "Метрика", 16, fill=MUTED), text(368, 22, "Без достижений", 16, "end", fill=MUTED),
           text(508, 22, "С достижениями", 16, "end", fill=MUTED), text(x0, 22, "Разница, процентных пунктов", 16, fill=MUTED),
           line(0, 38, 1136, 38, AXIS)]
    for v in range(0, 11, 2):
        out += [line(X(v), 38, X(v), bottom, AXIS if v == 0 else GRID), text(X(v), bottom + 24, v, 15, "middle", fill=MUTED)]
    for i, (k, name) in enumerate(METRICS.items()):
        m, y, thr = R["main"][k], top + step * i + step / 2 - 8, R["threshold"][k] * 100
        out += [text(0, y + 7, name, 20, weight=600), text(368, y + 7, pct(m["A"]), 20, "end", fill=MUTED),
                text(508, y + 7, pct(m["B"]), 20, "end", 600),
                line(X(thr), y - 26, X(thr), y + 26, MUTED, 1.5, "6 4"),
                f'<rect x="{X(thr) - 35:.1f}" y="{y + 29:.1f}" width="70" height="19" fill="#fff"/>',  # чтобы сетка не шла через подпись
                text(X(thr), y + 43, f"порог {ru(thr)}", 15, "middle", fill=MUTED),
                line(X(m["low"] * 100), y, X(m["high"] * 100), y, BLUE, 3), dot(X(m["diff"] * 100), y, BLUE),
                text(X(m["diff"] * 100), y - 17, pp(m["diff"]), 20, "middle", 600)]
        if i:
            out.append(line(0, top + step * i - 8, 508, top + step * i - 8))
    return svg(1136, bottom + 32, "".join(out), "Прирост трёх главных метрик с доверительными интервалами и порогами")


def funnel_chart():
    x0, unit, step, h = 214, 4.4, 108, 24
    out = []
    for i, (name, v) in enumerate(R["funnel"].items()):
        y = i * step + 6
        out.append(text(x0 - 16, y + h + 7, name, 18, "end"))
        for j, (g, color) in enumerate((("A", GRAY), ("B", BLUE))):
            yy = y + j * (h + 2)
            out += [bar(x0, yy, v[g] * unit, h, color), text(x0 + v[g] * unit + 9, yy + 18, ru(v[g], 0) + "%", 17, weight=600 if i == 3 else 400)]
    out.append(line(x0, 0, x0, 4 * step - 46, AXIS))
    return svg(720, 4 * step - 44, "".join(out), "Воронка: вошёл, начал домашку, выполнил хотя бы одну, завершил модуль")


def balance_chart():
    share = pd.crosstab(USERS["grade"], USERS["group"], normalize="columns") * 100
    base, unit, slot, w, x0 = 172, 9.6, 76, 24, 34
    out = []
    for v in (0, 5, 10, 15):
        out += [line(x0, base - v * unit, x0 + 7 * slot, base - v * unit, AXIS if v == 0 else GRID), text(x0 - 10, base - v * unit + 5, v, 15, "end", fill=MUTED)]
    for i, g in enumerate(GRADES):
        x = x0 + i * slot + (slot - 2 * w - 2) / 2
        out += [column(x, base, share.loc[g, "A"] * unit, w, GRAY), column(x + w + 2, base, share.loc[g, "B"] * unit, w, BLUE),
                text(x + w + 1, base + 23, g, 15, "middle", fill=MUTED)]
    return svg(x0 + 7 * slot, base + 30, "".join(out), "Доля каждого класса в группах A и B")


def grades_chart():
    left, w, gap, lo, hi, top, row = 90, 228, 36, -14, 33, 40, 52
    unit = w / (hi - lo)
    bottom = top + 7 * row
    out = [text(0, top + i * row + row / 2 + 6, f"{g} класс", 17) for i, g in enumerate(GRADES)]
    for p, (k, name) in enumerate(METRICS.items()):
        X = lambda v: left + p * (w + gap) + (v - lo) * unit
        out.append(text(X(lo), 20, name, 17, weight=600))
        for v in (-10, 0, 10, 20):
            out += [line(X(v), top, X(v), bottom, AXIS if v == 0 else GRID), text(X(v), bottom + 23, ru(v, 0, v != 0), 15, "middle", fill=MUTED)]
        for i, g in enumerate(GRADES):
            m, y = R["grades"][k][str(g)], top + i * row + row / 2
            sure = CONFIRMED[k][g]
            color = MUTED if not sure else BLUE if m["diff"] > 0 else RED
            out += [line(X(m["low"] * 100), y, X(m["high"] * 100), y, color, 3 if sure else 1.5), dot(X(m["diff"] * 100), y, color, 5.5 if sure else 5, not sure)]
            if sure:
                up = m["diff"] > 0
                out.append(text(X(m["high" if up else "low"] * 100) + (9 if up else -9), y + 6, pp(m["diff"], 0), 17, "start" if up else "end", 600))
    total = left + 3 * w + 2 * gap
    out += [line(0, top + n * row, total, top + n * row, AXIS) for n in (3, 5)]
    return svg(total, bottom + 30, "".join(out), "Эффект по классам для трёх главных метрик")


def policy_chart():
    unit, step, h = 48, 128, 24
    out = []
    for i, (name, (everyone, junior)) in enumerate(R["policy"].items()):
        y = i * step
        out.append(text(0, y + 18, name, 18, weight=600))
        for j, (v, color) in enumerate(((everyone, PALE), (junior, BLUE))):
            yy = y + 30 + j * (h + 2)
            out += [bar(0, yy, v * unit, h, color), text(v * unit + 9, yy + 18, ru(v, 1, True), 17, weight=600 if j else 400)]
        out.append(line(0, y + 25, 0, y + 85, AXIS))
    return svg(590, 3 * step - 40, "".join(out), "Прирост при раскатке на всех и только на 5–9 классы")


# ---------------------------------------------------------------- тексты
N = R["n"]
total = N["A"] + N["B"]
actions = {d: USERS[USERS["grade"] <= 9].groupby("group")[f"active_d{d}"].mean().diff().iloc[-1] for d in (7, 14)}  # B − A по реальным действиям
growth = {k: ru((R["activity"]["B"][k] / R["activity"]["A"][k] - 1) * 100, 0, True) + "%" for k in ("logins", "started", "completed")}


def span(keys, grades):
    """Диапазон прироста по классам, п. п.: «15–20»."""
    values = [R["grades"][k][str(g)]["diff"] * 100 for k in keys for g in grades]
    return f"{min(values):.0f}–{max(values):.0f}"


def decision_rows():
    rows = [("completion_share", "Доля выполненных домашек"), ("module_done", "Завершили модуль<small>наша замена: домашка каждую неделю</small>"),
            ("return_d7", "Вернулись на 7-й день"), ("return_d14", "Вернулись на 14-й день")]
    out = ""
    for k, name in rows:
        cells = ""
        for band in (JUNIOR, SENIOR):
            m = band[k]
            note = "" if m["p_holm"] < 0.05 else '<small>снижение не доказано</small>'
            cells += f'<td><span class="from">{pct(m["A"])}</span><span class="arrow">→</span><b>{pct(m["B"])}</b>{note}</td>'
        out += f"<tr><th>{name}</th>{cells}</tr>"
    return out


def activity_rows():
    names = {"logins": "Входов", "started": "Начато домашек", "completed": "Выполнено домашек"}
    return "".join(f'<tr><th>{name}</th><td class="from">{ru(R["activity"]["A"][k])}</td><td><b>{ru(R["activity"]["B"][k])}</b></td><td>{growth[k]}</td></tr>'
                   for k, name in names.items())


SLIDES = [
    # 1
    ("cover", None, f"""
<div class="cover-text">
  <h1>Система достижений:<br>итоги A/B-теста</h1>
  <p class="lead">Помогает ли геймификация ученикам выполнять домашки и возвращаться на платформу</p>
  <p class="meta">Для продуктовой команды<br>Тест шёл с 4 по 24 мая 2026 года<br>В анализе {ru(total, 0)} учеников 5–11 классов</p>
</div>
<figure>
  <figcaption>Как с достижениями изменилась доля выполненных домашек, процентных пунктов</figcaption>
  {cover_chart()}
</figure>"""),
    # 2
    ("Раскатить достижения на 5–9 классы, для 10–11 доработать", 10, f"""
<table class="decision">
  <thead>
    <tr><td></td><th>{key(BLUE, "5–9 классы: включить")}</th><th>{key(RED, "10–11 классы: не включать")}</th></tr>
    <tr class="sub"><td></td><td>без достижений → с достижениями</td><td>без достижений → с достижениями</td></tr>
  </thead>
  <tbody>{decision_rows()}</tbody>
</table>
<p class="takeaway">В среднем по всем ученикам метрики выросли. Поэтому без разбивки по классам не видно, что старшеклассникам, а это {pct(N["senior_share"], 0)} учеников, стало хуже.</p>"""),
    # 3
    ("Гипотеза: с достижениями ученики чаще доводят учёбу до конца и возвращаются", 2, f"""
<dl class="sheet">
  <dt>Группы</dt>
  <dd class="cols two">
    <div>{key(GRAY, "<b>A — старый интерфейс</b>")}<p>{ru(N["A"], 0)} ученика</p></div>
    <div>{key(BLUE, "<b>B — с достижениями</b>")}<p>{ru(N["B"], 0)} учеников</p></div>
  </dd>
  <dt>Главные метрики</dt>
  <dd class="cols">
    <div><b>Доля выполненных домашек</b><p>Сколько из начатых домашек ученик выполнил</p></div>
    <div><b>Возврат на 7-й день</b><p>У ученика есть отметка о возврате 11 мая</p></div>
    <div><b>Возврат на 14-й день</b><p>У ученика есть отметка о возврате 18 мая</p></div>
  </dd>
  <dt>Завершение модуля</dt>
  <dd>В логах нет события «модуль завершён». Завершившими считаем тех, кто выполнял хотя бы одну домашку в каждую из трёх недель.</dd>
  <dt>Когда раскатываем</dt>
  <dd>Хотя бы одна главная метрика значимо выросла, ни одна не упала, а прирост не меньше порога — наименьшего, который тест способен заметить. Если эффект в классах разный, включаем только там, где рост подтверждён и ничего не ухудшилось.
    <p>Правило записали до сравнения групп. Одно уточнение внесли позже, решение от него не изменилось.</p></dd>
</dl>"""),
    # 4
    ("Тесту можно верить: группы равны и похожи, ботов убрали", 4, f"""
<div class="split trust">
  <section>
    <h3>Кого убрали</h3>
    <table class="sum">
      <tr><td>{ru(total + N["both"] + N["bots"], 0)}</td><th>пользователей в выгрузке</th></tr>
      <tr><td>−{N["both"]}</td><th>записаны сразу в обе группы, и неизвестно, какой интерфейс они видели</th></tr>
      <tr><td>−{N["bots"]}</td><th>ботов: больше 700 событий у каждого, когда у учеников не больше 52, и активность круглые сутки</th></tr>
      <tr class="total"><td>{ru(total, 0)}</td><th>учеников в анализе</th></tr>
    </table>
  </section>
  <section>
    <h3>Похожи ли группы</h3>
    <p class="legend">Доля каждого класса в группе, %{key(GRAY, "A")}{key(BLUE, "B")}</p>
    {balance_chart()}
    <table class="checks">
      <tr><th>Деление 50/50 (SRM): {ru(N["A"], 0)} и {ru(N["B"], 0)}</th><td>p = {ru(R["srm_p"], 2)}</td></tr>
      <tr><th>Состав по классам</th><td>p = {ru(R["balance_p"]["grade"], 2)}</td></tr>
      <tr><th>Даты регистрации</th><td>p = {ru(R["balance_p"]["signup"], 2)}</td></tr>
    </table>
  </section>
</div>
<p class="note">p — вероятность увидеть такое или большее различие, если на самом деле группы одинаковы. Тревожный порог — меньше 0,01.</p>"""),
    # 5
    ("В среднем все три главные метрики выросли больше порога", 7, f"""
{main_chart()}
<div class="cols three notes">
  <p><b>Точка и линия.</b> Разница между группами и её 95% доверительный интервал. У всех трёх метрик p &lt; 0,001, даже с поправкой на три проверки.</p>
  <p><b>Порог (MDE).</b> Наименьший прирост, который такой тест замечает с вероятностью 80%. Своего порога бизнес не задавал.</p>
  <p><b>Слабое место — 7-й день.</b> Интервал начинается с {pp(R["main"]["return_d7"]["low"])}, чуть ниже порога {ru(R["threshold"]["return_d7"] * 100)}: настоящий прирост может быть и меньше.</p>
</div>"""),
    # 6
    (f"С достижениями модуль завершают {ru(R['funnel']['Завершил модуль']['B'], 0)}% учеников вместо {ru(R['funnel']['Завершил модуль']['A'], 0)}%", 6, f"""
<div class="split funnel">
  <section>
    {AB_LEGEND}
    {funnel_chart()}
    <p class="note">% учеников группы, дошедших до шага</p>
  </section>
  <section>
    <h3>В среднем на ученика</h3>
    <table class="plain">
      <thead><tr><td></td><td>A</td><td>B</td><td>разница</td></tr></thead>
      <tbody>{activity_rows()}</tbody>
    </table>
    <p>Домашки начинают все, разница появляется в конце. Доля выполненных выросла не потому, что ученики стали меньше начинать: начинают они тоже больше.</p>
  </section>
</div>"""),
    # 7
    ("Средний рост скрывает спад в 10–11 классах", 8, f"""
<p class="legend"><span>Разница между группами, процентных пунктов (п. п.)</span>{key(BLUE, "рост подтверждён")}{key(RED, "спад подтверждён")}<span class="key hollow"><i></i><span>не подтверждено</span></span></p>
<div class="grades">
  {grades_chart()}
  <div class="side">
    <div style="height:156px"><b>5–7 классы</b><p>Выросло всё: доля выполненных домашек на {span(["completion_share"], (5, 6, 7))} п. п., возврат на {span(["return_d7", "return_d14"], (5, 6, 7))} п. п.</p></div>
    <div style="height:104px"><b>8–9 классы</b><p>Домашек выполняют больше. Рост возврата не подтверждён.</p></div>
    <div style="height:104px"><b>10–11 классы</b><p>Домашек выполняют меньше. Снижение возврата не подтверждено.</p></div>
  </div>
</div>
<p class="note">Линии — 95% доверительные интервалы. «Подтверждено» — p &lt; 0,05 с поправкой на семь классов. Поправка строже: в 9 и 11 классах линия возврата на 7-й день не задевает ноль, но эффект не подтверждён. То, что эффект в классах разный, проверено отдельно: p &lt; 0,001 для каждой метрики.</p>"""),
    # 8
    ("Раскатка только на 5–9 классы даст больше, чем раскатка на всех", 8, f"""
<div class="split policy">
  <section>
    <p class="legend"><span>Прирост среднего показателя по всем ученикам, процентных пунктов</span></p>
    <p class="legend">{key(PALE, "раскатить на всех")}{key(BLUE, "только на 5–9 классы")}</p>
    {policy_chart()}
  </section>
  <section>
    <h3>На каждую 1 000 учеников 5–9 классов</h3>
    <p class="big"><b>+{ru(JUNIOR["return_d7"]["diff"] * 1000, 0)}</b> вернётся на 7-й день</p>
    <p class="big"><b>+{ru(JUNIOR["return_d14"]["diff"] * 1000, 0)}</b> вернётся на 14-й день</p>
    <p class="after">Это по отметкам в логах. По реальным действиям в эти дни прирост меньше: +{ru(actions[7] * 1000, 0)} и +{ru(actions[14] * 1000, 0)}.</p>
    <h3>Почему не включать в 10–11 классах</h3>
    <p>Старшеклассники с достижениями выполняют меньше домашек, реже завершают модуль ({pct(SENIOR["module_done"]["B"], 0)} вместо {pct(SENIOR["module_done"]["A"], 0)}) и дольше идут к первой выполненной домашке: медиана {ru(R["ttv_median_days"]["10–11"][1])} дня вместо {ru(R["ttv_median_days"]["10–11"][0])}.</p>
    <p>Снижение возврата у них не доказано, поэтому по возврату выигрыш менее надёжен, чем по домашкам.</p>
  </section>
</div>"""),
    # 9
    ("Вывод устойчив, но причина спада и точный прирост возврата неизвестны", 9, f"""
<div class="split lists">
  <section>
    <h3>Что проверили: вывод тот же</h3>
    <ul>
      <li><b>Другие определения.</b> Завершение и возврат посчитали ещё несколькими способами, брали и данные без очистки.</li>
      <li><b>Время.</b> Разница в домашках держится все три недели.</li>
      <li><b>Метод расчёта.</b> Интервалы, построенные на 10 000 случайных выборок (bootstrap), почти совпали с основными.</li>
      <li><b>Подглядывание.</b> Результат смотрели один раз, в конце. Ежедневная проверка дала бы {ru(R["peeking"]["daily"], 0)}% ложных находок вместо {ru(R["peeking"]["once"], 0)}%.</li>
    </ul>
  </section>
  <section>
    <h3>Чего не знаем</h3>
    <ul>
      <li><b>Почему старшеклассникам хуже.</b> В логах нет действий с достижениями.</li>
      <li><b>Точный прирост возврата.</b> В 5–9 классах по отметкам он {pp(JUNIOR["return_d7"]["diff"])} и {pp(JUNIOR["return_d14"]["diff"])} п. п., по реальным действиям {pp(actions[7])} и {pp(actions[14])}.</li>
      <li><b>Сколько учеников завершили модуль.</b> Такого события в логах нет, мы взяли замену.</li>
      <li><b>Что будет через несколько месяцев.</b> Тест длился три недели.</li>
    </ul>
  </section>
</div>"""),
    # 10
    ("План: включить в 5–9 классах, для 10–11 готовить новый тест", 10, """
<table class="steps">
  <thead><tr><td></td><td>Что сделать</td><td>Как поймём, что получилось</td></tr></thead>
  <tbody>
    <tr><th>5–9 классы</th><td>Включить достижения. Небольшую часть учеников, например 10%, оставить без них</td><td>Через два-три месяца сравнить обе части: держится ли прирост</td></tr>
    <tr><th>10–11 классы</th><td>Не включать. Узнать у старшеклассников, что им мешает, и изменить механику</td><td>Новый тест только для 10–11 классов</td></tr>
    <tr><th>Данные</th><td>Записывать завершение модуля и действия с достижениями, исправить отметки о возврате</td><td>В следующем тесте завершение и возврат считаем напрямую, без замен</td></tr>
  </tbody>
</table>
<div class="ask">
  <h3>Что нужно от вас</h3>
  <p>Согласовать раскатку на 5–9 классы и назвать прирост, ради которого стоит дорабатывать механику для 10–11.</p>
</div>"""),
]

CSS = """
@page { size: 13.333in 7.5in; margin: 0 }
* { box-sizing: border-box; margin: 0; padding: 0 }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact }
body { font: 400 20px/1.42 "Segoe UI", Arial, sans-serif; color: #1a1a1a; background: #fff }
.slide { position: relative; width: 13.333in; height: 7.5in; padding: 52px 72px 0; overflow: hidden; break-after: page; background: #fff }
.slide:last-child { break-after: auto }
@media screen { body { background: #e4e4e4 } .slide { margin: 24px auto } }
h1 { font-size: 48px; line-height: 1.16; font-weight: 600; letter-spacing: -.015em }
h2 { font-size: 35px; line-height: 1.2; font-weight: 600; letter-spacing: -.01em; text-wrap: balance; margin-bottom: 30px }
p, li, td, th, dd { text-wrap: pretty } .nb { white-space: nowrap }
h3 { font-size: 20px; font-weight: 600; margin-bottom: 14px }
b { font-weight: 600 }
svg { display: block } svg text { font-family: "Segoe UI", Arial, sans-serif }
table { border-collapse: collapse; width: 100% } th { font-weight: 400; text-align: left }
footer { position: absolute; left: 72px; right: 72px; bottom: 24px; display: flex; justify-content: space-between; font-size: 13px; color: #666 }
.note { font-size: 15px; color: #666 }
.key { display: inline-flex; align-items: center; gap: 9px } .key i { width: 13px; height: 13px; border-radius: 3px; flex: none }
.key.hollow i { border-radius: 50%; border: 2px solid #666; background: #fff }
.legend { display: flex; gap: 28px; font-size: 16px; color: #666; margin-bottom: 14px }
.split { display: grid; gap: 64px }
.cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 32px } .cols.two { grid-template-columns: repeat(3, 1fr) }
.from { color: #666 } .arrow { color: #a8a8a8; margin: 0 12px }

.cover { padding: 0 72px; display: grid; grid-template-columns: 500px 574px; gap: 62px; align-items: center }
.cover .lead { font-size: 23px; line-height: 1.4; color: #444; margin: 26px 0 72px }
.cover .meta { font-size: 17px; line-height: 1.6; color: #666 }
.cover figcaption { font-size: 17px; color: #666; margin-bottom: 14px }

.decision th, .decision td { padding: 15px 0; border-top: 1px solid #dcdcdc; vertical-align: middle; font-size: 21px }
.decision thead th { border: 0; font-size: 24px; font-weight: 600; padding: 0 0 2px } .decision thead td { border: 0; padding: 0 }
.decision .sub td { font-size: 16px; color: #666; padding: 0 0 12px }
.decision td:nth-child(1), .decision tbody th { width: 336px } .decision .from { font-size: 25px } .decision td b { font-size: 32px }
.decision small { display: inline-block; font-size: 16px; color: #666; margin-left: 16px } .decision th small { display: block; margin: 0 }
.takeaway { margin-top: 26px; padding-top: 22px; border-top: 1px solid #dcdcdc; font-size: 21px; padding-right: 130px }

.sheet { display: grid; grid-template-columns: 196px 1fr }
.sheet dt, .sheet dd { border-top: 1px solid #dcdcdc; padding: 16px 0 17px } .sheet dt { color: #666; font-size: 18px; padding-top: 18px }
.sheet p { color: #666; font-size: 18px; line-height: 1.38; margin-top: 3px }

.trust { grid-template-columns: 470px 1fr; gap: 72px }
.sum td { width: 112px; font-size: 32px; font-weight: 600; text-align: right; padding: 13px 22px 13px 0; vertical-align: top; line-height: 1.1; font-variant-numeric: tabular-nums; white-space: nowrap }
.sum th { font-size: 18px; line-height: 1.38; padding: 23px 0 13px; vertical-align: top } .sum .total td, .sum .total th { border-top: 1.5px solid #1a1a1a }
.checks { margin-top: 14px } .checks th, .checks td { font-size: 18px; padding: 8px 0; border-top: 1px solid #dcdcdc } .checks td { text-align: right }
.trust + .note { position: absolute; bottom: 58px }

.notes { margin-top: 26px; gap: 40px } .notes p { font-size: 17px; line-height: 1.42 }

.funnel { grid-template-columns: 720px 1fr; gap: 48px } .funnel .note { margin: 12px 0 0 214px }
.plain td, .plain th { padding: 11px 0; border-top: 1px solid #dcdcdc; font-size: 18px } .plain td { text-align: right } .plain thead td { border: 0; padding: 0 0 8px; font-size: 16px; color: #666 } .plain tbody th { white-space: nowrap } .plain td { width: 56px } .plain td:last-child { width: 80px }
.funnel table + p { margin-top: 24px; font-size: 18px }

.grades { display: flex; gap: 32px; margin-bottom: 14px } .side { padding-top: 40px; width: 258px } .side div { padding-top: 14px } .side b { font-size: 18px }
.side p { font-size: 17px; line-height: 1.36; color: #444 }

.policy { grid-template-columns: 590px 1fr; gap: 72px } .policy .legend + .legend { margin-bottom: 24px } .policy section:last-child p { font-size: 18px; margin-bottom: 12px } .policy .after { margin: 12px 0 34px !important }
.policy .big { font-size: 20px !important; margin-bottom: 4px !important } .policy .big b { display: inline-block; min-width: 118px; font-size: 40px; line-height: 1.25 }

.lists { grid-template-columns: 1fr 1fr } .lists ul { list-style: none } .lists li { padding: 15px 0; border-top: 1px solid #dcdcdc; font-size: 19px }

.steps td, .steps th { vertical-align: top; padding: 17px 36px 17px 0; border-top: 1px solid #dcdcdc; font-size: 19px } .steps th { font-weight: 600; width: 190px }
.steps thead td { border: 0; padding: 0 0 10px; font-size: 16px; color: #666 } .steps tbody td { width: 473px }
.ask { margin-top: 24px; padding: 20px 26px 22px; background: #eef4fc } .ask h3 { margin-bottom: 4px } .ask p { font-size: 20px }
"""


def glue(html):
    """Чтобы строки не рвались в неудачных местах: короткие слова, числа с единицами, диапазоны, тире."""
    parts = re.split(r"(<style>.*?</style>|<svg.*?</svg>|<[^>]+>)", html, flags=re.S)
    for i in range(0, len(parts), 2):
        s = parts[i]
        for _ in range(2):
            s = re.sub(r"(?<![А-Яа-яё\w-])([А-Яа-яё]{1,2}) (?=\S)", "\\1\u00a0", s)
        s = re.sub(r"(\d) (?=\d{3}(?!\d))", "\\1\u00a0", s)
        s = re.sub(r"(\d%?) (?=[а-яё])", "\\1\u00a0", s)
        s = s.replace("п. п", "п.\u00a0п").replace(" —", "\u00a0—").replace("p = ", "p\u00a0=\u00a0").replace("p &lt; ", "p\u00a0&lt;\u00a0")
        parts[i] = re.sub(r"\d+–\d+", r'<span class="nb">\g<0></span>', s)
    return "".join(parts)


def build():
    pages = []
    for n, (title, section, body) in enumerate(SLIDES, 1):
        if title == "cover":
            pages.append(f'<section class="slide cover">{body}</section>')
            continue
        foot = f"<footer><span>Расчёт: ноутбук ab_test_analysis.ipynb, раздел {section}</span><span>{n}</span></footer>"
        pages.append(f'<section class="slide"><h2>{title}</h2>{body}{foot}</section>')
    html = f'<!DOCTYPE html>\n<html lang="ru"><head><meta charset="utf-8"><title>Система достижений: итоги A/B-теста</title><style>{CSS}</style></head>\n<body>\n' + "\n".join(pages) + "\n</body></html>\n"
    (HERE / "slides.html").write_text(glue(html), encoding="utf-8")
    print(f"Слайдов: {len(pages)}. Сохранено: presentation/slides.html")


if __name__ == "__main__":
    build()
