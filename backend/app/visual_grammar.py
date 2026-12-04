"""Grammaire visuelle des spécialistes (spec agent-visuals).

Un modèle de visuel est une spécification JSON stricte : un type de visuel, un jeu de données produit par les outils
Python et des encodages. Il ne porte aucune donnée : les seuls nombres permis sont les seuils de quadrants et les
repères. `resolve` lie un modèle aux faits du tour et rend les valeurs à afficher ; aucun chiffre ne vient d'un LLM.
"""
import re
import statistics
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import ConfigDict, Field, field_validator, model_validator

from app.models import ApiModel, Provenance
from app.technicals import rsi_series, sma
from app.valuation import DcfResult

Kind = Literal["line", "bar", "scatter", "waterfall", "heatmap", "table"]
Dataset = Literal["stocks", "peers", "basket", "history", "rsi", "technicals", "breadth", "macro", "financials", "dcf",
                  "correlation"]
Sense = Literal["higher_is_better", "lower_is_better"]

MAX_SERIES = 5
MAX_POINTS = 40  # nuage de points, catégories d'un graphique en barres
MIN_SCATTER_POINTS = 3
MAX_SESSIONS = 260  # ligne
MAX_TABLE_ROWS = 10
MAX_TABLE_COLUMNS = 8
MAX_TITLE = 80
MAX_LABEL = 40
MAX_REFERENCES = 4
MAX_HEATMAP = 10  # lignes et colonnes d'une carte de chaleur
FORBIDDEN = re.compile(r"[<>{}]")

STOCK_FIELDS = (
    "marketCapEur", "dayChangePct", "pe", "forwardPe", "priceToBook", "dividendYield", "recommendationScore",
    "vol10", "vol30", "vol50", "perf1m", "perf3m", "fromHigh52w", "fromLow52w", "fromMa200",
    "peg", "upsidePct", "analystCount", "revenueGrowth", "earningsGrowth", "grossMargin", "operatingMargin",
    "profitMargin", "returnOnEquity", "debtToEquity", "beta",
)
# Métriques d'un panier construit (spec basket-analytics) ; `null` pour le panier d'un screening.
BASKET_FIELDS = STOCK_FIELDS + ("vol90", "vol252", "fromAllTimeHigh", "maxDrawdown1y", "maxDrawdown5y", "range52w")
FINANCIAL_FIELDS = (
    "Total Revenue", "Gross Profit", "Operating Income", "Net Income", "Diluted EPS", "Total Assets",
    "Cash And Cash Equivalents", "Total Debt", "Stockholders Equity", "Operating Cash Flow", "Capital Expenditure",
    "Free Cash Flow",
)


@dataclass(frozen=True)
class DatasetDef:
    category: str  # champ des catégories : ticker, label, date, période…
    numbers: tuple[str, ...]  # champs numériques
    kinds: frozenset[str]
    views: tuple[str, ...] = ()
    text: tuple[str, ...] = ()  # champs texte permis en colonne de tableau


STOCKS = DatasetDef("ticker", STOCK_FIELDS, frozenset({"scatter", "bar", "table"}), text=("name", "sector"))
DATASETS: dict[str, DatasetDef] = {
    "stocks": STOCKS, "peers": STOCKS,
    "basket": DatasetDef("ticker", BASKET_FIELDS, STOCKS.kinds, text=STOCKS.text),
    "history": DatasetDef("date", ("close", "rebased", "sma20", "sma50", "sma200"), frozenset({"line"})),
    "rsi": DatasetDef("date", ("rsi14",), frozenset({"line"})),
    "technicals": DatasetDef("ticker", ("vsSma20", "vsSma50", "vsSma200", "rsi14", "macdHist", "range52w",
                                        "fromWindowHigh"), frozenset({"bar", "table"})),
    "breadth": DatasetDef("label", ("perf1m", "perf3m", "aboveMa200", "forwardPe", "vol30", "count"),
                          frozenset({"scatter", "bar", "table"}), views=("markets", "sectors")),
    "macro": DatasetDef("label", ("last", "change1d", "change1w", "change1m", "changeYtd", "change1y"),
                        frozenset({"bar", "table"})),
    "financials": DatasetDef("period", FINANCIAL_FIELDS, frozenset({"bar", "table"})),
    "dcf": DatasetDef("year", ("revenue", "freeCashFlow", "presentValue"), frozenset({"waterfall", "bar", "heatmap"}),
                      views=("bridge", "projections", "sensitivity")),
    "correlation": DatasetDef("ticker", (), frozenset({"heatmap"})),  # matrice d'un panier construit
}
DCF_VIEW_KIND = {"bridge": "waterfall", "projections": "bar", "sensitivity": "heatmap"}

