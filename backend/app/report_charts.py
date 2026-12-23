"""Graphiques SVG du rapport PDF (spec product-report) : profil de remboursement et histogramme du Monte Carlo.

Sans bibliothèque : le style est porté par des classes CSS du gabarit, que la direction artistique pourra reprendre.
"""
import math
from datetime import date
from html import escape

from app.product_analytics import Crisis, CurvePoint, Roll
from app.product_diagnosis import HistogramBin
from app.structurer import PayoffPoint

WIDTH, HEIGHT = 640, 260
PAD = {"top": 24, "right": 16, "bottom": 34, "left": 48}


def _fmt(v: float) -> str:
    return f"{v:g}".replace("-", "−")


def _frame(x0: float, x1: float, y1: float):
    """Échelles d'un repère de `x0` à `x1` en abscisse, de 0 à `y1` en ordonnée."""
    w, h = WIDTH - PAD["left"] - PAD["right"], HEIGHT - PAD["top"] - PAD["bottom"]

    def x(v: float) -> float:
        return round(PAD["left"] + (v - x0) / (x1 - x0) * w, 1)

    def y(v: float) -> float:
        return round(PAD["top"] + (1 - v / y1) * h, 1)
    return x, y


def _svg(label: str, body: list[str]) -> str:
    return (f'<svg class="chart" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{escape(label)}" '
            f'xmlns="http://www.w3.org/2000/svg">' + "".join(body) + "</svg>")


def _y_grid(x, y, x0: float, x1: float, y1: float, step: float) -> list[str]:
    out = []
    v = 0.0
    while v <= y1 + 1e-9:
        out.append(f'<line class="grid" x1="{x(x0)}" x2="{x(x1)}" y1="{y(v)}" y2="{y(v)}"/>'
                   f'<text class="tick" x="{PAD["left"] - 6}" y="{y(v) + 4}" text-anchor="end">{_fmt(round(v))} %</text>')
        v += step
    return out


