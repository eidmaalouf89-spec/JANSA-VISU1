# config.py — JANSA Reporting Tool
# All mappings: consultants, LOT codes, colours, thresholds
# DO NOT modify LOT_MAP without updating the spec (section 6)

from dataclasses import dataclass, field
from typing import List, Optional

# ---------------------------------------------------------------------------
# CONSULTANT DEFINITIONS
# ---------------------------------------------------------------------------

@dataclass
class ConsultantDef:
    id: int
    slug: str                   # used in filename: FICHE_[SLUG]_S14_2026.html
    display_name: str           # shown in fiche header
    role: str                   # subtitle line
    gf_name: str                # GF row 8 label
    missions: List[str]         # GED col 25 values to match (exact)
    merge_key: Optional[str]    # RAPPORT_* sheet key, or None
    is_bureau_controle: bool = False  # FAV/SUS/DEF instead of VSO/VAO/REF

CONSULTANTS = [
    ConsultantDef(
        id=1, slug="BUREAU_DE_CONTROLE_SOCOTEC",
        display_name="BUREAU DE CONTRÔLE — SOCOTEC",
        role="Bureau de Contrôle",
        gf_name="SOCOTEC / BC SOCOTEC",
        missions=["0-Bureau de Contrôle"],
        merge_key="SOCOTEC",
        is_bureau_controle=True,
    ),
    ConsultantDef(
        id=2, slug="AMO_HQE_LE_SOMMER",
        display_name="AMO HQE — LE SOMMER",
        role="AMO HQE",
        gf_name="AMO HQE LE SOMMER",
        missions=["0/A/B/H-AMO HQE", "0-AMO HQE", "A-AMO HQE", "B-AMO HQE", "H-AMO HQE"],
        merge_key="LE_SOMMER",
    ),
    ConsultantDef(
        id=3, slug="MOEX_GEMO",
        display_name="MAÎTRE D'ŒUVRE EXE — MOEX GEMO",
        role="Maître d'Oeuvre EXE",
        gf_name="MOEX GEMO",
        missions=["0/A/B/H-Maître d'Oeuvre EXE", "0-Maître d'Oeuvre EXE",
                  "A-Maître d'Oeuvre EXE", "B-Maître d'Oeuvre EXE", "H-Maître d'Oeuvre EXE"],
        merge_key=None,
    ),
    ConsultantDef(
        id=4, slug="ARCHI_MOX",
        display_name="ARCHI MOX",
        role="Architecte",
        gf_name="ARCHI MOX",
        missions=["0/A/B/H-ARCHITECTE", "0-ARCHITECTE", "A-ARCHITECTE",
                  "B-ARCHITECTE", "H-ARCHITECTE"],
        merge_key=None,
    ),
    ConsultantDef(
        id=5, slug="BET_ACOUSTIQUE_AVLS",
        display_name="BET ACOUSTIQUE — AVLS",
        role="BET Acoustique",
        gf_name="ACOUSTICIEN AVLS",
        missions=["0/A/B/H-BET Acoustique", "0-BET Acoustique", "A-BET Acoustique",
                  "B-BET Acoustique", "H-BET Acoustique"],
        merge_key="AVLS",
    ),
    ConsultantDef(
        id=6, slug="BET_ELECTRICITE_EGIS",
        display_name="BET ÉLECTRICITÉ — EGIS",
        role="BET Électricité",
        gf_name="BET EGIS",
        missions=["0/A/B/H-BET Electricité", "0-BET Electricité", "A-BET Electricité",
                  "B-BET Electricité", "H-BET Electricité"],
        merge_key=None,
    ),
    ConsultantDef(
        id=7, slug="BET_STRUCTURE_TERRELL",
        display_name="BET STRUCTURE — TERRELL",
        role="BET Structure",
        gf_name="BET STR-TERRELL",
        missions=["0/A/B/H-BET Structure", "0-BET Structure", "A-BET Structure",
                  "B-BET Structure", "H-BET Structure"],
        merge_key="TERRELL",
    ),
    ConsultantDef(
        id=8, slug="BET_CVC_EGIS",
        display_name="BET CVC — EGIS",
        role="BET CVC",
        gf_name="BET EGIS (CVC)",
        missions=["0/A/B/H-BET CVC", "0-BET CVC", "A-BET CVC", "B-BET CVC", "H-BET CVC"],
        merge_key=None,
    ),
    ConsultantDef(
        id=9, slug="BET_PLOMBERIE_EGIS",
        display_name="BET PLOMBERIE — EGIS",
        role="BET Plomberie",
        gf_name="BET EGIS (PLB)",
        missions=["0/A/B/H-BET Plomberie", "0-BET Plomberie", "A-BET Plomberie",
                  "B-BET Plomberie", "H-BET Plomberie"],
        merge_key=None,
    ),
    ConsultantDef(
        id=10, slug="BET_FACADE_ELIOTH",
        display_name="BET FAÇADE — ELIOTH",
        role="BET Façade",
        gf_name="BET ELIOTH",
        missions=["A/B/H-BET Façade", "A-BET Façade", "B-BET Façade", "H-BET Façade"],
        merge_key=None,
    ),
    ConsultantDef(
        id=11, slug="BET_POL",
        display_name="BET POLLUTION — DIE",
        role="BET Pollution",
        gf_name="BET POLLUTION DIE",
        missions=["0-BET POL"],
        merge_key=None,
    ),
    ConsultantDef(
        id=12, slug="BET_SPK",
        display_name="BET SPK",
        role="BET Sprinkler",
        gf_name="BET SPK",
        missions=["0-BET SPK"],
        merge_key=None,
    ),
    ConsultantDef(
        id=13, slug="BET_ASCENSEUR",
        display_name="BET ASCENSEUR — ASCAUDIT",
        role="BET Ascenseur",
        gf_name="BET ASCENSEUR / ASCAUDIT",
        missions=["0/A/B/H-BET Ascenseur", "0-BET Ascenseur", "A-BET Ascenseur",
                  "B-BET Ascenseur", "H-BET Ascenseur", "H51-ASC"],
        merge_key=None,
    ),
    ConsultantDef(
        id=14, slug="BET_GEOTECH",
        display_name="BET GÉOTECHNIQUE — GEOLIA",
        role="BET Géotechnique",
        gf_name="BET GEOLIA - G4",
        missions=["0-BET Géotech"],
        merge_key=None,
    ),
]

