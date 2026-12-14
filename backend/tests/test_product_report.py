"""Contenu du rapport PDF (spec product-report) : assemblage des chiffres, graphiques SVG, gabarit HTML, sans Chromium."""
import re

from app.product_diagnosis import HistogramBin
from app.product_report import (_average, _range, analyst, asset_details, basket_cards, correlation_pairs, file_name,
                                peg_tone, profile_cards,
                                out_of_ten, path_outcomes, report_html, result_cards, title, upside_tone,
                                vol_tone)
from app.basket_data import BasketData
from app.cache import Cache
from app.product_service import ProductPriceIn, ProductService
from app.report_charts import histogram_svg, path_outcome, payoff_svg, schedule_svg
from app.structurer import ProductParams, payoff, resolve_terms
from tests.test_api_products import NOW, UNIVERSE, FakeHistory, FakeProfile, make_client

THREE = ["ASML.AS", "SAP.DE", "MC.PA"]
SECTIONS = ["caracteristiques", "diagnostic", "risque-worst-of", "details-par-actif", "resultats", "echeancier",
            "profil-de-remboursement", "monte-carlo", "avertissement"]


def service_of(tmp_path) -> ProductService:
    """Service de produit sur les mêmes données synthétiques que les tests de l'API."""
    data = BasketData(UNIVERSE, Cache(tmp_path / "r.sqlite3"), fetch_history=FakeHistory(), sleep=lambda s: None,
                      clock=lambda: NOW)
    return ProductService(data, fetch_profile=FakeProfile())


def sections(html: str) -> list[str]:
    return re.findall(r'<(?:section|footer) id="([^"]+)"', html)


def test_memes_chiffres_que_le_calcul_et_le_diagnostic(tmp_path):
    # Scénarios « Même coupon » et « Durée de vie ».
    client, _, _ = make_client(tmp_path)
    body = {"tickers": THREE, "params": {}}
    price = client.post("/api/products/price", json=body).json()
    diagnosis = client.post("/api/products/diagnosis", json=body).json()
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    assert parts.price.fair_coupon_pct == price["fairCouponPct"]
    assert parts.diagnosis.stats.expected_life_years == diagnosis["stats"]["expectedLifeYears"]
    assert parts.monte_carlo is None
    html = report_html(parts)
    fair = f"{price['fairCouponPct']:.2f}".replace(".", ",")
    assert f"Coupon au pair</th><td>{fair} % par an" in html
    life = diagnosis["stats"]["expectedLifeYears"]
    years = f"{life:.1f}".replace(".", ",")
    assert re.search(rf'Durée de vie espérée</p>\s*<p class="card-value">{years} ans?</p>\s*'
                     rf'<p class="card-note">{round(life * 12)} mois sur 36</p>', html)


def test_worst_of_avec_monte_carlo_dans_l_ordre(tmp_path):
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE), paths=5000)
    html = report_html(parts)
    assert sections(html) == SECTIONS
    # 5 000 trajectoires : le Monte Carlo reprend exactement la simulation de référence.
    assert parts.monte_carlo.stats.fair_coupon_pct == parts.price.fair_coupon_pct
    assert "Simulation sur <strong>5 000 trajectoires" in html


def test_athena_equiponderee_sans_monte_carlo(tmp_path):
    # Scénario « Panier équipondéré sans Monte Carlo ».
    request = ProductPriceIn(tickers=THREE, params=ProductParams(
        archetype="athena", basket_mode="equally_weighted", maturity_months=96, observation_frequency="monthly",
        autocall_step_down_pct=1, autocall_step_down_frequency="annual"))
    html = report_html(service_of(tmp_path).report_parts(request))
    assert sections(html) == [s for s in SECTIONS if s not in ("risque-worst-of", "monte-carlo")]
    assert "Barrière de coupon" not in html
    assert "Coupon 93 %" in html  # Athena : niveau de rappel prolongé à l'échéance, 100 % moins 7 baisses annuelles d'un point


def test_titre_dates_et_nom_du_fichier(tmp_path):
    # Scénarios « Titre d'un Phoenix » et « Nom d'un Phoenix ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    names = [u.name for u in parts.price.underlyings]
    assert title(parts) == f"Autocall Phoenix worst-of sur {names[0]}, {names[1]} et {names[2]}"
    assert file_name(parts) == "Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf"
    html = report_html(parts)
    assert "Généré le 11 déc. 2026 · Données au 11 déc. 2026" in html


