# calculator.py — Compute all metrics for a consultant fiche
import calendar
from datetime import datetime
from config import LOT_MAP, CHART_QUARTERS, HEALTH_THRESHOLDS
from normalizer import month_end, health_emoji, non_saisi_badge


# Status sets for standard vs bureau de contrôle
ANSWERED_STANDARD = {"VSO", "VAO", "REF", "HM"}
ANSWERED_BC        = {"FAV", "SUS", "DEF", "HM"}
POSITIVE_STANDARD  = {"VSO"}
POSITIVE_BC        = {"FAV"}
NEGATIVE_STANDARD  = {"REF"}
NEGATIVE_BC        = {"DEF"}
S1_STANDARD = "VSO"; S2_STANDARD = "VAO"; S3_STANDARD = "REF"
S1_BC = "FAV";       S2_BC = "SUS";       S3_BC = "DEF"


def _status_sets(is_bc):
    if is_bc:
        return ANSWERED_BC, S1_BC, S2_BC, S3_BC, NEGATIVE_BC
    return ANSWERED_STANDARD, S1_STANDARD, S2_STANDARD, S3_STANDARD, NEGATIVE_STANDARD


# ---------------------------------------------------------------------------
# HEADER
# ---------------------------------------------------------------------------

def compute_header(rows: list[dict], data_date: datetime,
                   merged_count: int, total_rapport_records: int,
                   is_bc: bool = False) -> dict:
    """Compute header summary metrics."""
    _, s1, s2, s3, neg_set = _status_sets(is_bc)

    total = len(rows)
    counts = {s1: 0, s2: 0, s3: 0, "HM": 0, "EN_ATTENTE": 0}
    open_ok = 0
    open_late = 0

    for row in rows:
        st = row.get("status", "EN_ATTENTE")
        if st in counts:
            counts[st] += 1
        else:
            counts["EN_ATTENTE"] += 1

        if st == "EN_ATTENTE":
            dl = row.get("date_limite")
            if dl:
                if dl.date() >= data_date.date():
                    open_ok += 1
                else:
                    open_late += 1

    answered = total - counts["EN_ATTENTE"]

    def pct(n, denom=None):
        d = denom if denom is not None else total
        if d == 0:
            return 0.0
        return round(n / d * 100, 1)

    # Non-saisi badge (only for 4 special consultants)
    non_saisi_pct = None
    badge = None
    if merged_count > 0 or total_rapport_records > 0:
        non_saisi_pct = pct(merged_count, total)
        badge = non_saisi_badge(non_saisi_pct)

    week_num = data_date.isocalendar()[1]

    return {
        "total":          total,
        "s1":             s1,
        "s2":             s2,
        "s3":             s3,
        "s1_count":       counts[s1],
        "s2_count":       counts[s2],
        "s3_count":       counts[s3],
        "hm_count":       counts["HM"],
        "open_count":     counts["EN_ATTENTE"],
        "open_ok":        open_ok,
        "open_late":      open_late,
        "s1_pct":         pct(counts[s1], total),
        "s2_pct":         pct(counts[s2], total),
        "s3_pct":         pct(counts[s3], total),
        "hm_pct":         pct(counts["HM"], total),
        "open_pct":       pct(counts["EN_ATTENTE"], total),
        "answered":       answered,
        "merged_count":   merged_count,
        "non_saisi_pct":  non_saisi_pct,
        "badge":          badge,
        "week_num":       week_num,
        "data_date_str":  data_date.strftime("%d/%m/%Y"),
    }


# ---------------------------------------------------------------------------
# BLOC 1 — Monthly non-cumulative table
# ---------------------------------------------------------------------------

