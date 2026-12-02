import {
  BETA_BANDS, DEBT_TO_EQUITY_BANDS, GROWTH_BANDS, OPERATING_MARGIN_BANDS, PEG_BANDS, PE_BANDS, PROFIT_MARGIN_BANDS,
  ROE_BANDS, UPSIDE_BANDS,
} from './colorScale'
import type { MetricId, StockDetails } from './api'
import type { ColumnId } from './columns'
import { STABLE_BAND, STRONG_MOVE } from './components/DayChange'

/** Infobulles des en-têtes : pourquoi l'indicateur compte, et nos choix (cf. specs). */
export interface Help {
  why: string
  choices: string
}

/** Seuil en format français, sans zéros superflus : 1.5 → « 1,5 », −5 → « −5 », signé sur demande. */
function n(v: number, signed = false): string {
  const text = String(Math.abs(v)).replace('.', ',')
  return v < 0 ? `−${text}` : signed && v > 0 ? `+${text}` : text
}

/** Seuils de couleur d'un ratio « plus bas = mieux » (PER, PEG), lus dans colorScale.ts. */
function lowerIsBetterScale([a, b, c, d]: readonly number[]): string {
  return `Couleur : vert foncé sous ${n(a)} ; vert clair de ${n(a)} à ${n(b)} ; neutre de ${n(b)} à ${n(c)} ; `
    + `rouge clair de ${n(c)} à ${n(d)} ; rouge à partir de ${n(d)}, ou si nul ou négatif.`
}

const UPSIDE_SCALE = `Couleur : vert foncé à partir de ${n(UPSIDE_BANDS.veryGood, true)} % ; vert clair de ${n(UPSIDE_BANDS.good, true)} à ${n(UPSIDE_BANDS.veryGood, true)} % ; `
  + `neutre entre ${n(UPSIDE_BANDS.bad)} et ${n(UPSIDE_BANDS.good, true)} % ; rouge clair de ${n(UPSIDE_BANDS.bad)} à ${n(UPSIDE_BANDS.veryBad)} % ; rouge à partir de ${n(UPSIDE_BANDS.veryBad)} %.`

function volHelp(days: number): Help {
  return {
    why: 'Amplitude des variations récentes du cours, donc risque à court terme. Comparer 10 j et 50 j montre si le titre s’agite ou se calme.',
    choices: `Écart-type des ${days} derniers rendements log journaliers de clôture, annualisé par √252, en %. Vide si l’historique compte moins de ${days + 1} séances. Non colorée.`,
  }
}