# Fast lookup: mission string -> ConsultantDef
MISSION_TO_CONSULTANT = {}
for c in CONSULTANTS:
    for m in c.missions:
        MISSION_TO_CONSULTANT[m] = c

# ---------------------------------------------------------------------------
# LOT MAPPING — GED lot code → GF sheet display name
# 96 GED codes → 35 GF sheet names (many-to-one)
# ---------------------------------------------------------------------------

LOT_MAP = {
    # LOT 03-GOE-LGD
    "A003": "03-GOE-LGD", "B003": "03-GOE-LGD", "H003": "03-GOE-LGD", "I003": "03-GOE-LGD",
    # LOT 04-06-ETANCH-COUV-SMAC
    "A004": "04-06-ETANCH", "B004": "04-06-ETANCH", "B06B": "04-06-ETANCH",
    "H004": "04-06-ETANCH", "H06B": "04-06-ETANCH", "I004": "04-06-ETANCH",
    # LOT 05-MEN EXT-ICM
    "A005": "05-MEN EXT", "B005": "05-MEN EXT", "H005": "05-MEN EXT",
    # LOT AH06-RVT FAC - FER
    "A006": "AH06-RVT FAC", "H006": "AH06-RVT FAC",
    # LOT B06-AH07-BFUP-CAS BA-LGD
    "A007": "B06-BFUP", "B006": "B06-BFUP", "H007": "B06-BFUP",
    # LOT 08-MUR-RID-DUV
    "A008": "08-MUR-RID", "B008": "08-MUR-RID", "H008": "08-MUR-RID",
    # LOT B09-Oc-SODIC
    "B009": "B09-Oc-SODIC",
    # LOT 11 - 16A -AMP-CLD - FPL
    "B011": "11-16A-AMP", "B16A": "11-16A-AMP", "I011": "11-16A-AMP", "I16A": "11-16A-AMP",
    # Lot HA12B-IST-MEN
    "A011": "HA12B-IST", "A016": "HA12B-IST", "A12B": "HA12B-IST",
    "H011": "HA12B-IST", "H016": "HA12B-IST", "H12B": "HA12B-IST",
    # Lot 12A-LAC-MEN
    "A012": "12A-LAC", "A012A": "12A-LAC", "B012A": "12A-LAC", "B12A": "12A-LAC",
    "H012": "12A-LAC", "H012A": "12A-LAC", "H12A": "12A-LAC", "I012": "12A-LAC",
    # LOT 12B-CPL-MEN PARQUET
    "B12B": "12B-CPL",
    # LOT I13A-SERR-DUVAL
    "I013A": "I13A-SERR",
    # LOT I13B-RID CF-FER
    "I013B": "I13B-RID CF",
    # LOT 13BAH-SERR-ATCH
    "A013": "13BAH-SERR", "B013": "13BAH-SERR", "H013": "13BAH-SERR",
    # LOT 14-PORTE-PK-FER
    "I014": "14-PORTE-PK",
    # LOT 16B-FP RAYON-LINDNER
    "B16B": "16B-LINDNER",
    # LOT B17-BX-FPR-BANGUI
    "B017": "B17-BX-FPR",
    # LOT A18-SOLS & MURS - CMF
    "A018": "A18-SOLS",
    # LOT H18-SOLS & MURS TLS
    "H018": "H18-SOLS",
    # LOT 018-019-BX-SOLS DS-FRS
    "B018": "018-019-BX", "B019": "018-019-BX", "I018": "018-019-BX", "I019": "018-019-BX",
    # LOT A19-SOLS DS-VALLEE
    "A019": "A19-SOLS",
    # LOT 0I20-PEINT PK-DBH
    "I020": "I20-PEINT",
    # LOT B020-PEINT - JLE
    "A020": "B020-PEINT", "B020": "B020-PEINT",
    # LOT A22-SDB PREFA-HVA
    "A022": "A22-SDB",
    # LOT 31 à 34-AU-HO-CFO-SNIE
    "A031": "31-34-SNIE", "A033": "31-34-SNIE", "A034": "31-34-SNIE",
    "H031": "31-34-SNIE", "H033": "31-34-SNIE", "H034": "31-34-SNIE",
    # LOT 31 à 34-IN-BX-CFO-BENTIN
    "B031": "31-34-BENTIN", "B033": "31-34-BENTIN", "B034": "31-34-BENTIN",
    "I031": "31-34-BENTIN", "I033": "31-34-BENTIN", "I034": "31-34-BENTIN",
    # LOT 35-GTB-APILOG
    "A035": "35-GTB", "B035": "35-GTB", "H035": "35-GTB", "I035": "35-GTB",
    # LOT 41-CVC-AXIMA
    "A041": "41-CVC", "B041": "41-CVC", "H041": "41-CVC", "I041": "41-CVC",
    # LOT 42-PLB-UTB
    "A042": "42-PLB", "B042": "42-PLB", "H042": "42-PLB", "I042": "42-PLB",
    # LOT 42b-VSQ-CREA
    "B42B": "42b-VSQ",
    # LOT 43-SPK-AAI
    "I043": "43-SPK",
    # LOT 51-ASC-SCHINDLER
    "A051": "51-ASC", "B051": "51-ASC", "H051": "51-ASC", "I051": "51-ASC",
    # LOT 6162-VRD-EV-SEPA
    "G062": "6162-VRD", "G61": "6162-VRD", "G61A": "6162-VRD",
    # LOT I01-VDSTP
    "I001": "I01-VDSTP", "I00B": "I01-VDSTP",
    # LOT I02-FKI
    "I002": "I02-FKI",
}