def payoff_svg(points: list[PayoffPoint], barriers: list[tuple[str, float]]) -> str:
    """Remboursement à l'échéance, dernier coupon compris, selon la performance finale du panier (−80 % à +60 %).
    `barriers` : (libellé, niveau en % du niveau initial), tracées en verticales pointillées."""
    x0, x1 = points[0].performance, points[-1].performance
    top = max(max(p.redemption for p in points), 100.0)
    y1 = 50.0 * (int(top // 50) + 1)
    x, y = _frame(x0, x1, y1)
    body = _y_grid(x, y, x0, x1, y1, 50.0)
    for v in range(int(x0), int(x1) + 1, 20):
        body.append(f'<text class="tick" x="{x(v)}" y="{HEIGHT - PAD["bottom"] + 16}" text-anchor="middle">'
                    f'{"+" if v > 0 else ""}{_fmt(v)} %</text>')
    body.append(f'<text class="axis-label" x="{x(x1)}" y="{HEIGHT - 4}" text-anchor="end">'
                f'Performance finale du panier</text>')
    for i, (label, level) in enumerate(sorted(barriers, key=lambda b: b[1])):
        bx = x(level - 100)
        # Deux barrières proches : la plus basse libellée à gauche de sa ligne, l'autre à droite, sans croiser l'autre.
        left = i == 0 and len(barriers) > 1
        body.append(f'<line class="barrier" x1="{bx}" x2="{bx}" y1="{PAD["top"]}" y2="{y(0)}"/>'
                    f'<text class="barrier-label" x="{bx - 4 if left else bx + 4}" y="{PAD["top"] + 10}" '
                    f'text-anchor="{"end" if left else "start"}">{escape(label)} {_fmt(level)} %</text>')
    line = " ".join(f"{x(p.performance)},{y(p.redemption)}" for p in points)
    body.append(f'<polyline class="payoff" points="{line}"/>')
    touched = [p for p in points if p.redemption_touched is not None]
    if touched:
        line = " ".join(f"{x(p.performance)},{y(p.redemption_touched)}" for p in touched)
        body.append(f'<polyline class="payoff-touched" points="{line}"/>')
    return _svg("Profil de remboursement à l'échéance", body)


def histogram_svg(bins: list[HistogramBin]) -> str:
    """Distribution du total remboursé, en % du nominal ; les classes sous 100 % sont marquées comme pertes."""
    x0, x1 = bins[0].low, bins[-1].high
    top = max(b.probability for b in bins)
    step = 5.0 if top <= 25 else 10.0
    y1 = step * (int(top // step) + 1)
    x, y = _frame(x0, x1, y1)
    body = _y_grid(x, y, x0, x1, y1, step)
    every = max(1, len(bins) // 8)
    for i, b in enumerate(bins):
        left, right = x(b.low) + 1, x(b.high) - 1
        cls = "bar is-loss" if b.high <= 100 else "bar"
        body.append(f'<rect class="{cls}" x="{left}" y="{y(b.probability)}" width="{round(max(right - left, 0.5), 1)}" '
                    f'height="{round(y(0) - y(b.probability), 1)}"/>')
        if i % every == 0:
            body.append(f'<text class="tick" x="{x(b.low)}" y="{HEIGHT - PAD["bottom"] + 16}" text-anchor="middle">'
                        f'{_fmt(b.low)} %</text>')
    body.append(f'<text class="axis-label" x="{x(x1)}" y="{HEIGHT - 4}" text-anchor="end">'
                f'Total remboursé, en % du nominal</text>')
    return _svg("Distribution du total remboursé", body)


PATH_OUTCOMES = ("recalled", "protected", "loss")


def path_outcome(path: list[float], observations: int, protection: float) -> str:
    """Issue d'une trajectoire : rappelée avant l'échéance, ou à l'échéance au-dessus ou sous la protection."""
    if len(path) < observations:
        return "recalled"
    return "protected" if path[-1] >= protection else "loss"


def paths_svg(sample: list[list[float]], months: list[int], call: list[float | None], coupon: float | None,
              protection: float) -> str:
    """Trajectoires du panier (niveau en % du niveau initial), arrêtées à leur fin de vie et colorées selon leur issue ;
    barrière de rappel en marches, barrières de coupon et de protection en horizontales."""
    levels = sorted(v for p in sample for v in p)
    marks = [100.0, protection, *(c for c in call if c is not None), *([coupon] if coupon is not None else [])]
    lo_raw = min(levels[int(0.01 * (len(levels) - 1))] if levels else 100.0, *marks)
    hi_raw = max(levels[int(0.99 * (len(levels) - 1))] if levels else 100.0, *marks)
    lo, hi = 20 * int(lo_raw // 20), 20 * (int(hi_raw // 20) + 1)
    w, h = WIDTH - PAD["left"] - PAD["right"], HEIGHT - PAD["top"] - PAD["bottom"]
    maturity = months[-1]

    def x(m: float) -> float:
        return round(PAD["left"] + m / maturity * w, 1)

    def y(v: float) -> float:
        return round(PAD["top"] + (1 - (min(max(v, lo), hi) - lo) / (hi - lo)) * h, 1)

    body = [f'<defs><clipPath id="paths-clip"><rect x="{PAD["left"]}" y="{PAD["top"]}" width="{w}" height="{h}"/>'
            f'</clipPath></defs>']
    for v in range(lo, hi + 1, 20):
        body.append(f'<line class="grid" x1="{x(0)}" x2="{x(maturity)}" y1="{y(v)}" y2="{y(v)}"/>'
                    f'<text class="tick" x="{PAD["left"] - 6}" y="{y(v) + 4}" text-anchor="end">{v} %</text>')
    every = max(1, -(-len(months) // 8))
    for m in [0, *months[len(months) - 1::-every][::-1]]:
        body.append(f'<text class="tick" x="{x(m)}" y="{HEIGHT - PAD["bottom"] + 16}" text-anchor="middle">{m}</text>')
    body.append(f'<text class="axis-label" x="{x(maturity)}" y="{HEIGHT - 4}" text-anchor="end">Mois</text>')
    body.append('<g clip-path="url(#paths-clip)">')
    # Les pertes en dernier : elles restent lisibles par-dessus les trajectoires rappelées.
    for outcome in PATH_OUTCOMES:
        for p in sample:
            if path_outcome(p, len(months), protection) != outcome:
                continue
            points = " ".join(f"{x(m)},{y(v)}" for m, v in zip([0, *months], [100.0, *p]))
            body.append(f'<polyline class="path path-{outcome}" points="{points}"/>')
    body.append("</g>")
    steps = []
    for k, level in enumerate(call):
        if level is not None:
            steps.append(f"M{x(months[k - 1] if k else 0)},{y(level)}H{x(months[k])}")
    if steps:
        body.append(f'<path class="limit limit-call" d="{"".join(steps)}"/>')
    labels = [("Rappel", next((c for c in call if c is not None), None), "call")]
    if coupon is not None:
        body.append(f'<line class="limit limit-coupon" x1="{x(0)}" x2="{x(maturity)}" y1="{y(coupon)}" y2="{y(coupon)}"/>')
        labels.append(("Coupon", coupon, "coupon"))
    body.append(f'<line class="limit limit-protection" x1="{x(0)}" x2="{x(maturity)}" y1="{y(protection)}" '
                f'y2="{y(protection)}"/>')
    labels.append(("Protection", protection, "protection"))
    for text, level, cls in labels:
        if level is not None and not (cls == "coupon" and level == labels[0][1]):
            body.append(f'<text class="limit-label limit-label-{cls}" x="{x(maturity) - 2}" y="{y(level) - 3}" '
                        f'text-anchor="end">{text} {_fmt(level)} %</text>')
    return _svg(f"{len(sample)} trajectoires du panier face aux barrières", body)


def schedule_svg(rows) -> str:
    """Échéancier en barres groupées sur 0 à 100 %, comme le Diagnostic : à chaque observation, probabilité de rappel
    puis de coupon ; à l'échéance, la barre de rappel, évidée, est la probabilité d'y arriver, avec son chiffre."""
    n = len(rows)
    x0, x1 = 0.0, float(n)
    x, y = _frame(x0, x1, 100.0)
    body = _y_grid(x, y, x0, x1, 100.0, 25.0)
    band = x(1) - x(0)
    bar = round(max(1.0, min(14.0, band * 0.34)), 1)
    gap = 2 if band > 8 else 0
    every = max(1, -(-n // 12))
    for i, r in enumerate(rows):
        center = (x(i) + x(i + 1)) / 2
        for left, v, cls in ((center - bar - gap / 2, r.recall_probability, "sched-recall" + (" is-maturity" if r.maturity else "")),
                             (center + gap / 2, r.coupon_probability, "sched-coupon")):
            v = v or 0.0
            body.append(f'<rect class="{cls}" x="{round(left, 1)}" y="{y(v)}" width="{bar}" height="{round(y(0) - y(v), 1)}"/>')
        if (n - 1 - i) % every == 0:
            body.append(f'<text class="tick" x="{round(center, 1)}" y="{HEIGHT - PAD["bottom"] + 16}" '
                        f'text-anchor="middle">{r.month}</text>')
        if r.maturity and r.recall_probability is not None:
            body.append(f'<text class="value-label" x="{round(center - gap / 2 - bar / 2, 1)}" y="{y(r.recall_probability) - 5}" '
                        f'text-anchor="middle">{_fmt(round(r.recall_probability, 1)).replace(".", ",")} %</text>')
    body.append(f'<line class="baseline" x1="{x(0)}" x2="{x(x1)}" y1="{y(0)}" y2="{y(0)}"/>')
    body.append(f'<text class="axis-label" x="{x(x1)}" y="{HEIGHT - 4}" text-anchor="end">Mois</text>')
    return _svg("Échéancier des probabilités de rappel et de coupon", body)


CRISIS_SHORT = {"Crise financière": "Crise 2008", "Crise de la dette européenne": "Dette euro", "Covid-19": "Covid",
                "Inflation et hausse des taux": "Taux 2022"}


def backtest_svg(product: list[CurvePoint], basket: list[CurvePoint], rolls: list[Roll], crises: list[Crisis]) -> str:
    """Valeur du produit roulé en paliers face au panier détenu, base 100, échelle logarithmique (comme l'écran),
    crises en bandes, un point par fin de roll coloré selon l'issue."""
    t0, t1 = basket[0].date.toordinal(), basket[-1].date.toordinal()
    values = [p.value for p in product] + [p.value for p in basket] + [100.0]
    lo, hi = min(values) * 0.95, max(values) * 1.05
    if hi / lo >= 4:
        ticks = [m * 10 ** k for k in range(6) for m in (1, 2, 5) if lo <= m * 10 ** k <= hi]
    else:
        step = next(s for s in (5, 10, 20, 25, 50, 100, 200) if (hi - lo) / s <= 6)
        ticks = [v for v in range(int(lo // step + 1) * step, int(hi) + 1, step)]
    w, h = WIDTH - PAD["left"] - PAD["right"], HEIGHT - PAD["top"] - PAD["bottom"]

    def x(d) -> float:
        return round(PAD["left"] + (d.toordinal() - t0) / max(t1 - t0, 1) * w, 1)

    def y(v: float) -> float:
        return round(PAD["top"] + (1 - (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo))) * h, 1)

    body = []
    for c in crises:
        left, right = x(c.start), max(x(c.end), x(c.start) + 2)
        body.append(f'<rect class="crisis" x="{left}" y="{PAD["top"]}" width="{round(right - left, 1)}" height="{h}"/>'
                    f'<text class="crisis-label" x="{round((left + right) / 2, 1)}" y="{PAD["top"] - 4}" '
                    f'text-anchor="middle">{escape(CRISIS_SHORT.get(c.name, c.name))}</text>')
    for v in ticks:
        body.append(f'<line class="grid" x1="{PAD["left"]}" x2="{WIDTH - PAD["right"]}" y1="{y(v)}" y2="{y(v)}"/>'
                    f'<text class="tick" x="{PAD["left"] - 6}" y="{y(v) + 4}" text-anchor="end">'
                    f'{f"{v:,.0f}".replace(",", " ")}</text>')
    first, last = basket[0].date.year, basket[-1].date.year
    every = max(1, math.ceil((last - first) / 10))
    for year in range(last, first, -every):
        body.append(f'<text class="tick" x="{x(date(year, 1, 1))}" y="{HEIGHT - PAD["bottom"] + 16}" '
                    f'text-anchor="middle">{year}</text>')
    body.append(f'<line class="nominal" x1="{PAD["left"]}" x2="{WIDTH - PAD["right"]}" y1="{y(100)}" y2="{y(100)}"/>')
    thinned = basket[::5] + ([basket[-1]] if (len(basket) - 1) % 5 else [])  # une séance sur cinq suffit à l'impression
    body.append('<polyline class="value-basket" points="' + " ".join(f"{x(p.date)},{y(p.value)}" for p in thinned) + '"/>')
    steps = "".join((f"H{x(p.date)}V{y(p.value)}" if i else f"M{x(p.date)},{y(p.value)}") for i, p in enumerate(product))
    body.append(f'<path class="value-product" d="{steps}"/>')
    for r in rolls:
        if r.end is not None and r.value is not None:
            body.append(f'<circle class="end end-{r.outcome}" cx="{x(r.end)}" cy="{y(r.value)}" r="2.8"/>')
    return _svg("Valeur du produit roulé face au panier détenu", body)