export const HELP: Record<ColumnId, Help> = {
  name: {
    why: 'Identifie la valeur ; le ticker est son code sur Yahoo Finance.',
    choices: 'Nom fourni par Yahoo, sinon celui de la liste de l’indice. « au JJ/MM/AAAA » signale des données conservées après un échec de mise à jour.',
  },
  sector: {
    why: 'On ne compare bien que des sociétés comparables : un PER ou une marge se lisent par secteur.',
    choices: 'Classification sectorielle de Yahoo, qui n’est pas la nomenclature GICS ou ICB officielle.',
  },
  lastClose: {
    why: 'Prix de référence de tous les calculs : potentiel, ratios.',
    choices: 'Clôture de la dernière séance terminée (le cours « At close » de Yahoo), et non le « Previous Close » de Yahoo, qui est la séance d’avant. La séance du jour n’est retenue qu’une fois close. Devise de cotation : pence à Londres.',
  },
  dayChangePct: {
    why: 'Ce que le cours a fait à la dernière séance : le mouvement le plus récent de la valeur.',
    choices: `Écart entre la dernière clôture et celle de la séance précédente, en %. ▲ vert au-dessus de +${n(STABLE_BAND)} %, ▼ rouge sous −${n(STABLE_BAND)} %, gris entre les deux ; fond teinté à partir de ${n(STRONG_MOVE)} % en valeur absolue.`,
  },
  marketCap: {
    why: 'Taille de la société : liée à sa liquidité et à son poids dans l’indice.',
    choices: 'Fournie par Yahoo, dans la devise de la valeur, sans conversion (en livres pour les valeurs cotées en pence) : non comparable d’une devise à l’autre. '
      + 'Affichée sur 3 chiffres significatifs : M = millions, Md = milliards, T = milliers de milliards. Le tri porte sur la valeur exacte.',
  },
  vol10: volHelp(10),
  vol30: volHelp(30),
  vol50: volHelp(50),
  pe: {
    why: 'Ce que le marché paie pour une unité de bénéfice ; il se compare au secteur et à l’historique de la société.',
    choices: `Trailing : cours divisé par le bénéfice par action des 12 derniers mois publiés (Yahoo), sans estimation. Vide si le bénéfice est négatif. ` + lowerIsBetterScale(PE_BANDS),
  },
  eps: {
    why: 'Bénéfice par action, base du PER.',
    choices: 'Trailing, sur les 12 derniers mois publiés. Exprimé dans la devise des comptes, qui peut différer de celle du cours (HSBC publie en USD) : le code de devise est alors affiché. Couleur : rouge clair si le bénéfice est négatif.',
  },
  peg: {
    why: 'PER rapporté à la croissance attendue des bénéfices. Un PEG proche de 1 ou inférieur est souvent lu comme un prix raisonnable au regard de la croissance.',
    choices: `PEG de Yahoo (trailingPegRatio, sinon pegRatio). La croissance utilisée provient des estimations relayées par Yahoo. ` + lowerIsBetterScale(PEG_BANDS),
  },
  dividendYield: {
    why: 'Revenu versé chaque année, rapporté au prix : une composante du rendement total.',
    choices: `Calculé par Yahoo sur le dividende annuel. 0 % pour une société qui ne verse rien : elle compte pour 0 dans les moyennes, comme dans un portefeuille. Vide si la donnée est inconnue. Non coloré : un rendement élevé peut aussi venir d’un cours en chute.`,
  },
  exDividendDate: {
    why: 'Il faut détenir l’action la veille de cette date pour toucher le dividende ; le cours baisse d’autant ce jour-là.',
    choices: 'Dernière date connue de Yahoo, qui peut être passée.',
  },
  consensus: {
    why: 'Opinion moyenne des analystes qui suivent la valeur.',
    choices: 'Score moyen Yahoo de 1 à 5 : Strong Buy sous 1,5, Buy sous 2,5, Hold sous 3,5, Sell sous 4,5, sinon Strong Sell. La barre montre les votes du mois en cours ; le nombre est le score moyen, de 1 à 5.',
  },
  targetPrice: {
    why: 'Prix que les analystes attendent à 12 mois.',
    choices: 'Moyenne des objectifs de cours relayés par Yahoo, dans la devise de cotation.',
  },
  upside: {
    why: 'Écart entre l’objectif et le cours : la hausse, ou la baisse, que voient les analystes.',
    choices: '(Objectif ÷ Clôture − 1) × 100. L’écart absolu figure en petit. ' + UPSIDE_SCALE,
  },
  nextEarningsDate: {
    why: 'Les publications de résultats font souvent fortement bouger le cours.',
    choices: 'Première date annoncée, aujourd’hui ou plus tard (Yahoo). Vide si elle n’est pas encore annoncée, ce qui est fréquent pour Londres.',
  },
}

/** Seuils de couleur d'un indicateur « plus haut = mieux » (en %), lus dans colorScale.ts. */
function higherIsBetterScale([vg, g, n0, b]: readonly number[]): string {
  return `Couleur : vert foncé à partir de ${n(vg)} % ; vert clair de ${n(g)} à ${n(vg)} % ; neutre de ${n(n0)} à ${n(g)} % ; `
    + `rouge clair de ${n(b)} à ${n(n0)} % ; rouge en dessous de ${n(b)} %.`
}