def test_coupon_saisi_et_coupon_au_pair(tmp_path):
    # Scénario « Coupon saisi ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE, params=ProductParams(coupon_rate_annual_pct=8)))
    html = report_html(parts)
    assert "<th scope=\"row\">Coupon</th><td>8,00 % par an</td>" in html
    assert "<th scope=\"row\">Coupon au pair</th>" in html


def test_profil_de_remboursement_svg():
    terms, _ = resolve_terms(ProductParams(), 3)
    svg = payoff_svg(payoff(terms, 8.0, None), [("Protection", 60.0), ("Coupon", 70.0)])
    points = re.search(r'class="payoff" points="([^"]+)"', svg).group(1).split()
    assert len(points) == 71  # −80 % à +60 % par pas de 2
    assert "Protection 60 %" in svg and "Coupon 70 %" in svg
    assert svg.count('class="barrier"') == 2
    assert 'class="payoff-touched"' not in svg  # barrière européenne


def test_histogramme_svg():
    bins = [HistogramBin(low=v, high=v + 5, probability=p) for v, p in ((40, 10.0), (90, 20.0), (100, 50.0), (105, 20.0))]
    svg = histogram_svg(bins)
    assert svg.count("<rect") == 4
    assert svg.count('class="bar is-loss"') == 2


def test_fourchette_et_moyenne_mobile():
    # Scénarios « Position dans la fourchette » et « Cours sous ses moyennes ».
    closes = [float(v) for v in range(1, 61)]  # 1 à 60, dernier cours au plus haut
    r = _range(closes, 20)
    assert (r["low"], r["high"], r["last"], r["at"], r["tone"]) == (41.0, 60.0, 60.0, 100.0, "good")
    assert _range([10.0, 5.0, 7.0], 3)["tone"] == "neutral"  # 40 % de la fourchette : tiers médian
    assert _range([10.0, 5.0, 6.0], 3)["tone"] == "bad"
    assert _range([5.0, 5.0], 2)["at"] == 50.0  # fourchette plate
    assert _range([], 20) is None
    assert _average(closes, 20) == {"window": 20, "value": 50.5, "below": False}
    assert _average(list(reversed(closes)), 50)["below"] is True
    assert _average(closes[:10], 20) is None


def test_tons_des_indicateurs():
    assert [vol_tone(v) for v in (20, 30, 40, None)] == ["good", "neutral", "bad", None]
    assert [peg_tone(v) for v in (-1, 1, 1.8, 3)] == ["bad", "good", "neutral", "bad"]
    assert [upside_tone(v) for v in (10, 0, -10)] == ["good", "neutral", "bad"]
    assert analyst(1.4) == ("Achat fort", "good") and analyst(3.0) == ("Conserver", "neutral")
    assert analyst(4.6) == ("Vente forte", "bad") and analyst(None) is None


def test_fiches_par_actif(tmp_path):
    # Exigence « Détails par actif ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    assets = asset_details(parts)
    assert [a["u"].ticker for a in assets] == THREE
    for a in assets:
        assert a["range52"]["low"] <= a["range52"]["last"] <= a["range52"]["high"]
        assert a["range4"]["high"] - a["range4"]["low"] <= a["range52"]["high"] - a["range52"]["low"]
        assert [m["window"] for m in a["averages"]] == [20, 50]
    html = report_html(parts)
    assert html.count('<article class="asset') == 3
    assert "52 semaines" in html and "4 semaines" in html and "MM20" in html


def test_lecture_de_la_correlation_selon_le_panier(tmp_path):
    # Scénarios « Worst-of peu corrélé » et « Panier équipondéré peu corrélé ».
    service = service_of(tmp_path)
    worst = correlation_pairs(service.report_parts(ProductPriceIn(tickers=THREE)))
    equal = correlation_pairs(service.report_parts(ProductPriceIn(
        tickers=THREE, params=ProductParams(basket_mode="equally_weighted"))))
    cells = lambda c: [x for r in c["rows"] for x in r["cells"]]  # noqa: E731
    assert worst["columns"] == THREE[:2] and [r["ticker"] for r in worst["rows"]] == THREE[1:]
    assert len(cells(worst)) == 3 and worst["mean"] == equal["mean"]
    assert "worst-of" in worst["reading"] and "worst-of" not in equal["reading"]
    flip = {"good": "bad", "bad": "good", "neutral": "neutral"}
    assert [flip[c["tone"]] for c in cells(worst)] == [c["tone"] for c in cells(equal)]
    assert report_html(service.report_parts(ProductPriceIn(tickers=THREE))).count('<td class="n zone-') == 3
    assert correlation_pairs(service.report_parts(ProductPriceIn(tickers=THREE[:1]))) is None
    zones = lambda parts: next(f["zones"] for f in profile_cards(parts)["factors"] if f["label"] == "Corrélation moyenne")  # noqa: E731
    assert zones(service.report_parts(ProductPriceIn(tickers=THREE))) == ("bad", "neutral", "good")
    assert zones(service.report_parts(ProductPriceIn(tickers=THREE, params=ProductParams(basket_mode="equally_weighted")))) \
        == ("good", "neutral", "bad")