# Libellés par défaut des champs, quand le modèle n'en donne pas.
FIELD_LABELS = {
    "marketCapEur": "Cap. (EUR)", "dayChangePct": "Var. j", "pe": "P/E", "forwardPe": "P/E prévisionnel",
    "priceToBook": "Cours / valeur comptable", "dividendYield": "Rendement", "recommendationScore": "Score consensus",
    "vol10": "Vol. 10 j", "vol30": "Vol. 30 j", "vol50": "Vol. 50 j", "perf1m": "Perf. 1 mois", "perf3m": "Perf. 3 mois",
    "fromHigh52w": "Écart au plus haut 52 s.", "fromLow52w": "Écart au plus bas 52 s.", "fromMa200": "Écart à la MM200",
    "peg": "PEG", "upsidePct": "Upside", "analystCount": "Analystes", "revenueGrowth": "Croissance CA",
    "earningsGrowth": "Croissance bénéfices", "grossMargin": "Marge brute", "operatingMargin": "Marge opérationnelle",
    "profitMargin": "Marge nette", "returnOnEquity": "ROE", "debtToEquity": "Dette / fonds propres", "beta": "Bêta",
    "close": "Cours", "rebased": "Base 100", "sma20": "MM20", "sma50": "MM50", "sma200": "MM200", "rsi14": "RSI 14",
    "vsSma20": "vs MM20", "vsSma50": "vs MM50", "vsSma200": "vs MM200", "macdHist": "Histogramme MACD",
    "range52w": "Range 52 s.", "vol90": "Vol. 90 j", "vol252": "Vol. 1 an",
    "fromAllTimeHigh": "Écart au plus haut historique", "maxDrawdown1y": "Drawdown max. 1 an",
    "maxDrawdown5y": "Drawdown max. 5 ans", "fromWindowHigh": "Écart au plus haut", "aboveMa200": "> MM200",
    "count": "Valeurs", "last": "Dernier", "change1d": "1 j", "change1w": "1 sem.", "change1m": "1 mois",
    "changeYtd": "Depuis janvier", "change1y": "1 an", "revenue": "Chiffre d'affaires",
    "freeCashFlow": "Free cash flow", "presentValue": "Valeur actualisée", "name": "Nom", "sector": "Secteur",
    "Total Revenue": "Chiffre d'affaires", "Gross Profit": "Marge brute", "Operating Income": "Résultat opérationnel",
    "Net Income": "Résultat net", "Diluted EPS": "BPA dilué", "Total Assets": "Total actif",
    "Cash And Cash Equivalents": "Trésorerie", "Total Debt": "Dette totale", "Stockholders Equity": "Capitaux propres",
    "Operating Cash Flow": "Flux opérationnel", "Capital Expenditure": "Investissements", "Free Cash Flow": "Free cash flow",
}


def _text(value: str, limit: int) -> str:
    value = value.strip()
    if not value or len(value) > limit:
        raise ValueError(f"texte de 1 à {limit} caractères attendu")
    if FORBIDDEN.search(value):
        raise ValueError("caractères < > { } interdits")
    return value


class StrictModel(ApiModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, alias_generator=ApiModel.model_config["alias_generator"])


class Encoding(StrictModel):
    field: str
    label: str | None = None

    @field_validator("label")
    @classmethod
    def _label(cls, v: str | None) -> str | None:
        return None if v is None else _text(v, MAX_LABEL)


class Reference(StrictModel):
    """Repère : une ligne (`value`), une zone (`value` à `to`) ou les niveaux techniques de la valeur (`level`)."""
    axis: Literal["x", "y"] = "y"
    value: float | None = None
    to: float | None = None
    level: Literal["supports", "resistances"] | None = None
    label: str

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        return _text(v, MAX_LABEL)

    @model_validator(mode="after")
    def _one_source(self):
        if (self.value is None) == (self.level is None):
            raise ValueError("un repère a soit `value`, soit `level`")
        if self.to is not None and self.value is None:
            raise ValueError("`to` exige `value`")
        return self