/** Infobulles des données approfondies de la page d'une valeur. */
export const DETAILS_HELP: Record<keyof StockDetails, string> = {
  revenueGrowth: `Croissance du chiffre d’affaires sur un an, selon Yahoo (dernier trimestre comparé au même trimestre de l’année précédente). ${higherIsBetterScale(GROWTH_BANDS)}`,
  earningsGrowth: `Croissance des bénéfices sur un an, selon Yahoo (dernier trimestre comparé au même trimestre de l’année précédente). ${higherIsBetterScale(GROWTH_BANDS)}`,
  grossMargin: 'Part du chiffre d’affaires qui reste après le coût des ventes. Non colorée : elle dépend trop du secteur.',
  operatingMargin: `Résultat d’exploitation rapporté au chiffre d’affaires. ${higherIsBetterScale(OPERATING_MARGIN_BANDS)}`,
  profitMargin: `Bénéfice net rapporté au chiffre d’affaires. ${higherIsBetterScale(PROFIT_MARGIN_BANDS)}`,
  returnOnEquity: `Bénéfice net rapporté aux fonds propres (ROE). Un ROE très élevé peut venir de fonds propres réduits par les rachats d’actions. ${higherIsBetterScale(ROE_BANDS)}`,
  totalRevenue: 'Chiffre d’affaires des 12 derniers mois, dans la devise des comptes, sans conversion.',
  totalDebt: 'Dette financière totale, dans la devise des comptes.',
  totalCash: 'Trésorerie et placements à court terme, dans la devise des comptes.',
  debtToEquity: `Dette rapportée aux fonds propres (0,84 = 84 %). Couleur : vert clair jusqu’à ${n(DEBT_TO_EQUITY_BANDS.good)} ; neutre jusqu’à ${n(DEBT_TO_EQUITY_BANDS.neutral)} ; rouge clair jusqu’à ${n(DEBT_TO_EQUITY_BANDS.bad)} ; rouge au-delà, ou si les fonds propres sont négatifs.`,
  freeCashflow: 'Trésorerie dégagée par l’activité après investissements, sur 12 mois. Couleur : rouge clair si elle est négative.',
  beta: `Sensibilité du titre aux mouvements du marché : 1 = comme le marché. Couleur : vert clair sous ${n(BETA_BANDS.good)} ; neutre jusqu’à ${n(BETA_BANDS.bad)} ; rouge clair jusqu’à ${n(BETA_BANDS.veryBad)} ; rouge au-delà.`,
  fiftyTwoWeekHigh: 'Plus haut cours atteint sur les 52 dernières semaines (Yahoo), dans la devise de cotation.',
  fiftyTwoWeekLow: 'Plus bas cours atteint sur les 52 dernières semaines (Yahoo), dans la devise de cotation.',
}

/** Colonnes du tableau des secteurs (spec sector-overview). */
export type SectorColumnId =
  | 'name' | 'count' | 'weight' | 'dayChangePct' | 'pe' | 'dividendYield' | 'consensus' | 'vol30' | 'upsidePct'

/** Rappel commun : sur quelles valeurs portent les moyennes d'un secteur. */
const SECTOR_SCOPE = 'Moyenne à parts égales des valeurs du secteur retenues par les filtres, comme un portefeuille équipondéré.'

/** Infobulles du tableau des secteurs : pourquoi l'agrégat compte, et sa méthode de calcul. */
export const SECTOR_HELP: Record<SectorColumnId, Help> = {
  name: {
    why: 'Regroupe les valeurs comparables entre elles. Un clic ouvre le Dashboard filtré sur ce secteur.',
    choices: 'Secteurs de Yahoo Finance, en anglais. Les valeurs sans secteur connu n’entrent dans aucune ligne.',
  },
  count: {
    why: 'Une moyenne sur une ou deux valeurs se lit avec prudence.',
    choices: 'Nombre de valeurs du secteur retenues par les filtres, et dont les données sont disponibles.',
  },
  weight: {
    why: 'Montre ce qui fait bouger l’indice : un secteur lourd pèse sur sa performance.',
    choices: 'Capitalisation des valeurs retenues du secteur, rapportée à la capitalisation de tout l’indice, filtres ignorés. '
      + 'Sans filtre, les poids font 100 %. Les valeurs cotées dans une autre devise que celle de l’indice sont exclues, faute de conversion. Non coloré.',
  },
  dayChangePct: {
    why: 'Repère les secteurs qui ont porté ou pesé sur la dernière séance.',
    choices: `${SECTOR_SCOPE} Même rendu que la colonne Var. j du Dashboard.`,
  },
  pe: {
    why: 'Dit quels secteurs le marché paie cher, et lesquels il délaisse.',
    choices: `Moyenne harmonique des PER positifs des valeurs du secteur retenues par les filtres : c’est le PER d’un portefeuille équipondéré. ${lowerIsBetterScale(PE_BANDS)}`,
  },
  dividendYield: {
    why: 'Distingue les secteurs de rendement des secteurs de croissance.',
    choices: `${SECTOR_SCOPE} Une société sans dividende compte pour 0 % ; un rendement inconnu est exclu. Non coloré.`,
  },
  consensus: {
    why: 'Indique les secteurs que les analystes préfèrent.',
    choices: `${SECTOR_SCOPE} Score Yahoo de 1 (Strong Buy) à 5 (Strong Sell) ; l’étiquette suit les seuils de la colonne Consensus (1,5 / 2,5 / 3,5 / 4,5).`,
  },
  vol30: {
    why: 'Compare l’agitation récente des secteurs.',
    choices: `${SECTOR_SCOPE} Ce n’est pas la volatilité d’un portefeuille du secteur, plus basse grâce à la diversification. Non colorée.`,
  },
  upsidePct: {
    why: 'Repère les secteurs où les analystes voient le plus de marge.',
    choices: `${SECTOR_SCOPE} Potentiel = objectif moyen ÷ clôture − 1. ${UPSIDE_SCALE}`,
  },
}

