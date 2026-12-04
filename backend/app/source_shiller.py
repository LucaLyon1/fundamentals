"""Source Robert Shiller (shillerdata.com) : seul module qui appelle ce site (spec macro-dashboard).

- `download_page()` et `download_file(url)` récupèrent la page d'accueil, puis le fichier `ie_data.xls`, dont
  l'adresse change à chaque publication : `find_data_url(html)` la lit sur la page.
- `parse_xls(content)` est pure : elle extrait le cours mensuel du S&P 500, le CAPE et l'Excess CAPE Yield.
"""
import html
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date

import xlrd

HOME_URL = "https://shillerdata.com/"
# User-agent générique, comme pour FRED : aucune information sur l'utilisateur.
USER_AGENT = "fundamentals-macro/1.0"
TIMEOUT = 60  # secondes : le fichier fait environ 1,6 Mo

Observation = tuple[date, float]


class ShillerTransientError(Exception):
    """Limitation de débit, erreur serveur ou réseau : justifie une nouvelle tentative."""


class ShillerFormatError(Exception):
    """Page sans lien vers le fichier, ou fichier sans les colonnes attendues : inutile de réessayer."""


@dataclass(frozen=True)
class ShillerData:
    """Observations mensuelles, datées du 1er du mois, dans l'ordre chronologique."""
    price: list[Observation]  # cours moyen du mois du S&P 500
    cape: list[Observation]
    excess_cape_yield: list[Observation]  # en %


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 429 or exc.code >= 500:
            raise ShillerTransientError(f"{url} : HTTP {exc.code}") from exc
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ShillerTransientError(f"{url} : {exc!r}") from exc


def download_page() -> str:
    return _get(HOME_URL).decode("utf-8", errors="replace")


def download_file(url: str) -> bytes:
    return _get(url)


def find_data_url(page: str) -> str:
    """Adresse absolue du premier lien vers `ie_data.xls` de la page d'accueil."""
    match = re.search(r"""href=["']([^"']*ie_data\.xls[^"']*)["']""", page, re.IGNORECASE)
    if match is None:
        raise ShillerFormatError("aucun lien vers ie_data.xls sur la page d'accueil")
    url = html.unescape(match.group(1))
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return HOME_URL.rstrip("/") + url
    return url


def _month(value) -> date | None:
    """`1871.01` est janvier 1871 ; `2026.1` est octobre 2026 : la date se lit avec deux décimales."""
    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r"\d{4}\.\d{1,2}", value):
            return None
        value = float(value)
    if not isinstance(value, float):
        return None
    year, month = f"{value:.2f}".split(".")
    return date(int(year), int(month), 1) if 1 <= int(month) <= 12 else None


def _number(value) -> float | None:
    """Nombre de la cellule ; `NA`, texte et vide donnent `None`."""
    return float(value) if isinstance(value, float) else None


def parse_xls(content: bytes) -> ShillerData:
    try:
        sheet = xlrd.open_workbook(file_contents=content).sheet_by_name("Data")
    except Exception as exc:  # fichier illisible ou sans feuille « Data »
        raise ShillerFormatError(f"fichier illisible : {exc}") from exc
    rows = [sheet.row_values(r) for r in range(sheet.nrows)]
    # Ligne d'en-tête : celle dont la première cellule vaut « Date » ; les libellés s'étendent sur 4 lignes.
    header = next((i for i, row in enumerate(rows) if str(row[0]).strip() == "Date"), None)
    if header is None:
        raise ShillerFormatError("ligne d'en-tête introuvable")
    labels = [" ".join(" ".join(str(rows[r][c]) for r in range(max(header - 3, 0), header + 1)).split())
              for c in range(len(rows[header]))]
    last = [str(v).strip() for v in rows[header]]

    def column(name: str, found: int | None) -> int:
        if found is None:
            raise ShillerFormatError(f"colonne {name} introuvable")
        return found

    price = column("P", next((c for c, v in enumerate(last) if v == "P"), None))
    cape = column("CAPE", next((c for c, v in enumerate(last) if v == "CAPE"), None))
    ecy = column("Excess CAPE Yield", next((c for c, v in enumerate(labels) if v.endswith("Excess CAPE Yield")), None))

    out: dict[str, list[Observation]] = {"price": [], "cape": [], "ecy": []}
    for row in rows[header + 1:]:
        month = _month(row[0])
        if month is None:
            continue
        for key, col, scale in (("price", price, 1.0), ("cape", cape, 1.0), ("ecy", ecy, 100.0)):
            value = _number(row[col]) if col < len(row) else None
            if value is not None:
                out[key].append((month, value * scale))
    if not out["cape"]:
        raise ShillerFormatError("aucune valeur de CAPE")
    return ShillerData(price=sorted(out["price"]), cape=sorted(out["cape"]),
                       excess_cape_yield=sorted(out["ecy"]))
