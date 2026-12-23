"""Rapport PDF d'un produit de l'onglet Structuration (spec product-report).

Les chiffres viennent du service de produit (même simulation de référence que l'écran) ; le gabarit HTML
`templates/product_report.html` est rendu en PDF par Chromium sans interface (Playwright, design, décision 1).
"""
from datetime import date
from zoneinfo import ZoneInfo
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from app.product_service import ReportParts
from app.report_charts import (PATH_OUTCOMES, backtest_svg, histogram_svg, path_outcome, paths_svg, payoff_svg,
                               schedule_svg)
from app.structurer import (
    ARCHETYPE_LABELS, FIELD_LABELS, MEASURES, final_autocall_level, observation_months, payoff, term_value,
)

INSTALL = "python -m playwright install --only-shell chromium"
MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
FULL_MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
               "novembre", "décembre")
FILE_ARCHETYPES = {"autocall_phoenix": "Phoenix", "athena": "Athena", "barrier_reverse_convertible": "ReverseConvertible",
                   "capital_protected_note": "CapitalProtege", "shark_fin": "SharkFin",
                   "discount_certificate": "Discount", "bonus_certificate": "Bonus"}
TITLE_MODES = {"worst_of": " worst-of", "best_of": " best-of", "equally_weighted": " équipondéré", "single": ""}
MARKETS = {"europe": "Europe", "us": "États-Unis", "asia": "Asie"}
METHODS = {"daily": "rendements quotidiens", "weekly": "rendements hebdomadaires"}
PROFILE_LABELS = {"prudent": "Prudent", "balanced": "Équilibré", "aggressive": "Agressif"}
NBSP, THIN = "\u00a0", "\u202f"
PARIS = ZoneInfo("Europe/Paris")
TERM_FIELDS = ("basket_mode", "maturity_months", "observation_frequency", "autocall_barrier_pct",
               "autocall_step_down_pct", "autocall_step_down_frequency", "coupon_barrier_pct", "memory_coupon",
               "protection_barrier_pct", "barrier_observation", "capital_protection_floor_pct",
               "knock_out_barrier_pct", "rebate_pct", "bonus_level_pct", "cap_pct")

_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)


class ReportUnavailable(Exception):
    """Le navigateur qui rend les PDF est introuvable."""


# --- Formats (ceux de l'écran : virgule décimale, espace fine des milliers, espace insécable avant %) -----------------

def num(v: float | None, decimals: int = 1, signed: bool = False) -> str:
    if v is None:
        return "—"
    text = f"{v:{'+' if signed else ''},.{decimals}f}".replace(",", THIN).replace(".", ",").replace("-", "−")
    return text


def pct(v: float | None, decimals: int = 1, signed: bool = False) -> str:
    return "—" if v is None else f"{num(v, decimals, signed)}{NBSP}%"


def level(v: float | None) -> str:
    """Barrière : sans décimale si elle est entière."""
    return "—" if v is None else pct(v, 0 if float(v).is_integer() else 1)


def long_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def full_date(d: date) -> str:
    """« 11 décembre 2026 », pour la page de garde."""
    return f"{d.day} {FULL_MONTHS[d.month - 1]} {d.year}"


def maturity_label(months: int) -> str:
    """« 3 ans », « 18 mois »."""
    return f"{months // 12} an{'s' if months >= 24 else ''}" if months % 12 == 0 else f"{months} mois"


def life(years: float) -> str:
    """« 1,4 an (17 mois) », comme le Diagnostic."""
    return f"{num(years, 1)} an{'s' if years >= 2 else ''} ({round(years * 12)} mois)"


_env.filters.update(num=num, pct=pct, level=level, long_date=long_date, full_date=full_date, life=life)


# --- Contenu ------------------------------------------------------------------------------------------------------

def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} et {names[-1]}"


def generated_on(parts: ReportParts) -> date:
    """Date de génération, à Paris."""
    return parts.generated_at.astimezone(PARIS).date()


def title(parts: ReportParts) -> str:
    """« Autocall Phoenix worst-of sur ASML Holding N.V. et SAP SE »."""
    terms = parts.price.terms
    return (f"{ARCHETYPE_LABELS[terms.archetype]}{TITLE_MODES[terms.basket_mode]} sur "
            f"{_names([u.name for u in parts.price.underlyings])}")


def file_name(parts: ReportParts) -> str:
    """`Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf` : sans espace ni accent."""
    tickers = "-".join(u.ticker for u in parts.price.underlyings)
    return f"{FILE_ARCHETYPES[parts.price.terms.archetype]}_{tickers}_{generated_on(parts).isoformat()}.pdf"