/** Infobulles propres au calendrier corporate (spec corporate-calendar). */
export const CALENDAR_HELP: Record<'event' | 'consensus', Help> = {
  event: {
    why: 'Une publication de résultats fait souvent bouger le cours ; le détachement retire le dividende du cours le jour même.',
    choices: 'Résultats : prochaine date de publication annoncée par Yahoo, souvent estimée tant que la société ne l’a pas confirmée. '
      + 'Ex-div : date de détachement du dividende, si elle est à venir. Les dates passées ne figurent pas dans le calendrier.',
  },
  consensus: {
    why: 'Ce que pensent les analystes avant l’événement.',
    choices: 'Score moyen Yahoo de 1 (Strong Buy) à 5 (Strong Sell) ; l’étiquette suit les seuils de la colonne Consensus du Dashboard (1,5 / 2,5 / 3,5 / 4,5).',
  },
}

// --- Screener (spec stock-screener) ---------------------------------------------------------

/** Rappel commun aux indicateurs approfondis : d'où vient la donnée, et pourquoi elle peut manquer. */
const DEEP_SOURCE = 'Tiré de la dernière fiche complète de la valeur, rafraîchie en arrière-plan ; une valeur sans fiche est écartée du critère.'

const deep = (why: string, key: keyof StockDetails): Help => ({ why, choices: `${DETAILS_HELP[key]} ${DEEP_SOURCE}` })

const gap = (why: string, reference: string): Help => ({
  why,
  choices: `Écart en % entre la dernière clôture et ${reference} (Yahoo). Non coloré.`,
})

