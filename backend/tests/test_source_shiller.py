"""Source Robert Shiller (spec macro-dashboard, « Récupération auprès de Robert Shiller »)."""
from datetime import date
from pathlib import Path

import pytest

from app.source_shiller import ShillerFormatError, find_data_url, parse_xls

FIXTURES = Path(__file__).parent / "fixtures" / "shiller"
# Extrait de la page d'accueil : le lien du fichier est protocol-relative et porte un numéro de version.
PAGE = """<html><body><a href="//img1.wsimg.com/blobby/go/abc/downloads/def/Fig3-1.xls?ver=1">Fig</a>
<a data-ux="Link" href="//img1.wsimg.com/blobby/go/abc/downloads/123/ie_data.xls?ver=17&amp;x=1">U.S. Stock Markets</a>
</body></html>"""


def test_data_url_is_read_from_the_home_page():
    # Scénario « Fichier mis à jour » : l'adresse vient de la page, complétée en https.
    assert find_data_url(PAGE) == "https://img1.wsimg.com/blobby/go/abc/downloads/123/ie_data.xls?ver=17&x=1"


def test_page_without_link_is_a_format_error():
    with pytest.raises(ShillerFormatError, match="ie_data.xls"):
        find_data_url("<html><a href='/autre.pdf'>x</a></html>")


def test_parse_reads_price_cape_and_excess_cape_yield():
    data = parse_xls((FIXTURES / "ie_data_sample.xls").read_bytes())
    # 1871 : cours connu, CAPE « NA » ignoré ; le CAPE commence en janvier 1881.
    assert data.price[0] == (date(1871, 1, 1), 4.44)
    assert data.cape[0][0] == date(1881, 1, 1)
    # « 2026.1 » est octobre 2026, pas janvier.
    assert [d for d, _ in data.cape[-3:]] == [date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1)]
    assert data.cape[-1][1] == pytest.approx(39.374, abs=1e-3)
    # Excess CAPE Yield converti en % (0,0113 → 1,13).
    assert data.excess_cape_yield[-1] == (date(2026, 11, 1), pytest.approx(1.128, abs=1e-3))


def test_file_without_cape_column_is_a_format_error():
    # Scénario « Format inattendu ».
    with pytest.raises(ShillerFormatError, match="CAPE"):
        parse_xls((FIXTURES / "ie_data_no_cape.xls").read_bytes())


def test_unreadable_file_is_a_format_error():
    with pytest.raises(ShillerFormatError):
        parse_xls(b"<html>pas un classeur</html>")