def cover_terms(parts: ReportParts) -> str:
    """Ligne des termes de la garde : « 3 ans | Trimestrielle | Rappel 100 % | Coupon 70 % | Protection 60 % »."""
    terms = parts.price.terms
    items = [maturity_label(terms.maturity_months)]
    if terms.observation_frequency is not None:
        items.append(term_value("observation_frequency", terms.observation_frequency).capitalize())
    if terms.archetype == "bonus_certificate":
        return " | ".join(items + [f"Barrière {level(terms.protection_barrier_pct)}",
                                   f"Bonus {level(terms.bonus_level_pct)}", f"Cap {level(terms.cap_pct)}"])
    if terms.autocall_barrier_pct is not None:
        items.append(f"Rappel {level(terms.autocall_barrier_pct)}")
    if terms.archetype == "autocall_phoenix" and terms.coupon_barrier_pct is not None:
        items.append(f"Coupon {level(terms.coupon_barrier_pct)}")
    if terms.protection_barrier_pct is not None:
        items.append(f"Protection {level(terms.protection_barrier_pct)}")
    elif terms.capital_protection_floor_pct is not None:
        items.append(f"Capital protégé à {level(terms.capital_protection_floor_pct)}")
    if terms.knock_out_barrier_pct is not None:
        items += [f"Désactivation {level(terms.knock_out_barrier_pct)}", f"Rebate {level(terms.rebate_pct)}"]
    if terms.cap_pct is not None:
        items.append(f"Cap {level(terms.cap_pct)}")
    return " | ".join(items)


def capital_risk(terms) -> str:
    """Paragraphe de la perte en capital selon le mécanisme (spec product-report, « Avertissement du rapport »)."""
    measure = MEASURES[terms.archetype]
    if measure == "participation":
        floor = terms.capital_protection_floor_pct
        if floor >= 100:
            return ("À l’échéance, le produit rembourse au moins le nominal, hors défaut de l’émetteur. Une revente "
                    "avant l’échéance se fait au prix du marché et peut entraîner une perte en capital.")
        return (f"À l’échéance, le produit rembourse au moins {level(floor)} du nominal, hors défaut de l’émetteur : "
                f"l’investisseur peut perdre jusqu’à {level(100 - floor)} du capital investi, et davantage en cas de "
                "revente avant l’échéance.")
    if measure == "price":
        return ("Le remboursement suit la performance du sous-jacent retenu, plafonnée au cap"
                + (", sans bonus si la barrière a été touchée" if terms.archetype == "bonus_certificate" else "")
                + ". Un remboursement sous le prix d’achat fait perdre tout ou partie du capital investi.")
    return ("Le remboursement dépend de la performance des sous-jacents. Sous la barrière de protection à l’échéance, "
            "l’investisseur subit la baisse du sous-jacent retenu et peut perdre tout ou partie du capital investi.")


def warnings(parts: ReportParts, data_date: date | None) -> list[tuple[str, str]]:
    """Avertissement en paragraphes (spec, « Avertissement du rapport ») : titre en gras, puis le texte."""
    rate = parts.price.rate
    as_of = f", clôtures au {full_date(data_date)}" if data_date else ""
    return [
        ("Document informatif.", "Ce document est fourni à titre d’information. Il ne constitue ni une offre, ni une "
         "sollicitation, ni un conseil en investissement, et ne remplace pas la documentation juridique du produit "
         "(termes définitifs, prospectus, document d’informations clés)."),
        ("Risque de perte en capital.", capital_risk(parts.price.terms)),
        ("Risque de liquidité.", "Une revente avant l’échéance se fait au prix proposé par l’émetteur ou son teneur "
         "de marché, qui peut être nettement inférieur au nominal."),
        ("Risque de crédit de l’émetteur.", "Le remboursement et les coupons dépendent de la solvabilité de "
         "l’émetteur et, le cas échéant, de son garant. Son défaut ou sa mise en résolution peut entraîner la perte "
         "de tout ou partie du capital."),
        ("Limites de la simulation.", "Les chiffres sont simulés, sous l’hypothèse neutre au risque, sur des "
         "paramètres historiques : volatilités et corrélations réalisées, dividendes, taux sans risque. Ils "
         "n’incluent ni la marge de structuration, ni la volatilité implicite, ni les coûts de financement, ni "
         "l’ajustement quanto, et ne sont pas une cotation d’émetteur. Ni les performances passées ni les "
         "simulations ne préjugent des résultats futurs."),
        ("Sources.", f"Cours, dividendes et données des sociétés : Yahoo Finance{as_of}. Objectifs de cours, "
         "recommandations et PEG : consensus des analystes publié par Yahoo Finance."
         + (f" Taux sans risque : {rate.label}." if rate else "")),
        ("Confidentialité.", "Document confidentiel, établi pour son destinataire ; il ne peut être reproduit ni "
         "diffusé sans accord."),
        ("Conseil.", "Avant tout investissement, lisez la documentation du produit et consultez votre conseiller pour "
         "vérifier qu’il convient à votre situation, à vos objectifs et à votre tolérance au risque."),
    ]


DIVIDEND_SOURCES = {"yahoo": "Yahoo", "constituents": "constituants", "override": "saisi", "unknown": "inconnu"}