/** Infobulles des colonnes du Screener : celles du Dashboard quand l'indicateur y figure, sinon les siennes. */
export const SCREENER_HELP: Record<MetricId | 'name' | 'market' | 'sector' | 'consensus', Help> = {
  name: HELP.name,
  sector: HELP.sector,
  market: {
    why: 'Le Screener couvre les trois marchés à la fois.',
    choices: 'Marché de la place de cotation : ASML, cotée au Nasdaq, est aux États-Unis.',
  },
  consensus: HELP.consensus,
  marketCapEur: {
    why: 'Taille de la société, comparable d’un marché à l’autre une fois convertie dans une même devise.',
    choices: 'Capitalisation de Yahoo convertie en euros au taux du dernier rafraîchissement de l’univers (voir la note sous les critères). '
      + 'M = millions, Md = milliards, T = milliers de milliards. Le tri porte sur la valeur exacte.',
  },
  dayChangePct: HELP.dayChangePct,
  pe: HELP.pe,
  forwardPe: {
    why: 'Le prix payé pour les bénéfices attendus : plus bas que le PER si les analystes prévoient une hausse des bénéfices.',
    choices: `Cours divisé par le bénéfice par action estimé pour les 12 prochains mois (Yahoo). ${lowerIsBetterScale(PE_BANDS)}`,
  },
  priceToBook: {
    why: 'Compare le prix à la valeur comptable des fonds propres ; utile pour les banques et les sociétés d’actifs.',
    choices: 'Cours divisé par la valeur comptable par action (Yahoo). Non coloré : le bon niveau dépend trop du secteur.',
  },
  dividendYield: HELP.dividendYield,
  recommendationScore: {
    why: 'Opinion moyenne des analystes, en un nombre que l’on peut borner.',
    choices: 'Note moyenne de Yahoo, de 1 (Strong Buy) à 5 (Strong Sell) : un score bas est favorable. L’étiquette suit les seuils 1,5 / 2,5 / 3,5 / 4,5.',
  },
  vol10: HELP.vol10,
  vol30: HELP.vol30,
  vol50: HELP.vol50,
  perf1m: {
    why: 'Tendance récente du cours.',
    choices: 'Dernière clôture rapportée à celle d’il y a 21 séances, en %. Vide si l’historique est plus court. Non colorée.',
  },
  perf3m: {
    why: 'Tendance du cours sur un trimestre.',
    choices: 'Dernière clôture rapportée à celle d’il y a 63 séances, en %. Vide si l’historique est plus court. Non colorée.',
  },
  fromHigh52w: gap('Mesure le recul depuis le sommet de l’année : une valeur proche de 0 est au plus haut.', 'le plus haut sur 52 semaines ; toujours négatif ou nul'),
  fromLow52w: gap('Mesure le rebond depuis le creux de l’année : une valeur proche de 0 est au plus bas.', 'le plus bas sur 52 semaines ; toujours positif ou nul'),
  fromMa200: gap('Situe le cours par rapport à sa tendance longue : au-dessus de la moyenne 200 jours, la tendance est souvent lue comme haussière.', 'la moyenne mobile des 200 dernières séances'),
  peg: { why: HELP.peg.why, choices: `${HELP.peg.choices} ${DEEP_SOURCE}` },
  upsidePct: { why: HELP.upside.why, choices: `${HELP.upside.choices} ${DEEP_SOURCE}` },
  analystCount: {
    why: 'Un consensus repose sur peu d’analystes ou sur beaucoup : il pèse plus quand ils sont nombreux.',
    choices: `Nombre d’analystes dont Yahoo relaie l’opinion. ${DEEP_SOURCE}`,
  },
  revenueGrowth: deep('La croissance du chiffre d’affaires dit si l’activité se développe.', 'revenueGrowth'),
  earningsGrowth: deep('La croissance des bénéfices porte, à terme, celle du cours et du dividende.', 'earningsGrowth'),
  grossMargin: deep('Mesure le pouvoir de prix de la société sur ce qu’elle vend.', 'grossMargin'),
  operatingMargin: deep('Rentabilité de l’activité elle-même, avant frais financiers et impôts.', 'operatingMargin'),
  profitMargin: deep('Ce qui reste de chaque euro de ventes une fois tout payé.', 'profitMargin'),
  returnOnEquity: deep('Rentabilité des capitaux confiés par les actionnaires.', 'returnOnEquity'),
  debtToEquity: deep('Endettement : une dette élevée fragilise la société quand les taux montent ou l’activité ralentit.', 'debtToEquity'),
  beta: deep('Dit si le titre amplifie ou amortit les mouvements du marché.', 'beta'),
}

// --- Onglet Macro (spec macro-dashboard) -----------------------------------------

const YAHOO = 'Source : Yahoo Finance, clôture de la dernière séance terminée.'
const FRED = 'Source : FRED (Réserve fédérale de Saint-Louis).'
const FUTURE = `Contrat à terme de première échéance : au changement d’échéance, l’écart entre deux contrats fausse un peu les variations longues. ${YAHOO}`
const TREASURY = 'Rendement des emprunts d’État américains à cette échéance, en %. Variations en points de base (1 pb = 0,01 point de %).'
const INDEX = 'Pondéré par la capitalisation flottante, en points, hors dividendes.'

