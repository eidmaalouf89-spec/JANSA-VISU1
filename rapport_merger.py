# rapport_merger.py — Merge RAPPORT_* statuses into GED rows for 4 special consultants
from normalizer import normalize_status, normalize_rapport_status


def merge_rapport(
    rows: list[dict],
    rapport: dict,
    is_bureau_controle: bool = False,
    exclude_empty_numero: bool = True,
) -> tuple[list[dict], int]:
    """Apply RAPPORT merge to a consultant's GED rows.

    When exclude_empty_numero=True (default), rows with an empty NUMERO are
    dropped. These cannot be matched to a RAPPORT and are incomplete GED entries.
    Brings SOCOTEC total 2701 -> 2612 per spec section 10.2.

    Returns (updated_rows, merged_count).
    """
    merged_count = 0

    if exclude_empty_numero:
        rows = [r for r in rows if r.get("numero", "").strip()]

    for row in rows:
        raw_reponse = row.get("reponse", "")
        row["status"] = normalize_status(raw_reponse, is_bureau_controle)

        if row["status"] != "EN_ATTENTE":
            continue

        numero = str(row.get("numero") or "").strip().lstrip("0") or "0"
        if not numero or numero not in rapport:
            continue

        rec = rapport[numero]
        merged_status = normalize_rapport_status(rec["statut_raw"], is_bureau_controle)
        if not merged_status:
            continue

        row["status"] = merged_status
        row["merged"] = True
        if rec["commentaire"]:
            existing = row.get("commentaire", "")
            row["commentaire"] = (
                "[Rapport PDF] " + rec["commentaire"]
                if not existing
                else existing + " | [Rapport PDF] " + rec["commentaire"]
            )
        if not row["date_rep"] and rec["date_fiche"]:
            row["date_rep"] = rec["date_fiche"]

        merged_count += 1

    return rows, merged_count


def apply_normalisation_only(rows: list[dict], is_bureau_controle: bool = False) -> list[dict]:
    """For consultants without merge: just normalize the status field."""
    for row in rows:
        raw_reponse = row.get("reponse", "")
        row["status"] = normalize_status(raw_reponse, is_bureau_controle)
    return rows