def _characteristics(parts: ReportParts) -> list[tuple[str, str]]:
    """Tous les paramètres du produit, en clair, les dividendes saisis ou inconnus, puis le coupon de référence."""
    terms, price = parts.price.terms, parts.price
    rows = [("Mécanisme", ARCHETYPE_LABELS[terms.archetype])]
    for name in TERM_FIELDS:
        value = getattr(terms, name)
        if value is None or (name == "autocall_step_down_frequency" and not terms.autocall_step_down_pct):
            continue
        label = "barrière du bonus" if name == "protection_barrier_pct" and terms.archetype == "bonus_certificate" \
            else FIELD_LABELS[name]
        rows.append((label.capitalize(), term_value(name, value)))
    rows += [(f"Dividende retenu · {u.ticker}", f"{pct(u.dividend_yield, 2)} ({DIVIDEND_SOURCES[u.dividend_source]})")
             for u in parts.price.underlyings if u.dividend_source in ("override", "unknown")]
    measure = MEASURES[terms.archetype]
    if measure == "participation":
        return rows + [("Participation au pair", "aucune" if price.fair_participation_pct is None
                        else pct(price.fair_participation_pct, 2))]
    if measure == "price":
        return rows + [("Prix juste", pct(price.fair_price_pct, 2)), price_gap(price.fair_price_pct)]
    fair = "aucun" if price.no_fair_value or price.fair_coupon_pct is None else f"{pct(price.fair_coupon_pct, 2)} par an"
    if terms.coupon_rate_annual_pct is not None:
        rows.append(("Coupon", f"{pct(terms.coupon_rate_annual_pct, 2)} par an"))
        rows.append(("Coupon au pair", fair))
        rows.append(("Valeur au coupon saisi", f"{pct(price.value_at_coupon_pct, 2)} du nominal"))
    else:
        rows.append(("Coupon au pair", fair))
    return rows


def price_gap(price: float) -> tuple[str, str]:
    """Décote (prix sous 100 %) ou prime (au-dessus) d'un certificat."""
    return ("Prime", pct(price - 100, 2)) if price > 100 else ("Décote", pct(100 - price, 2))


def measure_phrase(parts: ReportParts) -> str:
    """Mesure des chiffres simulés : « au coupon au pair », « à la participation au pair », « au prix juste »."""
    measure = MEASURES[parts.price.terms.archetype]
    if measure == "coupon":
        return f"au coupon {'saisi' if parts.price.terms.coupon_rate_annual_pct is not None else 'au pair'}"
    return "à la participation au pair" if measure == "participation" else "au prix juste"


def measure_lead(st) -> str:
    """Mesure au pair d'une simulation, en clair : « coupon au pair 9,21 % par an »."""
    if st.fair_price_pct is not None:
        return f"prix juste {pct(st.fair_price_pct, 2)}"
    if st.fair_participation_pct is not None:
        return f"participation au pair {pct(st.fair_participation_pct, 2)}"
    return "aucun coupon au pair" if st.fair_coupon_pct is None else f"coupon au pair {pct(st.fair_coupon_pct, 2)} par an"


# --- Détails par actif et corrélation (spec product-report) ----------------------------------------------------------
# Tons d'impression : « good », « neutral », « bad », aux seuils de l'application (colorScale.ts, profil du produit).

RANGE_52W, RANGE_4W = 252, 20  # séances


def vol_tone(v: float | None) -> str | None:
    return None if v is None else "good" if v < 25 else "bad" if v > 35 else "neutral"


def peg_tone(v: float | None) -> str | None:
    return None if v is None else "bad" if v <= 0 else "good" if v < 1.5 else "neutral" if v < 2 else "bad"


def upside_tone(v: float | None) -> str | None:
    return None if v is None else "good" if v >= 5 else "neutral" if v > -5 else "bad"


def analyst(score: float | None) -> tuple[str, str] | None:
    """Note moyenne des analystes (1 achat fort à 5 vente forte), en mots et en ton."""
    if score is None:
        return None
    word = ("Achat fort" if score < 1.5 else "Achat" if score < 2.5 else "Conserver" if score < 3.5
            else "Vente" if score < 4.5 else "Vente forte")
    return word, "good" if score < 2.5 else "neutral" if score < 3.5 else "bad"


def _range(closes: list[float], window: int) -> dict | None:
    """Plus bas, dernier cours et plus haut sur `window` séances ; `at` : position du cours, de 0 à 100."""
    if not closes:
        return None
    span = closes[-window:]
    low, high, last = min(span), max(span), closes[-1]
    at = (last - low) / (high - low) * 100 if high > low else 50.0
    return {"low": low, "high": high, "last": last, "at": at,
            "tone": "bad" if at < 100 / 3 else "neutral" if at < 200 / 3 else "good"}


def _average(closes: list[float], window: int) -> dict | None:
    """Moyenne mobile sur `window` séances, et si le cours est dessous."""
    if len(closes) < window:
        return None
    value = sum(closes[-window:]) / window
    return {"window": window, "value": value, "below": closes[-1] < value}


def consensus(snap, last: float | None) -> dict | None:
    """Consensus des analystes d'une action (spec product-report) ; None sans note, ni votes, ni objectif."""
    score = snap.recommendation_score if snap else None
    b = snap.recommendation_breakdown if snap else None
    target = snap.target_price if snap else None
    if score is None and b is None and target is None:
        return None
    votes = []
    if b is not None:
        counts = (("Achat", b.strong_buy + b.buy, "good"), ("Conserver", b.hold, "neutral"),
                  ("Vente", b.sell + b.strong_sell, "bad"))
        total = sum(n for _, n, _ in counts)
        votes = [{"label": label, "n": n, "share": n / total * 100, "tone": tone}
                 for label, n, tone in counts if n] if total else []
    upside = (target / last - 1) * 100 if target and last else None
    return {"opinion": analyst(score), "score": score, "count": snap.analyst_count, "votes": votes,
            "target": target, "upside": upside, "upside_tone": upside_tone(upside)}