/** Infobulle de chaque série macro : pourquoi les analystes la suivent ; calcul et source. */
export const MACRO_HELP: Record<string, Help> = {
  sp500: {
    why: 'Indice des 500 plus grandes sociétés américaines : le baromètre du marché actions mondial.',
    choices: `${INDEX} ${YAHOO}`,
  },
  nasdaq100: {
    why: 'Les 100 plus grandes sociétés non financières du Nasdaq, dominées par la technologie : il amplifie l’appétit pour la croissance.',
    choices: `${INDEX} ${YAHOO}`,
  },
  eurostoxx50: {
    why: 'Les 50 premières capitalisations de la zone euro : la référence des actions européennes.',
    choices: `${INDEX} ${YAHOO}`,
  },
  cac40: {
    why: 'Les 40 principales valeurs de la Bourse de Paris, très exposées au luxe, à l’énergie et à l’industrie.',
    choices: `${INDEX} ${YAHOO}`,
  },
  dax: {
    why: 'Les 40 principales valeurs allemandes, sensibles au cycle industriel et aux exportations.',
    choices: `Indice de rendement : les dividendes sont réinvestis, à la différence des autres indices du tableau. ${YAHOO}`,
  },
  ftse100: {
    why: 'Les 100 premières capitalisations de Londres, riches en matières premières, énergie et banques, et très internationales.',
    choices: `${INDEX} ${YAHOO}`,
  },
  nikkei225: {
    why: 'Référence de la Bourse de Tokyo, très liée au yen : une baisse du yen soutient les exportateurs japonais.',
    choices: `Pondéré par les cours, et non par la capitalisation. ${YAHOO}`,
  },
  us3m: {
    why: 'Le taux à 3 mois suit de près les anticipations de taux directeur de la Fed.',
    choices: `${TREASURY} Taux d’escompte des bons du Trésor à 13 semaines. ${YAHOO}`,
  },
  us2y: {
    why: 'Le taux à 2 ans est le plus sensible aux anticipations de politique monétaire des deux prochaines années.',
    choices: `${TREASURY} Rendement à maturité constante publié par la Fed, avec un jour de décalage. ${FRED}`,
  },
  us5y: {
    why: 'Échéance intermédiaire, entre politique monétaire et anticipations de croissance et d’inflation.',
    choices: `${TREASURY} ${YAHOO}`,
  },
  us10y: {
    why: 'Référence du crédit immobilier et de l’actualisation des bénéfices : sa hausse pèse sur les valorisations, surtout celles des valeurs de croissance.',
    choices: `${TREASURY} ${YAHOO}`,
  },
  us30y: {
    why: 'Le taux long reflète l’inflation attendue à long terme et la prime exigée pour détenir de la dette américaine.',
    choices: `${TREASURY} ${YAHOO}`,
  },
  us2s10s: {
    why: 'Une pente négative (courbe inversée) a souvent précédé les récessions américaines ; sa remontée signale un changement de cycle.',
    choices: `Écart entre les taux à 10 ans et à 2 ans, en points de base. ${FRED}`,
  },
  dxy: {
    why: 'Le dollar face à six grandes devises. Un dollar fort durcit les conditions financières mondiales et pèse sur les matières premières.',
    choices: `Moyenne pondérée, à 58 % face à l’euro. ${YAHOO}`,
  },
  eurusd: {
    why: 'Prix de l’euro en dollars, la paire la plus échangée : il reflète l’écart de croissance et de taux entre les deux rives de l’Atlantique.',
    choices: 'Dollars pour 1 €. Cotation continue : la dernière journée terminée à Londres. Source : Yahoo Finance.',
  },
  gbpusd: {
    why: 'Prix de la livre en dollars : il pèse sur les résultats, convertis en livres, des sociétés très internationales du FTSE 100.',
    choices: 'Dollars pour 1 £. Cotation continue : la dernière journée terminée à Londres. Source : Yahoo Finance.',
  },
  usdjpy: {
    why: 'Prix du dollar en yens. Le yen sert de valeur refuge et de monnaie de financement : ses mouvements brusques secouent les marchés.',
    choices: 'Yens pour 1 $ : une hausse signifie un yen plus faible. Cotation continue : la dernière journée terminée à Londres. Source : Yahoo Finance.',
  },
  bitcoin: {
    why: 'Actif très spéculatif, souvent lu comme un thermomètre de l’appétit pour le risque et de la liquidité.',
    choices: 'En dollars. Cotation 7 jours sur 7 : la dernière journée UTC terminée. Source : Yahoo Finance.',
  },
  wti: {
    why: 'Pétrole américain de référence : il pèse sur l’inflation, les marges des industriels et les valeurs pétrolières.',
    choices: `Dollars par baril. ${FUTURE}`,
  },
  brent: {
    why: 'Pétrole de la mer du Nord, référence mondiale du prix du brut, sensible aux tensions géopolitiques.',
    choices: `Dollars par baril. ${FUTURE}`,
  },
  natgas: {
    why: 'Gaz naturel américain (Henry Hub) : coût de l’énergie pour l’industrie et l’électricité, très dépendant de la météo.',
    choices: `Dollars par million de BTU. ${FUTURE}`,
  },
  gold: {
    why: 'Valeur refuge par excellence : il monte avec l’inquiétude, la baisse des taux réels ou la faiblesse du dollar.',
    choices: `Dollars par once. ${FUTURE}`,
  },
  silver: {
    why: 'À la fois métal précieux et métal industriel (électronique, solaire) : plus volatil que l’or.',
    choices: `Dollars par once. ${FUTURE}`,
  },
  copper: {
    why: 'Surnommé « Dr Copper » : sa demande suit l’activité industrielle mondiale, surtout chinoise.',
    choices: `Dollars par livre (poids). ${FUTURE}`,
  },
  vix: {
    why: 'L’« indice de la peur » : la volatilité attendue du S&P 500 sur 30 jours, tirée du prix des options. Au-delà de 30, le marché est en stress.',
    choices: `En points de volatilité annualisée. Variations en %, non colorées : sa hausse n’est ni bonne ni mauvaise en soi. ${YAHOO}`,
  },
  'hy-spread': {
    why: 'Prime exigée sur les obligations d’entreprises à haut rendement : son élargissement signale une crainte de défauts et précède souvent les baisses d’actions.',
    choices: `Écart ajusté des options de l’indice ICE BofA US High Yield face aux emprunts d’État, en points de base. ${FRED}`,
  },
  'us-gdp': {
    why: 'La mesure la plus large de l’activité : deux trimestres négatifs d’affilée sont une définition courante de la récession.',
    choices: `Croissance du PIB réel sur le trimestre, en rythme annualisé, corrigée des variations saisonnières. Valeurs révisées. ${FRED}`,
  },
  'us-payrolls': {
    why: 'Le rapport sur l’emploi (« NFP ») est la statistique mensuelle qui fait le plus bouger les marchés : il guide la Fed.',
    choices: `Variation mensuelle de l’emploi salarié non agricole, en milliers, calculée sur la série publiée. Valeurs révisées. ${FRED}`,
  },
  'us-unemployment': {
    why: 'Le plein emploi est, avec l’inflation, l’un des deux mandats de la Fed : une hausse rapide du chômage annonce souvent une récession.',
    choices: `Taux de chômage au sens du BIT, en %, corrigé des variations saisonnières. ${FRED}`,
  },
  'us-sentiment': {
    why: 'La consommation fait près de 70 % du PIB américain : le moral des ménages en donne un signal avancé.',
    choices: `Indice de confiance de l’université du Michigan (base 100 en 1966), en points. ${FRED}`,
  },
  'us-cpi': {
    why: 'L’inflation des prix à la consommation oriente les taux d’intérêt, et donc la valorisation des actions.',
    choices: `Glissement sur 1 an de l’indice CPI, en % : l’indice du mois rapporté à celui du même mois un an plus tôt. Vide si ce mois-là n’a pas été publié. ${FRED}`,
  },
  'us-core-cpi': {
    why: 'L’inflation hors alimentation et énergie, moins volatile : la tendance de fond que surveille la Fed.',
    choices: `Glissement sur 1 an de l’indice CPI hors alimentation et énergie, en %. Vide si le mois de référence n’a pas été publié. ${FRED}`,
  },
  'us-core-pce': {
    why: 'La mesure d’inflation préférée de la Fed, qui vise 2 % : c’est elle qui guide ses décisions.',
    choices: `Glissement sur 1 an de l’indice des prix PCE hors alimentation et énergie, en %. ${FRED}`,
  },
  'ea-hicp': {
    why: 'L’inflation de la zone euro : la BCE vise 2 % à moyen terme.',
    choices: `Glissement sur 1 an de l’indice des prix à la consommation harmonisé (HICP) de la zone euro, en %. ${FRED}`,
  },
  'fed-funds': {
    why: 'Le taux directeur américain, ancre de tous les taux du monde : chaque décision de la Fed déplace l’ensemble des marchés.',
    choices: `Borne haute de la fourchette cible des Fed funds, en %. La période est la date du dernier changement ; l’écart est en points de base. ${FRED}`,
  },
  'ecb-deposit': {
    why: 'Le taux directeur effectif de la zone euro : il guide le coût du crédit et le cours de l’euro.',
    choices: `Taux de la facilité de dépôt de la BCE, en %. La période est la date du dernier changement ; l’écart est en points de base. ${FRED}`,
  },
}