class Quadrants(StrictModel):
    x: Literal["median"] | float = "median"
    y: Literal["median"] | float = "median"
    labels: list[str] = Field(min_length=4, max_length=4)  # haut-gauche, haut-droite, bas-gauche, bas-droite

    @field_validator("labels")
    @classmethod
    def _labels(cls, v: list[str]) -> list[str]:
        return [_text(x, MAX_LABEL) for x in v]


class VisualSpec(StrictModel):
    kind: Kind
    title: str
    dataset: Dataset
    view: str | None = None
    x: Encoding | None = None
    y: Encoding | None = None
    series: list[Encoding] = []
    sense: Sense | None = None
    references: list[Reference] = Field(default=[], max_length=MAX_REFERENCES)
    quadrants: Quadrants | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return _text(v, MAX_TITLE)

    @model_validator(mode="after")
    def _combination(self):
        d = DATASETS[self.dataset]
        if self.kind not in d.kinds:
            raise ValueError(f"type {self.kind} impossible sur le jeu {self.dataset}")
        if d.views and self.view not in d.views:
            raise ValueError(f"vue attendue pour {self.dataset} : {', '.join(d.views)}")
        if not d.views and self.view is not None:
            raise ValueError(f"le jeu {self.dataset} n'a pas de vue")
        if self.dataset == "dcf" and DCF_VIEW_KIND[self.view] != self.kind:
            raise ValueError(f"la vue {self.view} du DCF se rend en {DCF_VIEW_KIND[self.view]}")

        def known(e: Encoding, allowed: tuple[str, ...]):
            if e.field not in allowed:
                raise ValueError(f"champ inconnu : {e.field}")

        numbers = d.numbers
        if self.kind == "scatter":
            if not (self.x and self.y) or self.series:
                raise ValueError("un nuage de points exige x et y, sans séries")
            known(self.x, numbers), known(self.y, numbers)
        elif self.kind in ("line", "bar"):
            if self.y is not None:
                raise ValueError("ligne et barres : valeurs dans `series`, pas dans `y`")
            if not 1 <= len(self.series) <= MAX_SERIES:
                raise ValueError(f"de 1 à {MAX_SERIES} séries")
            if self.x is not None:
                known(self.x, (d.category,))
            for s in self.series:
                known(s, numbers)
        elif self.kind == "table":
            if self.x or self.y or not 1 <= len(self.series) <= MAX_TABLE_COLUMNS - 1:
                raise ValueError(f"un tableau a de 1 à {MAX_TABLE_COLUMNS - 1} colonnes dans `series`")
            for s in self.series:
                known(s, numbers + d.text)
        elif self.x or self.y or self.series:  # cascade et carte de chaleur : encodages fixés par la vue
            raise ValueError(f"le type {self.kind} n'a pas d'encodage")
        if self.quadrants and self.kind != "scatter":
            raise ValueError("des quadrants seulement sur un nuage de points")
        if any(r.level for r in self.references) and self.dataset != "history":
            raise ValueError("les niveaux techniques ne se lient qu'au jeu history")
        return self


def parse_spec(data: Any) -> VisualSpec:
    """Valide une spécification (ValidationError sinon) ; le motif lisible vient de `describe_errors`."""
    return VisualSpec.model_validate(data)


def describe_errors(exc: Exception) -> str:
    errors = getattr(exc, "errors", None)
    if not callable(errors):
        return str(exc)
    parts = []
    for e in errors():
        where = ".".join(str(p) for p in e.get("loc", ()))
        msg = str(e.get("msg", "")).removeprefix("Value error, ")
        parts.append(f"{where} : {msg}" if where else msg)
    return " ; ".join(parts)


# --- Résolution -------------------------------------------------------------------------

@dataclass
class VisualFacts:
    """Faits du tour, aplatis pour la résolution. Lignes des valeurs : JSON camelCase de `ScreenerStock`."""
    stocks: list[dict] = field(default_factory=list)  # valeurs du tour, ou panier d'un screening
    peers: list[dict] = field(default_factory=list)
    basket: list[dict] = field(default_factory=list)
    history: dict[str, list[tuple[date, float]]] = field(default_factory=dict)
    technicals: list[dict] = field(default_factory=list)  # JSON camelCase de `TechnicalFacts`
    breadth: dict[str, list[dict]] = field(default_factory=dict)  # markets / sectors
    macro: list[dict] = field(default_factory=list)
    financials: list = field(default_factory=list)  # [FinancialStatements]
    dcf: list[DcfResult] = field(default_factory=list)
    # Panier construit : identifiant, et matrice `{tickers, matrix, method, window, observations}` (JSON camelCase).
    basket_id: str | None = None
    correlation: dict = field(default_factory=dict)
    provenance: dict[str, Provenance] = field(default_factory=dict)  # par jeu de données


