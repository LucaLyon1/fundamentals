"""Contenu du rapport PDF (spec product-report) : assemblage des chiffres, graphiques SVG, gabarit HTML, sans Chromium."""
import re

import pytest
from dataclasses import replace

from app.product_diagnosis import HistogramBin
from app.product_report import (_average, _range, alerts, analyst, asset_details, basket_cards, benchmark_rows,
                                correlation_pairs, cover_terms, file_name, peg_card, recent_stress, risk_score,
                                worst_of_measures,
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
SECTIONS = ["garde", "details-par-actif", "caracteristiques", "diagnostic", "risque-worst-of", "monte-carlo", "resultats",
            "echeancier", "profil-de-remboursement", "placements-simples", "distribution", "backtest", "avertissement"]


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
    assert sections(html) == [s for s in SECTIONS if s not in ("risque-worst-of", "monte-carlo", "distribution")]
    assert "Barrière de coupon" not in html
    assert "Coupon 93 %" in html  # Athena : niveau de rappel prolongé à l'échéance, 100 % moins 7 baisses annuelles d'un point


def test_titre_dates_et_nom_du_fichier(tmp_path):
    # Scénarios « Titre d'un Phoenix » et « Nom d'un Phoenix ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    names = [u.name for u in parts.price.underlyings]
    assert title(parts) == f"Autocall Phoenix worst-of sur {names[0]}, {names[1]} et {names[2]}"
    assert file_name(parts) == "Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf"
    html = report_html(parts)
    assert '<p class="generated">11 décembre 2026</p>' in html and "Données au 11 décembre 2026" in html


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
    assert [c["label"] for c in cards] == ["Volatilité 1 an moyenne", "Corrélation moyenne", "Dividende moyen", "Potentiel moyen",
                                         "PEG moyen", "Secteurs"]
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


def test_face_a_des_placements_simples(tmp_path):
    # Scénarios « Coupon saisi », « Produit face au panier » et « Libellé d'une valeur seule » (spec report-benchmark).
    service = service_of(tmp_path)
    parts = service.report_parts(ProductPriceIn(tickers=THREE, params=ProductParams(coupon_rate_annual_pct=8)))
    out = benchmark_rows(parts)
    assert [r["label"] for r in out["rows"]] == [
        "Ce produit", "Investissement direct dans le panier",
        f"Compte à terme à {parts.benchmark.deposit.p50:.2f}\u00a0%".replace(".", ",")]
    assert out["rows"][0]["detail"] == "coupon saisi de 8,00\u00a0% par an"
    assert all(0 <= a <= b <= c <= 100 for a, b, c in (r["range"] for r in out["rows"]))
    assert out["low"] <= 0 <= out["high"] and 0 <= out["zero"] <= 100 and out["horizon"] == "3 ans"
    assert parts.benchmark.value_pct == parts.price.value_at_coupon_pct
    value = f"{parts.benchmark.value_pct:.1f}".replace(".", ",")
    assert out["value"] == (f"Au coupon saisi, le produit vaut {value}\u00a0% du nominal, face à 100\u00a0% pour "
                            "l’investissement direct et le compte à terme.")
    odds = replace(parts, benchmark=parts.benchmark.model_copy(update={"beats_direct": 61, "beats_deposit": 83}))
    assert benchmark_rows(odds)["finding"] == ("Le produit fait mieux que l’investissement direct 6 fois sur 10, "
                                               "et que le compte à terme 8 fois sur 10.")
    html = report_html(parts)
    assert html.count('<span class="median"') == 3  # un point par placement
    single = service.report_parts(ProductPriceIn(tickers=THREE[:1]))
    rows = benchmark_rows(single)["rows"]
    assert rows[1]["label"] == f"Investissement direct dans {single.price.underlyings[0].name}"
    assert rows[0]["detail"].startswith("coupon au pair de ")
    assert benchmark_rows(single)["value"] == "Au coupon au pair, le produit vaut aussi 100\u00a0% du nominal."


def test_placements_simples_omis_sans_coupon(tmp_path):
    # Sans coupon saisi ni coupon au pair positif, pas de comparaison.
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    bare = replace(parts, benchmark=None)
    assert benchmark_rows(bare) is None and "placements-simples" not in sections(report_html(bare))


# --- Page de garde, mesures du worst-of, score et alertes, PEG moyen, avertissement -----------------------------

def test_page_de_garde(tmp_path):
    # Scénario « Garde d'un Phoenix » : nom de l'application, titre du rapport, tickers, produit, termes, dates.
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    html = report_html(parts)
    garde = html[html.index('<section id="garde">'):html.index('<section id="caracteristiques">')]
    for text in ("Fundamentals", "Structured Products", "Product Analyzer Report", "ASML.AS • SAP.DE • MC.PA",
                 title(parts), "Confidentiel"):
        assert text in garde
    assert cover_terms(parts) == "3 ans | Trimestrielle | Rappel 100\u00a0% | Coupon 70\u00a0% | Protection 60\u00a0%"


def test_mesures_du_worst_of():
    # Scénario « Mesures d'un Phoenix ».
    m = worst_of_measures([("ASML.AS", 47.0), ("SAP.DE", 42.3), ("MC.PA", 30.2)], 3.1, 69.5, 32.1)
    assert (m["max"], m["max_ticker"]) == (47.0, "ASML.AS")
    assert round(m["mean"], 1) == 39.8 and round(m["dispersion"], 1) == 7.1
    assert round(m["danger"], 1) == 2.2
    assert recent_stress([(50.0, 40.0), (30.0, 30.0), (None, 20.0)]) == 5.0


def test_score_et_alertes():
    # Scénarios « Score d'un produit agressif » et « Alertes ».
    from app.product_diagnosis import product_profile
    profile = product_profile(39.8, 0.04, 56.4, True)
    assert risk_score(profile) == {"score": 100, "level": 5, "word": "Très élevé", "tone": "bad"}
    assert [a["label"] for a in alerts(profile, True, 3.1)] == [
        "Volatilité élevée (39,8\u00a0%)", "Corrélation faible (0,04)", "Perte en capital élevée (56,4\u00a0%)"]
    assert alerts(profile, True, 6.2)[-1]["label"] == "Stress récent (+6,2 points)"
    calm = product_profile(20.0, 0.7, 5.0, True)
    assert alerts(calm, True, None) == [] and risk_score(calm)["word"] == "Très faible"


def test_peg_moyen():
    # Scénario « PEG inconnu » : la moyenne des valeurs connues, « sur 2 valeurs » ; un PEG négatif ne compte pas.
    assert peg_card([1.0, None, 2.0]) == {"label": "PEG moyen", "value": "1,50", "tone": "neutral", "note": "sur 2 valeurs"}
    assert peg_card([1.0, -3.0])["note"] == "sur 1 valeur"
    assert peg_card([None])["value"] == "—"


def test_avertissement_en_paragraphes(tmp_path):
    # Scénario « Avertissement complet » : dernière partie, perte en capital et crédit de l'émetteur.
    html = report_html(service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE)))
    assert sections(html)[-1] == "avertissement"
    tail = html[html.index('<section id="avertissement"'):]
    for lead in ("Document informatif.", "Risque de perte en capital.", "Risque de liquidité.",
                 "Risque de crédit de l’émetteur.", "Limites de la simulation.", "Sources.", "Confidentialité.",
                 "Conseil."):
        assert f"<strong>{lead}</strong>" in tail