# ---------------------------------------------------------------------------
# STATUS CODES
# ---------------------------------------------------------------------------

# Standard 12 consultants
STATUS_STANDARD = {
    "Validé sans observation": "VSO",
    "Validé Avec Observation": "VAO",
    "Validé avec observation": "VAO",
    "Refusé": "REF",
    "Hors Mission": "HM",
    "En attente": "EN_ATTENTE",
}

# Bureau de Contrôle (SOCOTEC) — GED uses different vocabulary
STATUS_BUREAU_CONTROLE = {
    "Favorable": "FAV",
    "Suspendu": "SUS",
    "Défavorable": "DEF",
    "Hors Mission": "HM",
    "En attente": "EN_ATTENTE",
}

# RAPPORT statut → display (for merge BET)
# Standard consultants: passthrough VSO/VAO/REF
# SOCOTEC: remap to FAV/SUS/DEF
RAPPORT_STATUS_REMAP_SOCOTEC = {
    "VSO": "FAV",
    "VAO": "SUS",
    "REF": "DEF",
    "FAV": "FAV",
    "SUS": "SUS",
    "DEF": "DEF",
    "HM": "HM",
}

# ---------------------------------------------------------------------------
# COLOURS
# ---------------------------------------------------------------------------

COLORS = {
    "VSO":        {"bar": "#5DCAA5", "bg": "#E1F5EE", "text": "#085041", "sub": "#0F6E56"},
    "FAV":        {"bar": "#5DCAA5", "bg": "#E1F5EE", "text": "#085041", "sub": "#0F6E56"},
    "VAO":        {"bar": "#EF9F27", "bg": "#FAEEDA", "text": "#633806", "sub": "#854F0B"},
    "SUS":        {"bar": "#EF9F27", "bg": "#FAEEDA", "text": "#633806", "sub": "#854F0B"},
    "REF":        {"bar": "#F09595", "bg": "#FCEBEB", "text": "#791F1F", "sub": "#A32D2D"},
    "DEF":        {"bar": "#F09595", "bg": "#FCEBEB", "text": "#791F1F", "sub": "#A32D2D"},
    "HM":         {"bar": "#D3D1C7", "bg": "#F1EFE8", "text": "#444441", "sub": "#5F5E5A"},
    "EN_ATTENTE": {"bar": "#B5D4F4", "bg": "#E6F1FB", "text": "#0C447C", "sub": "#185FA5"},
    "TOTAL":      {"bar": "#185FA5"},
    "PILL_OK":    {"bg": "#E1F5EE", "text": "#085041"},
    "PILL_LATE":  {"bg": "#FCEBEB", "text": "#791F1F"},
}

