"""Source FRED (Réserve fédérale de Saint-Louis) : seul module qui appelle FRED.

- `download(series_id)` télécharge le CSV public de la série, sans clé d'API.
- `parse_csv(text)` est pure : elle transforme ce CSV en observations datées.
"""
import csv
import io
import urllib.error
import urllib.request
from datetime import date

CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
# User-agent générique : FRED a coupé les requêtes qui imitaient un navigateur (design de add-macro-dashboard).
USER_AGENT = "fundamentals-macro/1.0"
TIMEOUT = 30  # secondes


class FredTransientError(Exception):
    """Limitation de débit, erreur serveur ou réseau : justifie une nouvelle tentative."""


def download(series_id: str) -> str:
    request = urllib.request.Request(CSV_URL.format(series_id=series_id), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 429 or exc.code >= 500:
            raise FredTransientError(f"{series_id} : HTTP {exc.code}") from exc
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise FredTransientError(f"{series_id} : {exc!r}") from exc


def parse_csv(text: str) -> list[tuple[date, float]]:
    """Observations `(date, valeur)` dans l'ordre chronologique. Les valeurs vides ou « . » (jours fériés,
    ancien marqueur de valeur manquante) sont ignorées."""
    rows = csv.reader(io.StringIO(text))
    next(rows, None)  # en-tête : observation_date,<SÉRIE>
    out = []
    for row in rows:
        if len(row) < 2 or row[1].strip() in ("", "."):
            continue
        out.append((date.fromisoformat(row[0]), float(row[1])))
    out.sort()
    return out