def compute_bloc1(rows: list[dict], data_date: datetime, is_bc: bool = False) -> list[dict]:
    """Build monthly non-cumulative table from Jan 2024 to DATA_DATE month.

    Each row = {month_label, year, month, nvx_docs, s1..s3, hm, open_ok, open_late, emoji}
    Months with zero activity (no new docs AND no responses) are omitted.
    """
    _, s1, s2, s3, neg_set = _status_sets(is_bc)

    total_docs = len(rows)
    end_year, end_month = data_date.year, data_date.month
    start_year, start_month = 2024, 1

    MONTH_LABELS_FR = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun",
                       "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"]

    months = []
    y, m = start_year, start_month
    while (y, m) <= (end_year, end_month):
        months.append((y, m))
        m += 1
        if m > 12:
            m = 1
            y += 1

    result = []

    for (yr, mo) in months:
        me = month_end(yr, mo)
        mo_start = datetime(yr, mo, 1)
        is_current = (yr == end_year and mo == end_month)

        # New docs: date_limite falls in this month
        nvx = sum(1 for r in rows
                  if r.get("date_limite") and
                  r["date_limite"].year == yr and r["date_limite"].month == mo)

        # Responses given this month: date_rep in month
        # For merged rows without date_rep, we already set date_rep = date_fiche in merger
        def resp_in_month(r, status_code):
            if r.get("status") != status_code:
                return False
            dr = r.get("date_rep")
            if not dr:
                return False
            return dr.year == yr and dr.month == mo

        s1_n = sum(1 for r in rows if resp_in_month(r, s1))
        s2_n = sum(1 for r in rows if resp_in_month(r, s2))
        s3_n = sum(1 for r in rows if resp_in_month(r, s3))
        hm_n = sum(1 for r in rows if resp_in_month(r, "HM"))
        total_resp = s1_n + s2_n + s3_n + hm_n

        # Docs open at end of month:
        # open at end_M = date_limite <= end_M AND still open at end_M
        # A doc is still open at end_M if: status==EN_ATTENTE OR (date_rep > end_M and not merged)
        def is_open_at_end_of_month(r):
            dl = r.get("date_limite")
            if not dl or dl > me:
                return False
            st = r.get("status", "EN_ATTENTE")
            if st == "EN_ATTENTE":
                return True
            dr = r.get("date_rep")
            if r.get("merged"):
                return False  # merged → answered
            if dr and dr > me:
                return True  # answered after month end → still open at end of month
            return False

        open_docs = [r for r in rows if is_open_at_end_of_month(r)]
        if is_current:
            # Current month: use DATA_DATE as cutoff so ok/late matches the header exactly.
            # Docs with deadline >= DATA_DATE are on-time; docs already past it are late.
            ok_n   = sum(1 for r in open_docs
                         if r.get("date_limite") and r["date_limite"].date() >= data_date.date())
            late_n = sum(1 for r in open_docs
                         if r.get("date_limite") and r["date_limite"].date() < data_date.date())
        else:
            # Closed months: use end_of_month as cutoff (original logic — correct)
            ok_n   = sum(1 for r in open_docs if r.get("date_limite") and r["date_limite"] >= me)
            late_n = sum(1 for r in open_docs if r.get("date_limite") and r["date_limite"] < me)

        # Skip months with no activity at all
        if nvx == 0 and total_resp == 0 and not open_docs:
            continue

        # Percentages
        def pp(n, d):
            if d == 0: return None
            return round(n / d * 100, 1)

        total_open = len(open_docs)

        emoji = health_emoji(s3_n, total_resp, is_current_month=is_current)

        label_yr = str(yr)[2:]  # "24" or "25"
        result.append({
            "label":         f"{MONTH_LABELS_FR[mo-1]} {label_yr}",
            "doc_ferme":     s1_n + s2_n + s3_n + hm_n,
            "year":          yr,
            "month":         mo,
            "is_current":    is_current,
            "nvx":           nvx,
            "nvx_pct":       pp(nvx, total_docs),
            "s1":            s1_n,
            "s1_pct":        pp(s1_n, total_resp),
            "s2":            s2_n,
            "s2_pct":        pp(s2_n, total_resp),
            "s3":            s3_n,
            "s3_pct":        pp(s3_n, total_resp),
            "hm":            hm_n,
            "hm_pct":        pp(hm_n, total_resp),
            "open_ok":       ok_n,
            "open_ok_pct":   pp(ok_n, total_open),
            "open_late":     late_n,
            "open_late_pct": pp(late_n, total_open),
            "emoji":         emoji,
        })

    return result


# ---------------------------------------------------------------------------
# BLOC 2 — Cumulative chart series
# ---------------------------------------------------------------------------

def compute_bloc2(rows: list[dict], data_date: datetime, is_bc: bool = False) -> dict:
    """Build cumulative series at quarterly snapshots + DATA_DATE.

    Returns dict with keys: labels, totals, s1_series, s2_series, s3_series,
                             hm_series, open_series
    Invariant: s1+s2+s3+hm+open == total at every point.
    """
    _, s1, s2, s3, neg_set = _status_sets(is_bc)

    # Build snapshot list: predefined quarters + data_date
    snapshots = []
    dd_tuple = (data_date.year, data_date.month)
    for (label, yr, mo) in CHART_QUARTERS:
        if (yr, mo) <= dd_tuple:
            snap_dt = month_end(yr, mo)
            snapshots.append((label, snap_dt))

    # Add DATA_DATE as last point (if not already a quarter-end)
    last_label = data_date.strftime("S%V %b%y")
    last_dt = data_date
    if not snapshots or snapshots[-1][1].date() != last_dt.date():
        snapshots.append((last_label, last_dt))

    labels    = []
    totals    = []
    s1_series = []
    s2_series = []
    s3_series = []
    hm_series = []
    open_series = []

    for (label, W) in snapshots:
        W_date = W.date()

        total = sum(1 for r in rows
                    if r.get("date_limite") and r["date_limite"].date() <= W_date)

        def cum_count(status_code):
            n = 0
            for r in rows:
                if r.get("status") != status_code:
                    continue
                dl = r.get("date_limite")
                if not dl or dl.date() > W_date:
                    continue
                dr = r.get("date_rep")
                if r.get("merged"):
                    # Merged: count if date_limite <= W
                    n += 1
                elif dr and dr.date() <= W_date:
                    n += 1
            return n

        cs1 = cum_count(s1)
        cs2 = cum_count(s2)
        cs3 = cum_count(s3)
        chm = cum_count("HM")
        cop = max(0, total - cs1 - cs2 - cs3 - chm)

        labels.append(label)
        totals.append(total)
        s1_series.append(cs1)
        s2_series.append(cs2)
        s3_series.append(cs3)
        hm_series.append(chm)
        open_series.append(cop)

    # Check if HM is all zeros (omit from chart if so)
    has_hm = any(v > 0 for v in hm_series)

    return {
        "labels":     labels,
        "totals":     totals,
        "s1_series":  s1_series,
        "s2_series":  s2_series,
        "s3_series":  s3_series,
        "hm_series":  hm_series,
        "open_series":open_series,
        "has_hm":     has_hm,
        "s1": s1, "s2": s2, "s3": s3,
    }