def test_cartes_des_resultats_simules(tmp_path):
    # Scénario « Rappel peu probable » : lecture du rappel et ton de la perte, aux seuils du profil.
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    st = parts.diagnosis.stats
    cards = {c["label"]: c for c in result_cards(parts)}
    assert len(cards) == 8
    recall = cards["Rappel anticipé · échéance"]
    k = 2 if st.early_recall_probability >= 70 else 1 if st.early_recall_probability >= 40 else 0
    assert recall["note"] == ("Rappel peu probable", "Rappel incertain", "Rappel probable")[k]
    assert recall["bar"] == {"split": st.early_recall_probability}
    assert cards["Perte en capital"]["tone"] == ("good" if st.loss_probability < 10 else "bad" if st.loss_probability > 25 else "neutral")
    # Une barre seulement là où sa longueur a un sens.
    assert [label for label, c in cards.items() if c.get("bar")] == [
        "Rappel anticipé · échéance", "Perte en capital", "Part des coupons versés"]
    assert [out_of_ten(p) for p in (3, 30.2, 72)] == ["moins d’une fois sur 10", "3 fois sur 10", "7 fois sur 10"]


def test_trajectoires_par_issue(tmp_path):
    # Les trajectoires du rapport sont celles de la simulation de référence, comptées par issue dans la légende.
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE), paths=5000)
    assert parts.sample == parts.monte_carlo.figures.sample  # bloc 0 du Monte Carlo = simulation de référence
    outcomes = path_outcomes(parts)
    assert sum(o["count"] for o in outcomes) == len(parts.sample) == 100
    html = report_html(parts)
    assert html.count('<polyline class="path path-') == 100
    for o in outcomes:
        assert f'{o["count"]} {o["label"]}' in html
    assert path_outcome([90.0, 80.0], 4, 60.0) == "recalled"
    assert path_outcome([90.0, 80.0, 70.0, 65.0], 4, 60.0) == "protected"
    assert path_outcome([90.0, 80.0, 70.0, 55.0], 4, 60.0) == "loss"


def test_diagnostic_du_panier_en_cartes(tmp_path):
    # Exigences « Profil de risque du rapport » et « Indicateurs clés du rapport ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    pc = profile_cards(parts)
    profile = parts.diagnosis.profile
    assert pc["score"] == profile.score and pc["max"] == 2 * len(profile.factors)
    assert [f["label"] for f in pc["factors"]] == ["Volatilité 1 an moyenne", "Corrélation moyenne", "Perte en capital"]
    corr = pc["factors"][1]
    assert corr["zones"] == ("bad", "neutral", "good")  # corrélation faible : risque pour un worst-of
    assert corr["cuts"] == (30.0, 60.0) and 0 <= corr["at"] <= 100
    cards = basket_cards(parts)
    assert [c["label"] for c in cards] == ["Volatilité 1 an moyenne", "Corrélation moyenne", "Dividende moyen", "Potentiel moyen"]
    assert cards[0]["tone"] == pc["factors"][0]["tone"]
    html = report_html(parts)
    assert html.count('class="zone zone-') == 9 and f'<span class="bg-{pc["tone"]}"></span>' in html


def test_echeancier_en_graphique(tmp_path):
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    rows = parts.diagnosis.stats.observations
    svg = schedule_svg(rows)
    assert svg.count('class="sched-recall') == len(rows) == svg.count('class="sched-coupon"')
    assert svg.count('class="sched-recall is-maturity"') == 1
    assert "Échéancier des probabilités" in report_html(parts)
