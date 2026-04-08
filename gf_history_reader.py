# gf_history_reader.py — Read all LOT sheets from GrandFichier, build revision history
# Follows spec JANSA_REPORTING_CONTRACTOR_SPEC_v1.md § 4

import pandas as pd
from normalizer import parse_date


# ---------------------------------------------------------------------------
# INDICE RANKING
# ---------------------------------------------------------------------------

def indice_rank(ind: str) -> int:
    """Return numeric rank of a revision index (A=0, B=1, …, Z=25, AA=26).
    Indices numériques (e.g. '1') → integer - 1.
    Unknown / empty → -1.
    """
    s = str(ind).strip().upper()
    if s == 'AA':
        return 26
    if len(s) == 1 and s in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        return ord(s) - ord('A')
    try:
        return int(s) - 1   # numeric index (e.g. '1' → 0)
    except (ValueError, TypeError):
        return -1


# ---------------------------------------------------------------------------
# SEVERITY OF GF STATUSES
# ---------------------------------------------------------------------------

STATUS_SEVERITY = {
    'REF': 0, 'DEF': 0,   # actively refused / unfavorable — blocking
    'SUS': 1,              # suspended — blocking
    'VAO': 2,              # approved with observations — not blocking
    'SAS': 3,              # under-reservation — not blocking
    'HM':  4,              # out of scope — neutral
    'VSO': 5, 'FAV': 5,   # approved — resolved
}


def get_worst_gf_status(visa_global: str, statuts_list: list) -> tuple:
    """Return (worst_status_code, severity_rank) across visa_global + statuts_list."""
    all_statuts = [visa_global.upper()] + [s.upper() for s in statuts_list]
    worst = None
    worst_rank = 99
    for s in all_statuts:
        rank = STATUS_SEVERITY.get(s, 99)
        if rank < worst_rank:
            worst_rank = rank
            worst = s
    return worst, worst_rank


# ---------------------------------------------------------------------------
# PARSE ONE LOT SHEET
# ---------------------------------------------------------------------------

def _parse_gf_sheet(sheet_df: pd.DataFrame) -> list[dict]:
    """Parse one LOT sheet DataFrame (rows already loaded) into a list of records.

    Expected structure (0-based row index, after header rows 0-8 are skipped):
      col 0  = doc_code  (starts with 'P17')
      col 1  = titre
      col 2  = date_diffusion
      col 3  = lot_gf (code lot GED)
      col 7  = numero (integer)
      col 8  = indice (letter)
      col 15 = visa_global
      cols 18,21,24,27,30,33,36,39 = statut consultant 1-8
      col 40 = observations
    """
    nc = sheet_df.shape[1]
    records = []

    # Data rows start at pandas row index 0 (after we skip header rows externally)
    for _, row in sheet_df.iterrows():
        doc = row.iloc[0] if nc > 0 else None
        if not (pd.notna(doc) and str(doc).strip().startswith('P17')):
            continue

        num = row.iloc[7] if nc > 7 else None
        ind = row.iloc[8] if nc > 8 else None
        if pd.isna(num) or pd.isna(ind):
            continue

        num_parsed = pd.to_numeric(num, errors='coerce')
        if pd.isna(num_parsed):
            continue

        # Collect non-empty consultant statuses from known columns
        statut_cols = [c for c in [18, 21, 24, 27, 30, 33, 36, 39] if c < nc]
        statuts = [
            str(row.iloc[c]).strip().upper()
            for c in statut_cols
            if pd.notna(row.iloc[c]) and str(row.iloc[c]).strip() not in ('', 'nan', 'NAN', '-')
        ]

        visa_global = ''
        if nc > 15 and pd.notna(row.iloc[15]):
            visa_global = str(row.iloc[15]).strip().upper()

        obs = ''
        if nc > 40 and pd.notna(row.iloc[40]):
            obs = str(row.iloc[40])[:500]

        date_diff = None
        if nc > 2 and pd.notna(row.iloc[2]):
            date_diff = parse_date(row.iloc[2])
            if date_diff is None:
                # Try pandas Timestamp
                try:
                    ts = pd.Timestamp(row.iloc[2])
                    date_diff = ts.to_pydatetime()
                except Exception:
                    pass

        records.append({
            'numero':         int(num_parsed),
            'indice':         str(ind).strip().upper(),
            'ir':             indice_rank(str(ind).strip()),
            'titre':          str(row.iloc[1])[:60] if nc > 1 and pd.notna(row.iloc[1]) else '',
            'lot_gf':         str(row.iloc[3]).strip() if nc > 3 and pd.notna(row.iloc[3]) else '',
            'date_diffusion': date_diff,
            'visa_global':    visa_global,
            'statuts':        statuts,
            'obs':            obs,
        })

    return records