class ResolvedPoint(ApiModel):
    label: str
    x: float
    y: float


class ResolvedRow(ApiModel):
    label: str
    values: list[float | str | None]


class ResolvedSeries(ApiModel):
    label: str
    points: list[tuple[str, float | None]]  # (date ou période, valeur)


class ResolvedStep(ApiModel):
    label: str
    value: float
    total: bool  # barre pleine depuis 0 (total) ou variation


class ResolvedMatrix(ApiModel):
    row_label: str
    column_label: str
    rows: list[float] = []  # en-têtes numériques (DCF)
    columns: list[float] = []
    row_labels: list[str] = []  # en-têtes texte (tickers d'une corrélation)
    column_labels: list[str] = []
    values: list[list[float | None]]
    reference: float | None = None  # valeur de comparaison (dernière clôture), pour la connotation
    scale: Literal["reference", "diverging"] = "reference"  # diverging : teinte selon le signe et |valeur|
    caption: str | None = None  # méthode et fenêtre, en micro


class ResolvedReference(ApiModel):
    axis: Literal["x", "y"]
    value: float
    to: float | None = None
    label: str


class Kpi(ApiModel):
    label: str
    value: float | None
    unit: str | None = None  # « % », code de devise ou « pts »


class ResolvedVisual(ApiModel):
    spec: VisualSpec
    columns: list[str] = []  # libellés des séries, des colonnes ou des axes
    points: list[ResolvedPoint] = []
    rows: list[ResolvedRow] = []
    series: list[ResolvedSeries] = []
    steps: list[ResolvedStep] = []
    matrix: ResolvedMatrix | None = None
    references: list[ResolvedReference] = []
    quadrant_x: float | None = None
    quadrant_y: float | None = None
    kpis: list[Kpi] = []
    notes: list[str] = []  # justifications des hypothèses (DCF)
    currency: str | None = None
    omitted: list[str] = []
    total: int | None = None  # nombre d'éléments avant troncature, s'il y en a eu une


def epistemic_kind(spec: VisualSpec) -> Literal["facts", "opinion"]:
    """Un visuel nourri d'hypothèses de l'IA (le DCF) est une opinion ; les autres ne lisent que des faits."""
    return "opinion" if spec.dataset == "dcf" else "facts"


def label_of(e: Encoding) -> str:
    return e.label or FIELD_LABELS.get(e.field, e.field)


def _rows(spec: VisualSpec, facts: VisualFacts) -> list[dict]:
    if spec.dataset in ("stocks", "peers", "basket"):
        return getattr(facts, spec.dataset)
    if spec.dataset == "technicals":
        return facts.technicals
    if spec.dataset == "breadth":
        return facts.breadth.get(spec.view, [])
    if spec.dataset == "macro":
        return facts.macro
    if spec.dataset == "financials":
        if not facts.financials:
            return []
        f = facts.financials[0]
        rows = [{"period": str(p.year)} for p in f.periods]
        for line in f.lines:
            for row, v in zip(rows, line.values):
                row[line.line] = v
        return rows[::-1]  # du plus ancien au plus récent
    return []