# ---------------------------------------------------------------------------
# BLOC 3 — Per-lot breakdown
# ---------------------------------------------------------------------------

def compute_bloc3(rows: list[dict], data_date: datetime, is_bc: bool = False) -> dict:
    """Compute per-lot table + 4 infographic datasets.

    Rows with empty lot are excluded from lot table but included in header totals.
    """
    _, s1, s2, s3, neg_set = _status_sets(is_bc)
    dd_date = data_date.date()

    # Group rows by mapped lot name
    lot_data = {}  # {lot_name: {total, s1, s2, s3, hm, open_ok, open_late}}

    for row in rows:
        raw_lot = row.get("lot", "").strip()
        lot_name = LOT_MAP.get(raw_lot)
        if not lot_name:
            continue  # empty or unmapped lot — skip Bloc 3

        if lot_name not in lot_data:
            lot_data[lot_name] = {
                "name": lot_name,
                "total": 0, s1: 0, s2: 0, s3: 0, "HM": 0,
                "open_ok": 0, "open_late": 0,
            }
        d = lot_data[lot_name]
        d["total"] += 1

        st = row.get("status", "EN_ATTENTE")
        if st in d:
            d[st] += 1
        elif st == "EN_ATTENTE":
            dl = row.get("date_limite")
            if dl and dl.date() >= dd_date:
                d["open_ok"] += 1
            else:
                d["open_late"] += 1

    lots = sorted(lot_data.values(), key=lambda x: x["total"], reverse=True)

    # Totals row
    total_row = {
        "name": "TOTAL",
        "total": sum(l["total"] for l in lots),
        s1: sum(l[s1] for l in lots),
        s2: sum(l[s2] for l in lots),
        s3: sum(l[s3] for l in lots),
        "HM": sum(l["HM"] for l in lots),
        "open_ok": sum(l["open_ok"] for l in lots),
        "open_late": sum(l["open_late"] for l in lots),
    }

    # Infographic 1 — Health bars (top 15 by volume)
    health_lots = lots[:15]

    # Infographic 3 — Critical lots: top 8 by open_late desc
    critical_lots = sorted(lots, key=lambda x: x["open_late"], reverse=True)
    critical_lots = [l for l in critical_lots if l["open_late"] > 0][:8]

    # Infographic 4 — Top 5 refus/DEF rate (among answered)
    def ref_rate(l):
        answered = l[s1] + l[s2] + l[s3] + l["HM"]
        if answered == 0:
            return 0.0
        return l[s3] / answered * 100

    refus_lots = sorted(lots, key=ref_rate, reverse=True)
    refus_lots = [(l, round(ref_rate(l), 1)) for l in refus_lots if ref_rate(l) > 0][:5]

    # Donut (Infographic 2)
    total_ok   = sum(l["open_ok"] for l in lots)
    total_late = sum(l["open_late"] for l in lots)

    return {
        "lots":          lots,
        "total_row":     total_row,
        "health_lots":   health_lots,
        "critical_lots": critical_lots,
        "refus_lots":    refus_lots,
        "donut_ok":      total_ok,
        "donut_late":    total_late,
        "donut_total":   total_ok + total_late,
        "s1": s1, "s2": s2, "s3": s3,
    }


# ---------------------------------------------------------------------------
# TOP-LEVEL ORCHESTRATOR
# ---------------------------------------------------------------------------

def compute_all(rows: list[dict], data_date: datetime,
                merged_count: int = 0, total_rapport_records: int = 0,
                is_bc: bool = False) -> dict:
    """Compute all data for one consultant fiche."""
    return {
        "header": compute_header(rows, data_date, merged_count, total_rapport_records, is_bc),
        "bloc1":  compute_bloc1(rows, data_date, is_bc),
        "bloc2":  compute_bloc2(rows, data_date, is_bc),
        "bloc3":  compute_bloc3(rows, data_date, is_bc),
        "is_bc":  is_bc,
    }
