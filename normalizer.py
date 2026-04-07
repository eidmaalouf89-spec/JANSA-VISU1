# normalizer.py — Status normalization, date/écart parsing
from datetime import datetime
from config import STATUS_STANDARD, STATUS_BUREAU_CONTROLE, RAPPORT_STATUS_REMAP_SOCOTEC


def normalize_status(raw: str, is_bureau_controle: bool = False) -> str:
    """Normalize a raw GED 'Réponse' string to a status code."""
    if not raw:
        return "EN_ATTENTE"
    s = str(raw).strip()
    mapping = STATUS_BUREAU_CONTROLE if is_bureau_controle else STATUS_STANDARD
    if s in mapping:
        return mapping[s]
    # Fallback: try case-insensitive
    s_lower = s.lower()
    for key, code in mapping.items():
        if key.lower() == s_lower:
            return code
    # Unknown → treat as EN_ATTENTE
    return "EN_ATTENTE"


def normalize_rapport_status(raw: str, is_bureau_controle: bool = False) -> str:
    """Normalize a RAPPORT STATUT_NORM to display code.

    RAPPORT sheets already store VSO/VAO/REF/HM.
    For SOCOTEC, remap to FAV/SUS/DEF.
    """
    if not raw:
        return None
    s = str(raw).strip().upper()
    if is_bureau_controle:
        return RAPPORT_STATUS_REMAP_SOCOTEC.get(s, None)
    # Standard consultants: accept VSO/VAO/REF/HM as-is
    if s in ("VSO", "VAO", "REF", "HM"):
        return s
    return None


def parse_date(v) -> datetime | None:
    """Parse a date value from openpyxl (datetime obj or string)."""
    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, str):
        s = v.strip()
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
    return None


def parse_ecart(v) -> int | None:
    """Parse écart (signed int, may have +/- prefix or spaces)."""
    if v is None:
        return None
    try:
        return int(str(v).replace("+", "").replace(" ", "").replace("\xa0", ""))
    except (ValueError, TypeError):
        return None


def month_end(year: int, month: int) -> datetime:
    """Return the last moment of a given month (23:59:59)."""
    import calendar
    last_day = calendar.monthrange(year, month)[1]
    return datetime(year, month, last_day, 23, 59, 59)


def health_emoji(ref_count: int, total_answered: int, is_current_month: bool = False) -> str:
    """Return health emoji based on REF/DEF ratio."""
    if is_current_month:
        return "⏳"
    if total_answered == 0:
        return "⚪"
    pct = ref_count / total_answered * 100
    if pct < 10:
        return "🟢"
    elif pct <= 20:
        return "🟡"
    else:
        return "🔴"


def non_saisi_badge(pct: float) -> dict:
    """Return badge dict {emoji, bg, text} for non-saisi-GED indicator."""
    if pct < 5.0:
        return {"emoji": "🟢", "bg": "#E1F5EE", "text": "#085041"}
    elif pct <= 10.0:
        return {"emoji": "🟡", "bg": "#FAEEDA", "text": "#633806"}
    else:
        return {"emoji": "🔴", "bg": "#FCEBEB", "text": "#791F1F"}