def _num(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _truncate(items: list, limit: int, out: ResolvedVisual) -> list:
    if len(items) > limit:
        out.total = len(items)
        return items[:limit]
    return items


def resolve(spec: VisualSpec, facts: VisualFacts) -> ResolvedVisual | None:
    """Lie le modèle aux faits du tour ; None si aucune donnée ne reste."""
    out = ResolvedVisual(spec=spec)
    if spec.dataset == "dcf":
        return _resolve_dcf(spec, facts, out)
    if spec.dataset in ("history", "rsi"):
        return _resolve_lines(spec, facts, out)
    if spec.dataset == "correlation":
        return _resolve_correlation(facts, out)
    d = DATASETS[spec.dataset]
    rows = _rows(spec, facts)
    if spec.kind == "scatter":
        points = []
        for r in rows:
            x, y = _num(r.get(spec.x.field)), _num(r.get(spec.y.field))
            missing = [label_of(e) for e, v in ((spec.x, x), (spec.y, y)) if v is None]
            if missing:
                out.omitted.append(f"{r.get(d.category)} : {', '.join(missing)} inconnu")
            else:
                points.append(ResolvedPoint(label=str(r.get(d.category)), x=x, y=y))
        points = _truncate(points, MAX_POINTS, out)
        if len(points) < MIN_SCATTER_POINTS:
            return None
        out.points, out.columns = points, [label_of(spec.x), label_of(spec.y)]
        if spec.quadrants:
            q = spec.quadrants
            out.quadrant_x = statistics.median(p.x for p in points) if q.x == "median" else q.x
            out.quadrant_y = statistics.median(p.y for p in points) if q.y == "median" else q.y
    else:  # bar, table, line sur exercices
        limit = MAX_TABLE_ROWS if spec.kind == "table" else MAX_POINTS
        values = [ResolvedRow(label=str(r.get(d.category)),
                              values=[r.get(s.field) if s.field in d.text else _num(r.get(s.field)) for s in spec.series])
                  for r in rows]
        values = [r for r in values if any(v is not None for v in r.values)]
        if not values:
            return None
        out.rows, out.columns = _truncate(values, limit, out), [label_of(s) for s in spec.series]
    out.references = [ResolvedReference(axis=r.axis, value=r.value, to=r.to, label=r.label)
                      for r in spec.references if r.value is not None]
    return out


def _resolve_lines(spec: VisualSpec, facts: VisualFacts, out: ResolvedVisual) -> ResolvedVisual | None:
    """Une série par valeur et par champ, sur les `MAX_SESSIONS` dernières séances. Une ligne à plusieurs champs
    (cours et moyennes) ne porte que sur une valeur : sur plusieurs, elle ne serait plus lisible."""
    if len(spec.series) > 1 and len(facts.history) > 1:
        return None
    series = []
    for ticker, points in facts.history.items():
        closes = [c for _, c in points]
        dates = [d.isoformat() for d, _ in points]
        computed = {
            "close": closes, "rsi14": rsi_series(closes), "sma20": sma(closes, 20), "sma50": sma(closes, 50),
            "sma200": sma(closes, 200),
            "rebased": [c / closes[0] * 100 for c in closes] if closes and closes[0] else [],
        }
        for s in spec.series:
            values = computed[s.field][-MAX_SESSIONS:]
            if any(v is not None for v in values):
                label = label_of(s) if len(facts.history) == 1 else f"{ticker} · {label_of(s)}"
                series.append(ResolvedSeries(label=label, points=list(zip(dates[-MAX_SESSIONS:], values))))
    if not series:
        return None
    if len(series) > MAX_SERIES:
        out.total, series = len(series), series[:MAX_SERIES]
    out.series, out.columns = series, [s.label for s in series]
    single = facts.technicals[0] if len(facts.history) == 1 and facts.technicals else None
    for r in spec.references:
        if r.value is not None:
            out.references.append(ResolvedReference(axis=r.axis, value=r.value, to=r.to, label=r.label))
        elif single:
            for level in single.get(r.level, []):
                out.references.append(ResolvedReference(axis="y", value=level, label=r.label))
    return out


def _resolve_dcf(spec: VisualSpec, facts: VisualFacts, out: ResolvedVisual) -> ResolvedVisual | None:
    """Le DCF de la première valeur du tour qui en a un."""
    if not facts.dcf:
        return None
    r = facts.dcf[0]
    a = r.assumptions
    out.currency = r.currency
    out.kpis = [Kpi(label="Valeur par action", value=r.per_share, unit=r.currency),
                Kpi(label="Potentiel", value=r.upside, unit="%"),
                Kpi(label="WACC", value=a.wacc, unit="%"),
                Kpi(label="Croissance terminale", value=a.terminal_growth, unit="%"),
                Kpi(label="Marge de free cash flow", value=a.fcf_margin, unit="%")]
    out.notes = [f"Croissance : {a.growth_reason}", f"Marge : {a.margin_reason}", f"WACC : {a.wacc_reason}",
                 f"Croissance terminale : {a.terminal_reason}"]
    if r.currency_note:
        out.notes.append(r.currency_note.capitalize())
    if spec.view == "bridge":
        out.steps = [
            ResolvedStep(label="Free cash flows actualisés", value=r.pv_sum, total=False),
            ResolvedStep(label="Valeur terminale actualisée", value=r.pv_terminal, total=False),
            ResolvedStep(label="Valeur d'entreprise", value=r.enterprise_value, total=True),
            ResolvedStep(label="Dette", value=-r.total_debt, total=False),
            ResolvedStep(label="Trésorerie", value=r.total_cash, total=False),
            ResolvedStep(label="Fonds propres", value=r.equity_value, total=True),
        ]
    elif spec.view == "projections":
        fields = {"revenue": "revenue", "freeCashFlow": "free_cash_flow", "presentValue": "present_value"}
        out.rows = [ResolvedRow(label=f"Année {y.year}", values=[getattr(y, fields[s.field]) for s in spec.series])
                    for y in r.projections]
        out.columns = [label_of(s) for s in spec.series]
    else:
        s = r.sensitivity
        out.matrix = ResolvedMatrix(row_label="WACC (%)", column_label="Croissance terminale (%)", rows=s.waccs,
                                    columns=s.growths, values=s.values, reference=r.last_close)
    return out


CORRELATION_METHODS = {"daily": "Rendements quotidiens", "weekly": "Rendements hebdomadaires"}


def _resolve_correlation(facts: VisualFacts, out: ResolvedVisual) -> ResolvedVisual | None:
    """La matrice du panier construit, dans l'ordre du panier ; None si aucune paire n'est connue."""
    c = facts.correlation
    tickers = c.get("tickers", [])[:MAX_HEATMAP]
    values = [row[:MAX_HEATMAP] for row in c.get("matrix", [])[:MAX_HEATMAP]]
    if not any(v is not None for i, row in enumerate(values) for j, v in enumerate(row) if i != j):
        return None
    caption = f"{CORRELATION_METHODS[c['method']]} · {c['window']}"
    out.matrix = ResolvedMatrix(row_label="Valeur", column_label="Valeur", row_labels=tickers, column_labels=tickers,
                                values=values, scale="diverging", caption=caption)
    return out


GRAMMAR_RULES = """Règles de la grammaire :
- `kind` : line (x = date implicite, 1 à 5 `series`), bar (catégories implicites, 1 à 5 `series`), scatter (`x` et
  `y` numériques, `quadrants` facultatifs), table (1 à 7 colonnes dans `series`), waterfall (DCF seulement) et heatmap (DCF
  ou correlation seulement), sans encodage.
- Un encodage est `{"field": "<champ>", "label": "<libellé facultatif>"}`, avec un champ du jeu de données choisi.
- `references` (4 au plus) : `{"axis": "y", "value": 70, "label": "Suracheté"}`, une zone avec `to`, ou
  `{"level": "supports" | "resistances", "label": "..."}` sur le jeu history.
- `quadrants` : `{"x": "median" | nombre, "y": "median" | nombre, "labels": [haut-gauche, haut-droite, bas-gauche,
  bas-droite]}`.
- `sense` : higher_is_better ou lower_is_better si une valeur haute est bonne ou mauvaise ; sinon absent.
- Titre de 80 caractères au plus, libellés de 40 ; ni HTML, ni code, ni < > { }.
- Aucune donnée : pas de valeurs, pas de tickers. Les seuls nombres sont les seuils et repères."""


def grammar_guide(available: list[str] | None = None) -> str:
    """Description de la grammaire générée depuis la table des jeux de données ; `available` restreint les jeux."""
    lines = []
    for name, d in DATASETS.items():
        if available is not None and name not in available:
            continue
        views = f" ; `view` : {', '.join(d.views)}" if d.views else ""
        text = f" ; texte : {', '.join(d.text)}" if d.text else ""
        lines.append(f"- {name} : types {', '.join(sorted(d.kinds))} ; catégorie {d.category}{views} ; "
                     f"champs : {', '.join(d.numbers)}{text}")
    return "Jeux de données :\n" + "\n".join(lines) + "\n\n" + GRAMMAR_RULES


def available_datasets(facts: VisualFacts) -> list[str]:
    """Jeux de données non vides dans le tour."""
    present = {
        "stocks": facts.stocks, "peers": facts.peers, "basket": facts.basket, "history": facts.history,
        "rsi": facts.history, "technicals": facts.technicals, "breadth": facts.breadth, "macro": facts.macro,
        "financials": facts.financials, "dcf": facts.dcf, "correlation": facts.correlation,
    }
    return [name for name, value in present.items() if value]
