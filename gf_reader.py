# gf_reader.py — Read GrandFichier: LOT sheet names + RAPPORT_* sheets
import openpyxl
from normalizer import parse_date


def read_gf(gf_path: str) -> tuple[list[str], dict[str, dict]]:
    """Read GrandFichier.

    Returns:
        lot_sheets: list of LOT sheet names (display nomenclature)
        rapports:   dict of {consultant_key: {numero: {statut, commentaire, date_fiche}}}
                    consultant_key = "SOCOTEC" | "LE_SOMMER" | "AVLS" | "TERRELL"
    """
    wb = openpyxl.load_workbook(gf_path, read_only=True, data_only=True)
    try:
        lot_sheets = []
        rapports = {}

        for sheet_name in wb.sheetnames:
            sn = sheet_name.strip()
            if sn.upper().startswith("RAPPORT_"):
                key = sn[8:].upper()  # e.g. "SOCOTEC", "LE_SOMMER", "AVLS", "TERRELL"
                rapports[key] = _read_rapport_sheet(wb[sheet_name], key)
                print(f"  [gf] RAPPORT_{key}: {len(rapports[key]):,} records")
            elif _is_lot_sheet(sn):
                lot_sheets.append(sn)

        print(f"  [gf] {len(lot_sheets)} LOT sheets found")
        return lot_sheets, rapports
    finally:
        wb.close()


def _is_lot_sheet(name: str) -> bool:
    """Detect LOT sheets by name patterns."""
    up = name.upper()
    # Must start with LOT or known lot patterns
    if up.startswith("LOT"):
        return True
    # Some sheets like "HA12B-IST-MEN", "Lot 12A" etc.
    if up.startswith("LOT "):
        return True
    return False


def _read_rapport_sheet(ws, key: str) -> dict:
    """Read a RAPPORT_* sheet into {numero: record} dict.

    Expects header row with NUMERO, INDICE, STATUT_NORM, COMMENTAIRE, DATE_FICHE
    columns (may be in different order — we find by header name).
    Returns dict keyed by stripped numero (lstrip '0').
    """
    records = {}
    header_row = None
    col_idx = {}

    for row in ws.iter_rows(values_only=True):
        r = list(row)
        if header_row is None:
            # Find header row
            row_str = [str(v or "").strip().upper() for v in r]
            if "NUMERO" in row_str:
                header_row = row_str
                for expected in ["NUMERO", "INDICE", "STATUT_NORM", "COMMENTAIRE", "DATE_FICHE"]:
                    if expected in header_row:
                        col_idx[expected] = header_row.index(expected)
                    else:
                        # Try partial match
                        for i, h in enumerate(header_row):
                            if expected in h:
                                col_idx[expected] = i
                                break
                continue
            # Skip rows before header
            continue

        if "NUMERO" not in col_idx:
            continue

        def gcol(col_name):
            idx = col_idx.get(col_name)
            if idx is None or idx >= len(r):
                return None
            return r[idx]

        raw_num = gcol("NUMERO")
        if raw_num is None:
            continue
        numero = str(raw_num).strip().lstrip("0") or "0"
        if not numero:
            continue

        statut_raw = str(gcol("STATUT_NORM") or "").strip()
        if not statut_raw:
            continue  # no answer in rapport → nothing to merge

        records[numero] = {
            "statut_raw":  statut_raw.upper(),
            "commentaire": str(gcol("COMMENTAIRE") or "").strip(),
            "date_fiche":  parse_date(gcol("DATE_FICHE")),
            "indice":      str(gcol("INDICE") or "").strip(),
        }

    return records
