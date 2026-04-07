# ged_reader.py — Read GED dump from ZIP, extract DATA_DATE
import zipfile
import tempfile
import shutil
import os
from datetime import datetime
import openpyxl
from config import GED_COL
from normalizer import parse_date


def open_zip(zip_path: str) -> tuple[str, str, str]:
    """Extract ZIP to a temp dir. Returns (temp_dir, ged_path, gf_path)."""
    temp_dir = tempfile.mkdtemp(prefix="jansa_")
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(temp_dir)
    except zipfile.BadZipFile:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise ValueError(f"Not a valid ZIP file: {zip_path}")

    ged_path = None
    gf_path = None

    for root, _, files in os.walk(temp_dir):
        for fname in files:
            full = os.path.join(root, fname)
            fl = fname.lower()
            if fl == "updated_grandfichier.xlsx":
                gf_path = full
            elif ("ged_dump" in fl or "_dump_" in fl) and fl.endswith(".xlsx"):
                ged_path = full

    if not ged_path:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise FileNotFoundError("GED dump not found in ZIP (expected GED_dump*.xlsx)")
    if not gf_path:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise FileNotFoundError("updated_grandfichier.xlsx not found in ZIP")

    return temp_dir, ged_path, gf_path


def extract_data_date(ged_path: str) -> datetime:
    """Extract DATA_DATE from the 'Détails' sheet of the GED dump.

    Looks for the row where col[1] contains 'Date & heure de la demande'
    and returns col[3] as a datetime. NEVER falls back to today's date.
    """
    wb = openpyxl.load_workbook(ged_path, read_only=True, data_only=True)
    try:
        if "Détails" not in wb.sheetnames:
            raise ValueError("Sheet 'Détails' not found in GED dump")
        ws = wb["Détails"]
        for row in ws.iter_rows(values_only=True):
            r = list(row)
            if len(r) > 3 and r[1] and "Date & heure de la demande" in str(r[1]):
                val = r[3]
                dt = parse_date(val)
                if dt:
                    return dt
                raise ValueError(f"Could not parse DATA_DATE from value: {val!r}")
        raise ValueError("Row 'Date & heure de la demande' not found in sheet 'Détails'")
    finally:
        wb.close()


def read_ged_rows(ged_path: str) -> list[dict]:
    """Read all data rows from 'Vue détaillée des documents 1'.

    Returns list of dicts with keys matching GED_COL names.
    Skips rows where col[1] (Identifiant) is empty.
    """
    wb = openpyxl.load_workbook(ged_path, read_only=True, data_only=True)
    try:
        sheet_name = "Vue détaillée des documents 1"
        if sheet_name not in wb.sheetnames:
            # Try to find it
            candidates = [s for s in wb.sheetnames if "Vue" in s and "document" in s.lower()]
            if not candidates:
                raise ValueError(f"Sheet '{sheet_name}' not found in GED dump. "
                                 f"Available: {wb.sheetnames}")
            sheet_name = candidates[0]
            print(f"  [warn] Using sheet '{sheet_name}' instead of expected name")

        ws = wb[sheet_name]
        rows = []
        # Rows 0-1 = merged headers, row 2 = column names → start data at row 3 (min_row=3 in openpyxl = row index 3)
        row_num = 0
        for row in ws.iter_rows(min_row=3, values_only=True):
            row_num += 1
            r = list(row)
            # Skip if Identifiant (col index 1) is empty
            if len(r) <= GED_COL["id"] or not r[GED_COL["id"]]:
                continue

            def get(col_key):
                idx = GED_COL[col_key]
                return r[idx] if len(r) > idx else None

            rows.append({
                "id":          str(get("id") or "").strip(),
                "lot":         str(get("lot") or "").strip(),
                "numero":      str(get("numero") or "").strip(),
                "indice":      str(get("indice") or "").strip(),
                "libelle":     str(get("libelle") or "").strip(),
                "mission":     str(get("mission") or "").strip(),
                "repondant":   str(get("repondant") or "").strip(),
                "date_limite": parse_date(get("date_limite")),
                "date_rep":    parse_date(get("date_rep")),
                "ecart":       get("ecart"),
                "reponse":     str(get("reponse") or "").strip(),
                "commentaire": str(get("commentaire") or "").strip(),
                # These are filled later by merger / normalizer
                "status":      None,
                "merged":      False,
            })

        print(f"  [ged] Read {len(rows):,} rows from '{sheet_name}'")
        return rows
    finally:
        wb.close()