def asset_details(parts: ReportParts) -> list[dict]:
    """Fiche de chaque sous-jacent, dans l'ordre du panier."""
    rows = {r.ticker: r for r in parts.analysis.rows} if parts.analysis else {}
    out = []
    for u in parts.price.underlyings:
        closes = [p.close for p in parts.series.get(u.ticker, [])]
        row = rows.get(u.ticker)
        vol30 = row.vol30 if row else None
        out.append({
            "u": u, "range52": _range(closes, RANGE_52W), "range4": _range(closes, RANGE_4W),
            "averages": [a for a in (_average(closes, 20), _average(closes, 50)) if a is not None],
            "vol30": vol30, "vol30_tone": vol_tone(vol30), "vol252_tone": vol_tone(u.vol252),
            "peg_tone": peg_tone(u.peg),
            "consensus": consensus(parts.snapshots.get(u.ticker), u.initial_level) if u.kind != "index" else None,
        })
    return out


CORRELATION_WORDS = ("faible", "modérée", "forte")
CORRELATION_READINGS = {
    True: ("Corrélation faible : chaque valeur peut décrocher seule, le worst-of en est plus risqué.",
           "Corrélation modérée : le worst-of garde une part du risque propre à chaque valeur.",
           "Corrélation forte : les valeurs évoluent ensemble, le worst-of en est moins risqué."),
    False: ("Corrélation faible : bonne diversification du panier.",
            "Corrélation modérée : diversification partielle du panier.",
            "Corrélation forte : les valeurs évoluent ensemble, le panier est peu diversifié."),
}


def _correlation_level(v: float) -> int:
    return 0 if v < 0.3 else 2 if v >= 0.6 else 1


def correlation_pairs(parts: ReportParts) -> dict | None:
    """Carte de chaleur des corrélations (triangle inférieur, sans la diagonale) : chaque paire dans le ton de sa note
    aux seuils du profil, puis la moyenne et sa lecture selon le mode de panier. Pour un worst-of, une corrélation
    faible est un risque ; pour les autres paniers, une diversification."""
    if parts.analysis is None or len(parts.analysis.correlation.tickers) < 2:
        return None
    corr, worst_of = parts.analysis.correlation, parts.price.terms.basket_mode == "worst_of"
    tones = ("bad", "neutral", "good") if worst_of else ("good", "neutral", "bad")
    rows = [{"ticker": corr.tickers[i],
             "cells": [None if corr.matrix[i][j] is None else
                       {"value": corr.matrix[i][j], "tone": tones[_correlation_level(corr.matrix[i][j])]} for j in range(i)]}
            for i in range(1, len(corr.tickers))]
    head = {"columns": corr.tickers[:-1], "rows": rows}
    mean = parts.diagnosis.basket.mean_correlation if parts.diagnosis.basket else None
    if mean is None:
        return {**head, "mean": None, "reading": None, "tone": None}
    k = _correlation_level(mean)
    return {**head, "mean": mean, "reading": CORRELATION_READINGS[worst_of][k], "tone": tones[k]}


# --- Diagnostic du panier : profil et facteurs notés, moyennes du panier, en cartes ---------------------------------

LEVEL_TONES = ("good", "neutral", "bad")
FACTOR_LABELS = {"volatility": "Volatilité 1 an moyenne", "correlation": "Corrélation moyenne", "loss": "Perte en capital"}
FACTOR_WORDS = {"volatility": ("faible", "modérée", "élevée"), "loss": ("faible", "modérée", "élevée"),
                "correlation": ("risque faible", "risque modéré", "risque élevé")}
# Barre de chaque facteur : plage, seuils du profil, ton de chaque zone (une corrélation faible est un risque).
FACTOR_SCALES = {"volatility": (60.0, (25.0, 35.0), ("good", "neutral", "bad")),
                 "correlation": (1.0, (0.3, 0.6), ("bad", "neutral", "good")),
                 "loss": (100.0, (10.0, 25.0), ("good", "neutral", "bad"))}
PROFILE_TONES = {"prudent": "good", "balanced": "neutral", "aggressive": "bad"}


def _share(v: float, top: float) -> float:
    return min(100.0, max(0.0, v / top * 100))


def profile_cards(parts: ReportParts) -> dict | None:
    """Verdict du profil avec ses points, puis chaque facteur noté avec sa barre à trois zones aux seuils du profil."""
    profile = parts.diagnosis.profile
    if profile is None:
        return None
    factors = []
    worst_of = parts.price.terms.basket_mode == "worst_of"
    for f in profile.factors:
        top, (a, b), zones = FACTOR_SCALES[f.id]
        if f.id == "correlation" and not worst_of:
            zones = zones[::-1]  # panier équipondéré : une corrélation forte est le risque
        factors.append({"label": FACTOR_LABELS[f.id], "value": num(f.value, 2) if f.id == "correlation" else pct(f.value),
                        "word": FACTOR_WORDS[f.id][f.level], "tone": LEVEL_TONES[f.level], "zones": zones,
                        "cuts": (_share(a, top), _share(b, top)), "at": _share(f.value, top)})
    return {"label": PROFILE_LABELS[profile.label], "tone": PROFILE_TONES[profile.label], "score": profile.score,
            "max": 2 * len(profile.factors), "factors": factors}