# Non-saisi badge thresholds
NON_SAISI_THRESHOLDS = {
    "green":  {"max": 5.0,  "bg": "#E1F5EE", "text": "#085041", "emoji": "🟢"},
    "orange": {"max": 10.0, "bg": "#FAEEDA", "text": "#633806", "emoji": "🟡"},
    "red":    {"max": 999,  "bg": "#FCEBEB", "text": "#791F1F", "emoji": "🔴"},
}

# Health emoji thresholds (REF/DEF % among answered)
HEALTH_THRESHOLDS = {
    "green":  10.0,   # < 10%
    "orange": 20.0,   # 10–20%
    # > 20% → red
}

# ---------------------------------------------------------------------------
# CHART SNAPSHOTS — quarterly X-axis labels for Bloc 2
# ---------------------------------------------------------------------------

CHART_QUARTERS = [
    ("Mar24", 2024, 3),
    ("Jun24", 2024, 6),
    ("Sep24", 2024, 9),
    ("Dec24", 2024, 12),
    ("Mar25", 2025, 3),
    ("Jun25", 2025, 6),
    ("Sep25", 2025, 9),
    ("Dec25", 2025, 12),
    ("Mar26", 2026, 3),
]
# The last snapshot is DATA_DATE itself (added dynamically in calculator)

# ---------------------------------------------------------------------------
# GED COLUMN INDICES (0-based, values_only row tuple)
# ---------------------------------------------------------------------------

GED_COL = {
    "id":         1,   # B — Identifiant
    "lot":        8,   # I — LOT
    "numero":     12,  # M — NUMERO
    "indice":     13,  # N — INDICE
    "libelle":    14,  # O — Libellé du fichier
    "mission":    25,  # Z — Mission
    "repondant":  26,  # AA — Répondant
    "date_limite":27,  # AB — Date limite pour répondre
    "date_rep":   28,  # AC — Réponse donnée le
    "ecart":      29,  # AD — Écart
    "reponse":    30,  # AE — Réponse
    "commentaire":31,  # AF — Commentaire
}

# RAPPORT_* sheet column names (header row expected)
RAPPORT_COLS = ["NUMERO", "INDICE", "STATUT_NORM", "COMMENTAIRE", "DATE_FICHE"]

# ---------------------------------------------------------------------------
# CONTRACTOR — EMETTEUR NAMES
# ---------------------------------------------------------------------------

EMETTEUR_NAMES = {
    'LGD': 'LEGENDRE',
    'SNI': 'SNIE',
    'BEN': 'BENTIN',
    'AXI': 'AXIMA',
    'UTB': 'UTB PLOMBERIE',
    'DUV': 'DUVAL',
    'LAC': 'LACAUX MEN',
    'AAI': 'AAI',
    'ICM': 'ICM',
    'AMP': 'AMPLEUR',
    'SMA': 'SMA',
    'FRS': 'FRS',
    'SPA': 'SEPA',
    'CMF': 'CMF',
    'FKI': 'FKI',
    'API': 'APILOG',
    'SCH': 'SCHINDLER',
    'SOD': 'SODIC',
    'VLL': 'VALLEE',
    'HVA': 'HVA',
    'LIN': 'LINDNER',
    'BNG': 'BANGUI',
    'DBH': 'DBH',
    'JLE': 'JLE',
    'ATH': 'ATCH',
    'FER': 'FER',
}

# Minimum number of distinct NUMERO to generate a contractor fiche
CONTRACTOR_MIN_DOCS = 10

# ---------------------------------------------------------------------------
# GED COLUMN INDICES FOR CONTRACTOR PIPELINE  (EMETTEUR, date_modif, NUMERO_num)
# These are additional columns read from the GED dump for contractor processing.
# ---------------------------------------------------------------------------
# Col index 6 (G) = EMETTEUR code (e.g. 'LGD')
# Col index 12 (M) = NUMERO (same as "numero" above)
# Col index 7 (H) = date de modification / dépôt (used for monthly activity)
GED_COL_EMETTEUR   = 6
GED_COL_DATE_MODIF = 7