# --- Nouveaux mécanismes (change add-product-families) ------------------------------------------------

def plain(text: str) -> str:
    return text.replace("\u00a0", " ").replace("\u202f", " ")


def report_of(tmp_path, tickers=THREE, paths=None, **params):
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=tickers, params=ProductParams(**params)), paths=paths)
    return parts, plain(report_html(parts))


def test_un_rapport_pour_chacun_des_sept_mecanismes(tmp_path):
    words = {"autocall_phoenix": "Phoenix", "athena": "Athena", "barrier_reverse_convertible": "ReverseConvertible",
             "capital_protected_note": "CapitalProtege", "shark_fin": "SharkFin",
             "discount_certificate": "Discount", "bonus_certificate": "Bonus"}
    for archetype, word in words.items():
        parts, html = report_of(tmp_path, paths=5000, archetype=archetype)
        assert parts.price.error is None and file_name(parts).startswith(f"{word}_ASML.AS-SAP.DE-MC.PA_")
        assert "avertissement" in sections(html) and "—" not in cover_terms(parts)


def test_garde_et_nom_d_un_shark_fin(tmp_path):
    parts, html = report_of(tmp_path, ["TTE.PA"], archetype="shark_fin")
    assert plain(cover_terms(parts)) == "2 ans | Capital protégé à 100 % | Désactivation 140 % | Rebate 2 %"
    assert file_name(parts) == "SharkFin_TTE.PA_2026-12-11.pdf"
    assert "Barrière désactivante touchée" in html and "Participation au pair" in html