def basket_cards(parts: ReportParts) -> list[dict]:
    """Moyennes du panier ; volatilité et corrélation dans le ton de leur facteur, potentiel dans le sien."""
    basket, profile = parts.diagnosis.basket, parts.diagnosis.profile
    tones = {f.id: LEVEL_TONES[f.level] for f in profile.factors} if profile else {}
    corr_note = (f"{METHODS[basket.correlation_method]}, {basket.correlation_window}" if basket.mean_correlation is not None
                 else "une seule valeur")
    upside_note = f"sur {basket.upside_count} valeur{'s' if basket.upside_count > 1 else ''}" if basket.upside_count < basket.count else "objectifs des analystes"
    return [
        {"label": "Volatilité 1 an moyenne", "value": pct(basket.mean_vol252), "tone": tones.get("volatility"), "note": "équipondérée"},
        {"label": "Corrélation moyenne", "value": num(basket.mean_correlation, 2), "tone": tones.get("correlation"), "note": corr_note},
        {"label": "Dividende moyen", "value": pct(basket.mean_dividend_yield), "tone": None, "note": "rendement du dividende"},
        {"label": "Potentiel moyen", "value": pct(basket.mean_upside_pct, 1, True), "tone": upside_tone(basket.mean_upside_pct),
         "note": upside_note},
        peg_card([u.peg for u in parts.price.underlyings]),
        {"label": "Secteurs", "value": str(len(basket.sectors)), "tone": None, "note": " · ".join(
            [", ".join(basket.sectors)] * bool(basket.sectors)
            + [f"{basket.index_count} indice{'s' if basket.index_count > 1 else ''}"] * bool(basket.index_count)) or "inconnus"},
    ]


def peg_card(pegs: list[float | None]) -> dict:
    """PEG moyen sur les valeurs dont il est connu et positif (un PEG négatif ne se lit pas), comme les suggestions."""
    known = [v for v in pegs if v is not None and v > 0]
    mean = sum(known) / len(known) if known else None
    note = ("aucune valeur" if not known else f"sur {len(known)} valeur{'s' if len(known) > 1 else ''}"
            if len(known) < len(pegs) else "croissance des bénéfices")
    return {"label": "PEG moyen", "value": num(mean, 2), "tone": peg_tone(mean), "note": note}


# --- Mesures du risque worst-of, score et alertes (design, décision 6) --------------------------------------------

SCORE_LEVELS = ("Très faible", "Faible", "Moyen", "Élevé", "Très élevé")
STRESS_ALERT = 5.0  # points de volatilité 30 jours au-dessus de la volatilité 1 an


def recent_stress(vols: list[tuple[float | None, float | None]]) -> float | None:
    """Volatilité 30 jours moyenne moins volatilité 1 an moyenne, en points, sur les valeurs qui ont les deux."""
    both = [(v30, v252) for v30, v252 in vols if v30 is not None and v252 is not None]
    return sum(a - b for a, b in both) / len(both) if both else None