export type MacroColumnId =
  | 'series' | 'last' | 'date' | 'change1d' | 'change1w' | 'change1m' | 'changeYtd' | 'change1y' | 'trend1y'
  | 'indicator' | 'zone' | 'value' | 'period' | 'previous' | 'change' | 'yearAgo' | 'trend2y'

const CHANGE_UNITS = 'En % pour les cours, les indices et le VIX ; en points de base (pb) pour les taux et les écarts de taux. Seules les variations de cours sont colorées.'

/** Infobulles des en-têtes de l'onglet Macro. */
export const MACRO_COLUMN_HELP: Record<MacroColumnId, Help> = {
  series: { why: 'Les repères de marché que suivent les analystes.', choices: 'Survolez une série pour son explication et sa source.' },
  last: { why: 'Le niveau de référence de la série.', choices: 'Dernière clôture d’une séance terminée (Yahoo) ou dernière observation publiée (FRED). Taux en %, écarts de taux en pb.' },
  date: { why: 'Les places ne ferment pas en même temps : la date dit de quand date chaque niveau.', choices: 'Date de la dernière observation.' },
  change1d: { why: 'Le mouvement de la dernière séance.', choices: `Contre l’observation précédente. ${CHANGE_UNITS} Fond teinté à partir de ±3 %.` },
  change1w: { why: 'La tendance de la semaine.', choices: `Contre la dernière observation datée au plus tard 7 jours avant. ${CHANGE_UNITS}` },
  change1m: { why: 'La tendance du mois.', choices: `Contre la dernière observation datée au plus tard 1 mois avant. ${CHANGE_UNITS}` },
  changeYtd: { why: 'La performance depuis le 1er janvier, repère courant des gérants.', choices: `Contre la dernière observation de l’année précédente. ${CHANGE_UNITS}` },
  change1y: { why: 'La tendance de fond, sans effet de saison.', choices: `Contre la dernière observation datée au plus tard 1 an avant. ${CHANGE_UNITS}` },
  trend1y: { why: 'La forme de la tendance, d’un coup d’œil.', choices: 'Observations quotidiennes de la dernière année, sans axe : chaque courbe a sa propre échelle.' },
  indicator: { why: 'Les statistiques qui orientent les banques centrales et les marchés.', choices: 'Survolez un indicateur pour son explication et son calcul.' },
  zone: { why: 'États-Unis ou zone euro.', choices: 'Zone couverte par la statistique.' },
  value: { why: 'Le dernier chiffre publié.', choices: 'Valeur de la dernière période publiée, après révisions éventuelles.' },
  period: { why: 'Les statistiques paraissent avec retard : la période dit de quel mois ou trimestre parle le chiffre.', choices: 'Mois (« oct 26 ») ou trimestre (« T3 26 ») ; pour un taux directeur, date du dernier changement.' },
  previous: { why: 'Pour juger de l’accélération ou du ralentissement.', choices: 'Valeur de la période précédente, révisée : elle peut différer du chiffre publié à l’époque. Pour un taux directeur, le niveau d’avant le dernier changement.' },
  change: { why: 'Le sens du dernier mouvement.', choices: 'Dernier moins précédent : en points de % (pt), en milliers (k) ou en points ; en points de base (pb) pour un taux directeur. Non coloré.' },
  yearAgo: { why: 'Le recul sur un an, sans effet de saison.', choices: 'Valeur de la même période un an plus tôt (12 mois ou 4 trimestres) ; pour un taux directeur, le niveau en vigueur un an avant.' },
  trend2y: { why: 'La dynamique sur deux ans, d’un coup d’œil.', choices: 'Valeurs des 24 derniers mois (8 trimestres ; fin de mois pour un taux directeur), sans axe.' },
}