def test_note_protegee_sans_rappel_ni_trajectoires(tmp_path):
    # Scénarios « Simulation d'un capital protégé » et « Capital protégé à 100 % ».
    parts, html = report_of(tmp_path, paths=5000, archetype="capital_protected_note")
    labels = [c["label"] for c in result_cards(parts)]
    assert "Participation au pair" in labels
    assert not {"Rappel anticipé · échéance", "Protection franchie", "Part des coupons versés"} & set(labels)
    assert "Trajectoires simulées" not in html and "Rappel à la date" not in html and "Rappel peu probable" not in html
    assert "participation au pair" in html and "aucun coupon au pair" not in html
    assert "le produit rembourse au moins le nominal, hors défaut de l’émetteur" in html
    points = payoff(parts.price.terms, 0.0, parts.diagnosis.stats.fair_participation_pct)
    assert points[-1].redemption > 100  # courbe du profil : participation à la hausse


def test_parametres_et_resultats_d_un_discount(tmp_path):
    # Scénario « Prix juste d'un discount ».
    parts, html = report_of(tmp_path, archetype="discount_certificate")
    price = parts.price.fair_price_pct
    assert 0 < price < 100
    fair = f"{price:.2f}".replace(".", ",")
    gap = f"{100 - price:.2f}".replace(".", ",")
    assert f'Prix juste</th><td>{fair} %' in html and f'Décote</th><td>{gap} %' in html
    assert plain(cover_terms(parts)) == "1 an | Cap 100 %"
    assert "pour 100 investis au prix juste" in html
    assert "Un remboursement sous le prix d’achat fait perdre" in html


def test_profil_et_garde_d_un_bonus(tmp_path):
    # Scénario « Profil de remboursement d'un bonus ».
    parts, html = report_of(tmp_path, archetype="bonus_certificate")
    assert plain(cover_terms(parts)) == "2 ans | Barrière 70 % | Bonus 115 % | Cap 130 %"
    assert "Barrière du bonus</th>" in html and "Barrière du bonus touchée" in html
    for label in ("Barrière", "Bonus", "Cap"):
        assert f">{label} " in html  # repères du profil de remboursement
    assert "placements-simples" in sections(html) and "acheté au prix juste" in html


def test_discount_achete_au_prix_juste_dans_la_comparaison():
    # Scénario « Discount acheté au prix juste » : 100 % remboursé pour un prix de 92 % → 108,70 pour 100.
    import numpy as np
    from app.product_diagnosis import benchmark
    from app.structurer import MarketInputs, Paths, cashflows
    terms, _ = resolve_terms(ProductParams(archetype="discount_certificate"), 1)
    sim = Paths(levels=np.array([[1.0]]), touched=np.array([False]), asset_levels=np.array([[[1.0]]]))
    market = MarketInputs(tickers=["A"], vols=[0.2], dividends=[0.0], correlation=[[1]], rate=0.0)
    bm = benchmark(terms, sim, cashflows(terms, sim, 0.0), market, 92.0)
    assert bm.product.p50 == pytest.approx((100 / 92 - 1) * 100)
    assert bm.value_pct == pytest.approx(100 / 92 * 100)


def test_rapport_d_un_indice(tmp_path):
    # Scénarios « Fiche d'un indice », « Panier avec un indice » et « Dividende saisi dans la grille ».
    parts = service_of(tmp_path).report_parts(ProductPriceIn(
        tickers=["^STOXX50E", "HO.PA"], params=ProductParams(dividends={"^STOXX50E": 5})))
    secteurs = basket_cards(parts)[-1]
    assert (secteurs["value"], secteurs["note"]) == ("1", "Industrials · 1 indice")
    html = report_html(parts)
    assert "Dividende retenu · ^STOXX50E" in html and "5,00\xa0% (saisi)" in html
    assert "Dividende retenu · HO.PA" not in html  # dividende Yahoo : pas de ligne dans la grille
    index_card, stock_card = re.findall(r'<article class="asset">(.*?)</article>', html, re.S)
    assert '<span class="tag">Indice</span>' in index_card and "<dt>PEG</dt>" not in index_card
    assert "<dt>Analystes</dt>" not in index_card and "<dt>Potentiel</dt>" not in index_card
    assert "5,00\xa0%</strong> (saisi)" in index_card
    assert "<dt>PEG</dt>" in stock_card and "1,20\xa0%</strong> (Yahoo)" in stock_card