def worst_of_measures(vols: list[tuple[str, float | None]], stress: float | None, worst_below: float,
                      mean_risk: float) -> dict:
    """Volatilité max, dispersion (écart-type autour de la moyenne), stress récent et ratio de danger."""
    known = [(t, v) for t, v in vols if v is not None]
    values = [v for _, v in known]
    mean = sum(values) / len(values) if values else None
    top = max(known, key=lambda tv: tv[1]) if known else None
    return {"max": top[1] if top else None, "max_ticker": top[0] if top else None, "mean": mean,
            "dispersion": (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5 if values else None,
            "stress": stress, "danger": worst_below / mean_risk if mean_risk > 0 else None}


def risk_score(profile) -> dict:
    """Points du profil ramenés à 100, niveau sur 5 par tranches de 20 (100/100 : 5/5)."""
    score = round(profile.score / (2 * len(profile.factors)) * 100)
    level = min(4, score // 20)
    return {"score": score, "level": level + 1, "word": SCORE_LEVELS[level],
            "tone": "good" if level < 2 else "neutral" if level == 2 else "bad"}


def alerts(profile, worst_of: bool, stress: float | None) -> list[dict]:
    """Une alerte par facteur noté élevé, puis pour un stress récent de plus de 5 points."""
    out = []
    for f in profile.factors if profile else []:
        if f.level < 2:
            continue
        if f.id == "volatility":
            out.append((f"Volatilité élevée ({pct(f.value)})", "les sous-jacents bougent fort, la protection est plus "
                        "souvent franchie."))
        elif f.id == "correlation":
            out.append((f"Corrélation faible ({num(f.value, 2)})", "chaque valeur peut décrocher seule, le worst-of en "
                        "est plus risqué.") if worst_of else
                       (f"Corrélation forte ({num(f.value, 2)})", "les valeurs évoluent ensemble, le panier est peu "
                        "diversifié."))
        elif f.id == "loss":
            out.append((f"Perte en capital élevée ({pct(f.value)})", "plus d’une trajectoire sur quatre finit avec une "
                        "perte en capital."))
    if stress is not None and stress > STRESS_ALERT:
        out.append((f"Stress récent ({num(stress, 1, True)} points)", "la volatilité des 30 dernières séances dépasse "
                    "nettement celle de l’année."))
    return [{"label": label, "reading": reading} for label, reading in out]


# --- Résultats simulés : cartes, constat, trajectoires ------------------------------------------------------------

RECALL_READINGS = ("Rappel peu probable", "Rappel incertain", "Rappel probable")
LOSS_WORDS = ("faible", "modérée", "élevée")
OUTCOME_LABELS = {"recalled": "rappelées avant l’échéance", "protected": "à l’échéance, au-dessus de la protection",
                  "loss": "à l’échéance, sous la protection"}
OUTCOME_TONES = {"recalled": "good", "protected": "neutral", "loss": "bad"}


def out_of_ten(p: float) -> str:
    """Une probabilité en clair, comme les constats du Diagnostic : « 7 fois sur 10 »."""
    n = round(p / 10)
    return "moins d’une fois sur 10" if n == 0 else f"{n} fois sur 10"


def recall_level(p: float) -> int:
    """Rappel anticipé : probable à 70 % ou plus, incertain de 40 à 70 %, peu probable dessous."""
    return 2 if p >= 70 else 1 if p >= 40 else 0


def recall_reading(p: float | None) -> str | None:
    return None if p is None else RECALL_READINGS[recall_level(p)]


def loss_level(p: float) -> int:
    """Seuils du facteur « perte en capital » du profil : faible sous 10 %, élevée au-dessus de 25 %."""
    return 0 if p < 10 else 2 if p > 25 else 1


def result_cards(parts: ReportParts) -> list[dict]:
    """Huit cartes des résultats simulés, dans l'ordre du Diagnostic. `bar`, là seulement où sa longueur a un sens :
    remplissage de 0 à 100 % ou partage du rappel et de l'échéance ; `tone` colore la valeur et la barre."""
    st, terms = parts.diagnosis.stats, parts.price.terms
    user = terms.coupon_rate_annual_pct is not None
    months = round(st.expected_life_years * 12)
    cards = [
        {"label": "Durée de vie espérée", "value": f"{num(st.expected_life_years, 1)} an{'s' if st.expected_life_years >= 2 else ''}",
         "note": f"{months} mois sur {terms.maturity_months}"},
        measure_card(st, user),
    ]
    recall = st.early_recall_probability
    if recall is not None:
        k = recall_level(recall)
        cards.append({"label": "Rappel anticipé · échéance", "value": f"{pct(recall)} · {pct(100 - recall)}",
                      "note": RECALL_READINGS[k], "tone": ("bad", "neutral", "good")[k], "bar": {"split": recall}})
    loss = st.loss_probability
    if loss is not None:
        k = loss_level(loss)
        cards.append({"label": "Perte en capital", "value": pct(loss), "note": f"probabilité {LOSS_WORDS[k]}",
                      "tone": ("good", "neutral", "bad")[k], "bar": {"fill": loss}})
    breach = st.protection_breach_probability
    if breach is not None:
        k = loss_level(breach)
        bonus = terms.archetype == "bonus_certificate"
        cards.append({"label": "Barrière du bonus touchée" if bonus else "Protection franchie", "value": pct(breach),
                      "note": "barrière touchée ou finie dessous", "tone": ("good", "neutral", "bad")[k]})
    if st.knock_out_probability is not None:
        cards.append({"label": "Barrière désactivante touchée", "value": pct(st.knock_out_probability),
                      "note": "rebate à la place de la participation"})
    unit = "pour 100 investis au prix juste" if st.fair_price_pct is not None else "en % du nominal"
    cards.append({"label": "Perte moyenne si perte", "value": pct(st.mean_loss_pct), "note": unit})
    if st.coupon_ratio is not None:
        cards.append({"label": "Part des coupons versés", "value": pct(st.coupon_ratio), "note": "sur la durée de vie",
                      "bar": {"fill": st.coupon_ratio}})
    cards.append({"label": "Total remboursé P10 · P50 · P90",
                  "value": f"{pct(st.repayment_p10, 0)} · {pct(st.repayment_p50, 0)} · {pct(st.repayment_p90, 0)}",
                  "note": unit if st.fair_price_pct is not None else
                  "participation comprise, en % du nominal" if st.fair_participation_pct is not None
                  else "coupons compris, en % du nominal"})
    return cards


def measure_card(st, user: bool) -> dict:
    """Carte de la mesure de référence : coupon, participation ou prix juste avec sa décote (sa prime)."""
    if st.fair_price_pct is not None:
        label, value = price_gap(st.fair_price_pct)
        return {"label": "Prix juste", "value": pct(st.fair_price_pct, 2), "note": f"{label.lower()} de {value}"}
    if st.reference_coupon_pct is None:
        return {"label": "Participation au pair", "value": "aucune" if st.fair_participation_pct is None
                else pct(st.fair_participation_pct, 2), "note": "part de la hausse reçue"}
    return {"label": "Coupon saisi" if user else "Coupon au pair",
            "value": f"{pct(st.reference_coupon_pct, 2)} par an" if user or not st.no_fair_value else "aucun",
            "note": "coupon de la simulation"}


def result_finding(parts: ReportParts) -> str | None:
    st = parts.diagnosis.stats
    if st.early_recall_probability is None or st.loss_probability is None:
        return None
    return (f"Rappelé avant l’échéance {out_of_ten(st.early_recall_probability)} ; "
            f"perte en capital {out_of_ten(st.loss_probability)}.")


def benchmark_rows(parts: ReportParts) -> dict | None:
    """Section « Face à des placements simples » (spec report-benchmark) : trois lignes jusqu'à l'échéance, sur une
    échelle commune qui contient le zéro, constat en fréquences sur 10 et note de la simulation neutre au risque."""
    bm = parts.benchmark
    if bm is None:
        return None
    terms, underlyings = parts.price.terms, parts.price.underlyings
    measure = MEASURES[terms.archetype]
    note = measure == "participation"
    user = terms.coupon_rate_annual_pct is not None
    detail = ("participation de " + pct(bm.coupon_pct, 0) if note
              else f"acheté au prix juste de {pct(bm.coupon_pct, 2)}" if measure == "price"
              else f"coupon {'saisi' if user else 'au pair'} de {pct(bm.coupon_pct, 2)} par an")
    rows = [("Ce produit", detail, bm.product),
            (f"Investissement direct dans {underlyings[0].name or underlyings[0].ticker}" if len(underlyings) == 1
             else "Investissement direct dans le panier", "dividendes réinvestis" if len(underlyings) == 1
             else "équipondéré, dividendes réinvestis", bm.direct),
            (f"Compte à terme à {pct(bm.deposit.p50, 2)}", "taux sans risque du produit", bm.deposit)]
    low = min(0.0, *(r.p5 for _, _, r in rows))
    high = max(0.0, *(r.p95 for _, _, r in rows))
    span = (high - low) or 1.0

    def at(v: float) -> float:
        return (v - low) / span * 100

    value = (f"Au coupon saisi, le produit vaut {pct(bm.value_pct)} du nominal, face à 100{NBSP}% pour "
             "l’investissement direct et le compte à terme." if user
             else f"Au prix juste, le produit vaut aussi 100{NBSP}% de son prix d’achat." if measure == "price"
             else f"{'À la participation' if note else 'Au coupon'} au pair, le produit vaut aussi 100{NBSP}% du nominal.")
    return {"rows": [{"label": label, "detail": detail, "row": r, "range": (at(r.p5), at(r.p50), at(r.p95))}
                     for label, detail, r in rows],
            "zero": at(0.0), "low": low, "high": high,
            "horizon": maturity_label(terms.maturity_months),
            "finding": (f"Le produit fait mieux que l’investissement direct {out_of_ten(bm.beats_direct)}, "
                        f"et que le compte à terme {out_of_ten(bm.beats_deposit)}."),
            "value": value}


def path_outcomes(parts: ReportParts) -> list[dict]:
    """Nombre de trajectoires de l'échantillon par issue, pour la légende du graphique."""
    n, protection = len(parts.diagnosis.stats.observations), parts.price.terms.protection_barrier_pct
    if protection is None or not parts.sample or n == 1:
        return []
    counts = {o: 0 for o in PATH_OUTCOMES}
    for p in parts.sample:
        counts[path_outcome(p, n, protection)] += 1
    return [{"id": o, "label": OUTCOME_LABELS[o], "tone": OUTCOME_TONES[o], "count": counts[o]} for o in PATH_OUTCOMES]


def _paths_chart(parts: ReportParts) -> Markup | None:
    terms = parts.price.terms
    if not parts.sample or terms.protection_barrier_pct is None or terms.observation_frequency is None:
        return None
    rows = parts.diagnosis.stats.observations
    call = [None if r.maturity else r.autocall_barrier_pct for r in rows]
    coupon = terms.coupon_barrier_pct if terms.archetype == "autocall_phoenix" else None
    return Markup(paths_svg(parts.sample, observation_months(terms), call, coupon, terms.protection_barrier_pct))


def _barriers(parts: ReportParts) -> list[tuple[str, float]]:
    terms = parts.price.terms
    if terms.archetype == "bonus_certificate":
        return [("Barrière", terms.protection_barrier_pct), ("Bonus", terms.bonus_level_pct), ("Cap", terms.cap_pct)]
    if terms.archetype == "shark_fin":
        return [("Désactivation", terms.knock_out_barrier_pct)]
    if terms.archetype == "discount_certificate":
        return [("Cap", terms.cap_pct)]
    out = [("Protection", terms.protection_barrier_pct)]
    if terms.archetype == "autocall_phoenix":
        out.append(("Coupon", terms.coupon_barrier_pct))
    elif terms.archetype == "athena":
        out.append(("Coupon", final_autocall_level(terms)))  # coupons cumulés payés à l'échéance au-dessus de ce niveau
    return [(label, value) for label, value in out if value is not None]


def backtest_view(parts: ReportParts) -> dict | None:
    """Backtest roulé du rapport : chiffres et courbe de l'écran, ou la raison d'un refus."""
    out = parts.backtest
    if out is None:
        return None
    if out.result is None:
        return {"error": out.error}
    r = out.result
    source = "saisi" if out.reference_source == "user" else "au pair"
    reference = {"price": f"prix payé à chaque roll : {pct(r.reference_pct, 2)} du nominal (prix juste)",
                 "participation": f"participation appliquée : {pct(r.reference_pct, 2)} ({source})",
                 "coupon": f"coupon appliqué : {pct(r.reference_pct, 2)} par an ({source})"}[r.measure]
    return {"r": r, "reference": reference,
            "chart": Markup(backtest_svg(r.product_curve, r.basket_curve, r.rolls, r.crises))}


def report_html(parts: ReportParts) -> str:
    """Page HTML du rapport ; `parts` doit décrire un produit calculable."""
    diagnosis, stats = parts.diagnosis, parts.diagnosis.stats
    terms = parts.price.terms
    dates = [u.initial_date for u in parts.price.underlyings if u.initial_date is not None]
    names = {u.ticker: u.name for u in parts.price.underlyings}
    points = payoff(terms, stats.reference_coupon_pct or 0.0, stats.fair_participation_pct)
    mc = parts.monte_carlo
    data_date = max(dates, default=None)
    rows = {r.ticker: r for r in parts.analysis.rows} if parts.analysis else {}
    stress = recent_stress([(r.vol30, r.vol252) for r in rows.values()])
    risk = diagnosis.risk_worst_of
    measures = worst_of_measures([(u.ticker, u.vol252) for u in parts.price.underlyings], stress,
                                 risk.worst_below_protection_probability, risk.mean_risk) if risk else None
    return _env.get_template("product_report.html").render(
        title=title(parts), generated=generated_on(parts), data_date=data_date, cover_terms=cover_terms(parts),
        tickers=[u.ticker for u in parts.price.underlyings], measures=measures,
        score=risk_score(diagnosis.profile) if diagnosis.profile else None,
        alerts=alerts(diagnosis.profile, terms.basket_mode == "worst_of", stress),
        recall_reading=recall_reading, dividend_sources=DIVIDEND_SOURCES,
        characteristics=_characteristics(parts), underlyings=parts.price.underlyings, markets=MARKETS,
        assets=asset_details(parts), correlation=correlation_pairs(parts),
        basket=diagnosis.basket, method=METHODS[diagnosis.basket.correlation_method],
        profile=diagnosis.profile, profile_label=PROFILE_LABELS[diagnosis.profile.label] if diagnosis.profile else None,
        risk=diagnosis.risk_worst_of, names=names, stats=stats, user_coupon=terms.coupon_rate_annual_pct is not None,
        phoenix=terms.archetype == "autocall_phoenix",
        payoff_chart=Markup(payoff_svg(points, _barriers(parts))),
        profile_cards=profile_cards(parts), basket_cards=basket_cards(parts),
        schedule_chart=Markup(schedule_svg(stats.observations)) if terms.observation_frequency else None,
        measure_phrase=measure_phrase(parts), measure_lead=measure_lead,
        cards=result_cards(parts), finding=result_finding(parts), paths_chart=_paths_chart(parts),
        outcomes=path_outcomes(parts), sample_size=len(parts.sample),
        benchmark=benchmark_rows(parts),
        worst_of=terms.basket_mode == "worst_of" and len(parts.price.underlyings) > 1,
        mc=mc if mc is not None and mc.stats is not None else None, backtest=backtest_view(parts),
        histogram_chart=Markup(histogram_svg(mc.figures.histogram)) if mc is not None and mc.figures else None,
        warnings=warnings(parts, data_date))


def _footer(text: str, generated: date) -> str:
    return ('<div style="width:100%;padding:0 16mm;font:7.5px Arial,Helvetica,sans-serif;color:#444;'
            'display:flex;justify-content:space-between;gap:12px">'
            f'<span>{escape(text)}</span><span>Généré le {long_date(generated)}</span>'
            '<span>Page <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def render_pdf(html: str, footer_title: str, generated: date) -> bytes:
    """PDF A4 portrait, pied de page « titre · date · Page n / N » ; un Chromium lancé par rapport (décision 4)."""
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as e:
        raise ReportUnavailable(f"Playwright n'est pas installé : pip install -e . puis {INSTALL}") from e
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page()
                page.set_content(html, wait_until="load")
                return page.pdf(format="A4", print_background=True, display_header_footer=True,
                                header_template="<span></span>", footer_template=_footer(footer_title, generated),
                                margin={"top": "16mm", "bottom": "18mm", "left": "16mm", "right": "16mm"})
            finally:
                browser.close()
    except Error as e:
        if "Executable doesn't exist" in str(e):
            raise ReportUnavailable(f"Chromium introuvable : lancer « {INSTALL} » dans le venv du backend") from e
        raise


def product_report(parts: ReportParts) -> tuple[bytes, str]:
    """PDF du rapport et son nom de fichier."""
    return render_pdf(report_html(parts), title(parts), generated_on(parts)), file_name(parts)
