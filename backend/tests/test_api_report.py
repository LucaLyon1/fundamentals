"""POST /api/products/report (spec product-report) : PDF rendu par Chromium, nom du fichier, erreurs 422 et 503."""
import io
import re

from pypdf import PdfReader

from tests.test_api_products import make_client

THREE = ["ASML.AS", "SAP.DE", "MC.PA"]


def report(client, tickers=THREE, status=200, paths=None, **params):
    body = {"tickers": tickers, "params": params, **({"paths": paths} if paths else {})}
    response = client.post("/api/products/report", json=body)
    assert response.status_code == status, response.text[:300]
    return response


def pages(response) -> list[str]:
    """Texte de chaque page, espaces normalisées."""
    return [re.sub(r"\s+", " ", p.extract_text()) for p in PdfReader(io.BytesIO(response.content)).pages]


def test_pdf_du_phoenix(tmp_path):
    # Scénarios « Téléchargement », « Nom d'un Phoenix », « Même coupon ».
    client, _, _ = make_client(tmp_path)
    fair = client.post("/api/products/price", json={"tickers": THREE, "params": {}}).json()["fairCouponPct"]
    response = report(client)
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'attachment; filename="Phoenix_ASML.AS-SAP.DE-MC.PA_2026-12-11.pdf"'
    text = pages(response)
    assert text[0].replace(" ", "").startswith("FUNDAMENTALSStructuredProductsProductAnalyzerReportASML.AS•SAP.DE•MC.PA")
    assert "Autocall Phoenix worst-of sur " in text[0] and "Coupon au pair" not in text[0]  # la garde est seule
    assert f"Coupon au pair {f'{fair:.2f}'.replace('.', ',')} % par an" in " ".join(text)
    assert all(re.search(rf"Page {i} / {len(text)}", t) for i, t in enumerate(text, 1))
    assert "Monte Carlo" not in " ".join(text)
    assert "Backtest historique" in text[-2] and "Avertissement" in text[-1]  # avant-dernière partie


def test_monte_carlo_inclus(tmp_path):
    client, _, _ = make_client(tmp_path)
    text = " ".join(pages(report(client, paths=20000)))
    assert "Simulation sur 20 000 trajectoires" in text


def test_echeancier_long_sur_plusieurs_pages(tmp_path):
    # Scénario « Échéancier long » : Phoenix mensuel de 8 ans, 96 lignes ; l'en-tête de colonnes est répété.
    client, _, _ = make_client(tmp_path)
    text = pages(report(client, maturityMonths=96, observationFrequency="monthly"))
    with_header = [t for t in text if "Probabilité de rappel Probabilité de coupon" in t]
    assert len(text) >= 3 and len(with_header) >= 2


def test_produit_invalide(tmp_path):
    # Scénario « Produit invalide ».
    client, _, _ = make_client(tmp_path)
    detail = report(client, status=422, maturityMonths=120).json()["detail"]
    assert detail[0]["field"] == "maturityMonths"
    assert report(client, status=422, paths=1234).json()["detail"][0]["field"] == "paths"
    bad = client.post("/api/products/report", json={"tickers": THREE, "params": {}, "horizon": 7})
    assert bad.status_code == 422 and bad.json()["detail"][0]["field"] == "horizon"
    assert report(client, tickers=[], status=422).json()["detail"] == "Produit impossible à calculer : aucun sous-jacent"


def test_navigateur_absent(tmp_path, monkeypatch):
    # Scénario « Navigateur de rendu absent » : aucun Chromium dans le dossier des navigateurs de Playwright.
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "vide"))
    client, _, _ = make_client(tmp_path)
    detail = report(client, status=503).json()["detail"]
    assert detail.startswith("Génération du PDF indisponible : Chromium introuvable")
    assert "playwright install --only-shell chromium" in detail


def test_pdf_d_un_phoenix_sur_un_indice(tmp_path):
    # Scénario « Fiche d'un indice » : le PDF est généré, dividende saisi dans la grille.
    client, _, _ = make_client(tmp_path)
    text = " ".join(pages(report(client, ["^STOXX50E", "HO.PA"], dividends={"^STOXX50E": 5})))
    assert "Dividende retenu · ^STOXX50E 5,00 % (saisi)" in text