def test_backtest_du_rapport(tmp_path):
    # Scénario « Backtest dans le rapport » : chiffres, courbe avec crises et fins de roll, table des crises.
    from datetime import date
    from app.product_analytics import rolled_backtest
    from app.product_service import BacktestOut
    from tests.test_product_analytics import business_days, terms
    from tests.test_rolled_backtest import flat
    dates = business_days(date(2019, 1, 1), date(2023, 12, 29))
    closes = flat(dates)
    closes[dates.index(date(2020, 2, 20)):dates.index(date(2020, 3, 23)) + 1] = 55.0
    closes[dates.index(date(2020, 3, 24)):] = 90.0
    t = terms(1, archetype="barrier_reverse_convertible", barrier_observation="american")
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    parts.backtest = BacktestOut(terms=t, result=rolled_backtest(t, dates, closes, 5.0, "max"), reference_source="fair")
    html = report_html(parts)
    section = html[html.index('id="backtest"'):html.index('id="avertissement"')]
    assert "100 → 110,0" in section and "coupon appliqué : 5,00\u00a0% par an (au pair)" in section
    assert "Pertes en crise</dt><dd>1 sur 2" in section and "1,0 an (12 mois)" in section
    assert section.count('class="crisis"') == 2 and ">Covid</text>" in section
    assert section.count('class="end end-loss"') == 1 and "Crises traversées" in section
    assert "<td>Covid-19</td>" in section and "biais du survivant" in section


def test_backtest_refuse_dans_le_rapport(tmp_path):
    # Historique synthétique de trois ans : aucun roll terminé, la raison remplace les chiffres.
    html = report_html(service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE)))
    assert "Backtest impossible : historique commun trop court pour le backtest" in html


def snapshot(**kw):
    from app.models import StockSnapshot
    return StockSnapshot(ticker="ASML.AS", name="ASML", indices=[], data_status="ok", **kw)


def test_consensus_d_une_action_couverte():
    # Scénario « Action couverte ».
    from app.models import Breakdown
    from app.product_report import consensus
    c = consensus(snapshot(recommendation_score=1.8, analyst_count=32, target_price=820.0,
                           recommendation_breakdown=Breakdown(strong_buy=10, buy=14, hold=6, sell=2, strong_sell=0)), 700.0)
    assert c["opinion"] == ("Achat", "good") and c["count"] == 32
    assert [(v["label"], v["n"], v["tone"]) for v in c["votes"]] == [("Achat", 24, "good"), ("Conserver", 6, "neutral"),
                                                                    ("Vente", 2, "bad")]
    assert c["upside"] == pytest.approx(17.142857) and c["upside_tone"] == "good"


def test_consensus_incomplet():
    # Scénarios « Sans couverture » et « Objectif manquant ».
    from app.models import Breakdown
    from app.product_report import consensus
    assert consensus(snapshot(), 700.0) is None and consensus(None, 700.0) is None
    c = consensus(snapshot(recommendation_score=2.6, recommendation_breakdown=Breakdown(
        strong_buy=0, buy=3, hold=5, sell=0, strong_sell=0)), 700.0)
    assert c["target"] is None and c["upside"] is None and [v["label"] for v in c["votes"]] == ["Achat", "Conserver"]


def test_bloc_de_consensus_dans_les_fiches(tmp_path):
    # Scénarios « Plus de note en ligne », « Source du consensus », et fiches juste après la page de garde.
    from app.models import Breakdown
    parts = service_of(tmp_path).report_parts(ProductPriceIn(tickers=THREE))
    parts.snapshots = {"ASML.AS": snapshot(recommendation_score=1.8, analyst_count=32, target_price=820.0,
                                           recommendation_breakdown=Breakdown(strong_buy=10, buy=14, hold=6, sell=2,
                                                                              strong_sell=0))}
    html = report_html(parts)
    fiches = html[html.index('id="details-par-actif"'):html.index('id="caracteristiques"')]
    assert fiches.count('class="consensus"') == 3 and fiches.count("Pas de couverture d’analystes") == 2
    assert "Achat</strong> · 1,8 / 5 · 32 analystes" in fiches and ">24</span>" in fiches
    assert "<dt>Analystes</dt>" not in fiches and "Consensus : Yahoo Finance, au " in fiches
    assert sections(html)[:3] == ["garde", "details-par-actif", "caracteristiques"]