# ---------------------------------------------------------------------------
# LOAD ALL LOT SHEETS
# ---------------------------------------------------------------------------

def load_all_gf_revisions(gf_path: str, num_to_emetteur: dict) -> pd.DataFrame:
    """Read every 'LOT *' sheet from the GrandFichier Excel.

    Parameters
    ----------
    gf_path : str
        Absolute path to updated_grandfichier.xlsx.
    num_to_emetteur : dict
        Mapping { numero (int) : emetteur_code (str) } built from GED dump.

    Returns
    -------
    pd.DataFrame with columns:
        numero, indice, ir, titre, lot_gf, date_diffusion,
        visa_global, statuts (object/list), obs, emetteur
    """
    import openpyxl

    wb = openpyxl.load_workbook(gf_path, read_only=True, data_only=True)
    lot_sheet_names = [s for s in wb.sheetnames if s.upper().startswith('LOT')]
    wb.close()

    all_records: list[dict] = []

    for sheet_name in lot_sheet_names:
        try:
            # Read with header=None; data rows start at row index 9 (0-based)
            df_raw = pd.read_excel(
                gf_path, sheet_name=sheet_name,
                header=None, skiprows=9,
                engine='openpyxl',
            )
            records = _parse_gf_sheet(df_raw)
            all_records.extend(records)
        except Exception as exc:
            print(f'  [gf_history] Warning — sheet {sheet_name!r}: {exc}')
            continue

    if not all_records:
        print('  [gf_history] No GF revision records found — contractor fiches will be empty.')
        return pd.DataFrame(columns=[
            'numero', 'indice', 'ir', 'titre', 'lot_gf',
            'date_diffusion', 'visa_global', 'statuts', 'obs', 'emetteur',
        ])

    df = pd.DataFrame(all_records)
    print(f'  [gf_history] Loaded {len(df):,} GF revision rows from {len(lot_sheet_names)} LOT sheets')

    # De-duplicate: keep one row per (numero, indice) — prioritise rows with a visa_global
    df = df.sort_values('visa_global', ascending=False)  # non-empty first
    df = df.drop_duplicates(subset=['numero', 'indice'], keep='first')

    # Attach EMETTEUR from GED lookup
    df['emetteur'] = df['numero'].map(num_to_emetteur)

    print(f'  [gf_history] After de-dup: {len(df):,} unique (numero, indice) pairs')
    print(f'  [gf_history] Emetteurs identified: '
          f'{df["emetteur"].dropna().nunique()} / {df["emetteur"].isna().sum()} unmatched')

    return df


# ---------------------------------------------------------------------------
# IDENTIFY ACTIVE EMETTEURS
# ---------------------------------------------------------------------------

def identify_active_emetteurs(ged_df: pd.DataFrame, min_docs: int = 10) -> list[str]:
    """Return list of EMETTEUR codes with at least min_docs unique documents in the GED."""
    counts = ged_df.groupby('EMETTEUR')['NUMERO_num'].nunique()
    active = counts[counts >= min_docs].index.tolist()
    active.sort()
    return active
