# contractor_calculator.py — Compute all metrics for a contractor fiche
# Follows spec JANSA_REPORTING_CONTRACTOR_SPEC_v1.md § 6

import pandas as pd
from datetime import datetime
from gf_history_reader import indice_rank, get_worst_gf_status


# ---------------------------------------------------------------------------
# STATUS NORMALISATION MAP  (GED raw → short code)
# Mirrors config.py STATUS_STANDARD but includes SOCOTEC variants
# ---------------------------------------------------------------------------

STATUS_GED_MAP = {
    'Validé sans observation':        'VSO',
    'Validé sans observation - SAS':  'VSO',
    'Favorable':                       'VSO',   # BC SOCOTEC equivalent
    'Validé avec observation':        'VAO',
    'Validé Avec Observation':        'VAO',
    'Suspendu':                        'SUS',   # → counted as VAO in bars
    'Refusé':                          'REF',
    'Défavorable':                     'REF',   # BC SOCOTEC equivalent
    'Hors Mission':                    'HM',
    'Sollicitation supplémentaire':    'HM',
    'En attente':                      'OPEN',
}

# For contractor view: SUS merges into VAO bucket for bar display
VAO_BUCKET = {'VAO', 'SUS'}
ANSWERED   = {'VSO', 'VAO', 'SUS', 'REF', 'HM'}


def _s(raw: str) -> str:
    """Normalize a GED 'status' field (already normalised by rapport_merger) into
    the short code used here.  The status field in all_rows uses INTERNAL codes
    (VSO / VAO / REF / HM / EN_ATTENTE / FAV / SUS / DEF).
    """
    if not raw:
        return 'OPEN'
    mapping = {
        'VSO': 'VSO', 'FAV': 'VSO',  # treat FAV as VSO in contractor context
        'VAO': 'VAO', 'SUS': 'VAO',  # treat SUS as VAO (reserved)
        'REF': 'REF', 'DEF': 'REF',  # treat DEF as REF (refused)
        'HM':  'HM',
        'EN_ATTENTE': 'OPEN',
    }
    return mapping.get(raw.upper(), 'OPEN')


# ---------------------------------------------------------------------------
# HELPER: build GED sub-DataFrame for one emetteur
# ---------------------------------------------------------------------------

def _build_ged_subsets(all_rows: list[dict], emetteur_code: str):
    """Return (lgd_all, lgd_visa) as lists of dicts.

    lgd_all  — all GED rows for this emetteur (raw, with EMETTEUR field)
    lgd_visa — subset where Mission and LOT are non-empty
    """
    lgd_all  = [r for r in all_rows if r.get('EMETTEUR', '').strip() == emetteur_code]
    lgd_visa = [r for r in lgd_all
                if r.get('mission', '').strip() and r.get('lot', '').strip()]
    return lgd_all, lgd_visa


# ---------------------------------------------------------------------------
# HEADER
# ---------------------------------------------------------------------------

def compute_contractor_header(lgd_all: list, lgd_visa: list,
                              lgd_gf: pd.DataFrame, DATA_DATE: datetime) -> dict:
    """Compute header KPIs for a contractor fiche."""
    total    = len(set(r.get('NUMERO_num', r.get('numero', '')) for r in lgd_all))
    gf_total = int(lgd_gf['numero'].nunique()) if len(lgd_gf) else 0

    vso = vao = ref = hm = open_ok = open_late = 0
    for r in lgd_visa:
        st = _s(r.get('status', ''))
        if   st == 'VSO': vso += 1
        elif st == 'VAO': vao += 1
        elif st == 'REF': ref += 1
        elif st == 'HM':  hm  += 1
        elif st == 'OPEN':
            dl = r.get('date_limite')
            if dl and dl.date() >= DATA_DATE.date():
                open_ok  += 1
            else:
                open_late += 1

    tot = vso + vao + ref + hm + open_ok + open_late
    if tot == 0:
        tot = 1

    def pct(n): return round(n / tot * 100, 1)

    # Count récidives actives from GF
    recidives_actives = 0
    if len(lgd_gf):
        for numero, grp in lgd_gf.groupby('numero'):
            max_ir = grp['ir'].max()
            if max_ir < 1:
                continue
            latest = grp[grp['ir'] == max_ir]
            for _, r in latest.iterrows():
                _, rank = get_worst_gf_status(r['visa_global'], r['statuts'])
                if rank <= 1:
                    recidives_actives += 1
                    break

    # Unique lots for this emetteur
    lots_set = sorted({r.get('lot', '').strip() for r in lgd_all
                       if r.get('lot', '').strip()})
    lots_str = '·'.join(lots_set[:8])
    if len(lots_set) > 8:
        lots_str += f' (+{len(lots_set)-8})'

    return {
        'total':              total,
        'gf_total':           gf_total,
        'recidives_actives':  recidives_actives,
        'vso':                vso,
        'vao':                vao,
        'ref':                ref,
        'hm':                 hm,
        'open_ok':            open_ok,
        'open_late':          open_late,
        'pct_vso':            pct(vso),
        'pct_vao':            pct(vao),
        'pct_ref':            pct(ref),
        'pct_hm':             pct(hm),
        'pct_open':           pct(open_ok + open_late),
        'lots_str':           lots_str,
        'week_num':           DATA_DATE.isocalendar()[1],
        'data_date_str':      DATA_DATE.strftime('%d/%m/%Y'),
    }


# ---------------------------------------------------------------------------
# BLOC 1 — Per-consultant view of this contractor's docs
# ---------------------------------------------------------------------------

# Mapping from GED Mission string → readable consultant label
MISSION_DISPLAY = {
    '0-Bureau de Contrôle':      'BC SOCOTEC',
    'A-Bureau de Contrôle':      'BC SOCOTEC',
    'B-Bureau de Contrôle':      'BC SOCOTEC',
    'H-Bureau de Contrôle':      'BC SOCOTEC',
    '0-BET Structure':           'BET STR TERRELL',
    'A-BET Structure':           'BET STR TERRELL',
    'B-BET Structure':           'BET STR TERRELL',
    'H-BET Structure':           'BET STR TERRELL',
    '0-AMO HQE':                 'AMO HQE LE SOMMER',
    'A-AMO HQE':                 'AMO HQE LE SOMMER',
    'B-AMO HQE':                 'AMO HQE LE SOMMER',
    'H-AMO HQE':                 'AMO HQE LE SOMMER',
    '0/A/B/H-AMO HQE':          'AMO HQE LE SOMMER',
    '0-ARCHITECTE':              'ARCHI MOX',
    'A-ARCHITECTE':              'ARCHI MOX',
    'B-ARCHITECTE':              'ARCHI MOX',
    'H-ARCHITECTE':              'ARCHI MOX',
    '0/A/B/H-ARCHITECTE':       'ARCHI MOX',
    "0-Maître d'Oeuvre EXE":    'MOEX GEMO',
    "A-Maître d'Oeuvre EXE":    'MOEX GEMO',
    "B-Maître d'Oeuvre EXE":    'MOEX GEMO',
    "H-Maître d'Oeuvre EXE":    'MOEX GEMO',
    "0/A/B/H-Maître d'Oeuvre EXE": 'MOEX GEMO',
    '0-BET Acoustique':          'BET ACOU AVLS',
    'A-BET Acoustique':          'BET ACOU AVLS',
    'B-BET Acoustique':          'BET ACOU AVLS',
    'H-BET Acoustique':          'BET ACOU AVLS',
    '0/A/B/H-BET Acoustique':   'BET ACOU AVLS',
    '0-BET Electricité':         'BET EGIS (Elec)',
    'A-BET Electricité':         'BET EGIS (Elec)',
    'B-BET Electricité':         'BET EGIS (Elec)',
    'H-BET Electricité':         'BET EGIS (Elec)',
    '0-BET CVC':                 'BET EGIS (CVC)',
    'A-BET CVC':                 'BET EGIS (CVC)',
    'B-BET CVC':                 'BET EGIS (CVC)',
    'H-BET CVC':                 'BET EGIS (CVC)',
    '0-BET Plomberie':           'BET EGIS (PLB)',
    'A-BET Plomberie':           'BET EGIS (PLB)',
    'B-BET Plomberie':           'BET EGIS (PLB)',
    'H-BET Plomberie':           'BET EGIS (PLB)',
    '0-BET Façade':              'BET ELIOTH',
    'A-BET Façade':              'BET ELIOTH',
    'B-BET Façade':              'BET ELIOTH',
    'H-BET Façade':              'BET ELIOTH',
    'A/B/H-BET Façade':         'BET ELIOTH',
    '0-BET POL':                 'BET POL DIE',
    '0-BET SPK':                 'BET SPK',
    '0-BET Ascenseur':           'BET ASC ASCAUDIT',
    'A-BET Ascenseur':           'BET ASC ASCAUDIT',
    'B-BET Ascenseur':           'BET ASC ASCAUDIT',
    'H-BET Ascenseur':           'BET ASC ASCAUDIT',
    '0/A/B/H-BET Ascenseur':    'BET ASC ASCAUDIT',
    'H51-ASC':                   'BET ASC ASCAUDIT',
    '0-BET Géotech':             'BET GÉOTECH GEOLIA',
}

IS_BC_MISSION = {
    '0-Bureau de Contrôle', 'A-Bureau de Contrôle',
    'B-Bureau de Contrôle', 'H-Bureau de Contrôle',
}


def compute_bloc1_contractor(lgd_visa: list, DATA_DATE: datetime) -> list:
    """Compute per-mission breakdown for Bloc 1 (who blocks this contractor?).

    Returns a list of dicts sorted by open_late DESC, then total DESC.
    """
    from collections import defaultdict
    groups: dict[str, list] = defaultdict(list)
    for r in lgd_visa:
        m = r.get('mission', '').strip()
        if m:
            groups[m].append(r)

    results = []
    for mission, rows in groups.items():
        is_bc = mission in IS_BC_MISSION
        vso = vao = ref = hm = open_ok = open_late = 0
        ecarts = []

        for r in rows:
            st = _s(r.get('status', ''))
            if   st == 'VSO': vso += 1
            elif st == 'VAO': vao += 1
            elif st == 'REF': ref += 1
            elif st == 'HM':  hm  += 1
            elif st == 'OPEN':
                dl = r.get('date_limite')
                if dl and dl.date() >= DATA_DATE.date():
                    open_ok  += 1
                else:
                    open_late += 1

            if st in ('VSO', 'VAO', 'REF', 'HM'):
                e = r.get('ecart_num') or r.get('ecart')
                if e is not None:
                    try:
                        ecarts.append(int(e))
                    except (TypeError, ValueError):
                        pass

        delay_moy = round(sum(ecarts) / len(ecarts), 1) if ecarts else None
        delay_max = max(ecarts) if ecarts else None

        display_name = MISSION_DISPLAY.get(mission, mission)
        # Merge duplicate display names (e.g. multiple missions for same consultant)
        results.append({
            'mission':      mission,
            'display_name': display_name,
            'is_bc':        is_bc,
            'vso':          vso,
            'vao':          vao,
            'ref':          ref,
            'hm':           hm,
            'open_ok':      open_ok,
            'open_late':    open_late,
            'total':        len(rows),
            'delay_moy':    delay_moy,
            'delay_max':    delay_max,
        })

    # Merge rows with same display_name
    merged: dict[str, dict] = {}
    for row in results:
        key = row['display_name']
        if key not in merged:
            merged[key] = row.copy()
        else:
            for f in ('vso', 'vao', 'ref', 'hm', 'open_ok', 'open_late', 'total'):
                merged[key][f] += row[f]
            # Recompute delay if possible (just keep first non-None)
            if merged[key]['delay_moy'] is None:
                merged[key]['delay_moy'] = row['delay_moy']
            if merged[key]['delay_max'] is None:
                merged[key]['delay_max'] = row['delay_max']

    results = sorted(merged.values(), key=lambda x: (-x['open_late'], -x['total']))

    # Totals row
    def _sum(field):
        return sum(r[field] for r in results)

    all_ecarts = []
    for r in lgd_visa:
        st = _s(r.get('status', ''))
        if st in ('VSO', 'VAO', 'REF', 'HM'):
            e = r.get('ecart_num') or r.get('ecart')
            if e is not None:
                try:
                    all_ecarts.append(int(e))
                except (TypeError, ValueError):
                    pass

    total_row = {
        'display_name': 'TOTAL',
        'is_bc': False,
        'vso':      _sum('vso'),
        'vao':      _sum('vao'),
        'ref':      _sum('ref'),
        'hm':       _sum('hm'),
        'open_ok':  _sum('open_ok'),
        'open_late':_sum('open_late'),
        'total':    _sum('total'),
        'delay_moy': round(sum(all_ecarts) / len(all_ecarts), 1) if all_ecarts else None,
        'delay_max': max(all_ecarts) if all_ecarts else None,
    }

    return {'rows': results, 'total': total_row}


# ---------------------------------------------------------------------------
# BLOC 2A — Active récidives (source: GrandFichier)
# ---------------------------------------------------------------------------

def compute_recidives_actives(lgd_gf: pd.DataFrame, DATA_DATE: datetime) -> list:
    """Find documents with active REF/SUS/DEF on their latest revision.

    Returns list of dicts sorted by: REF/DEF first, then last_deposit DESC.
    """
    if len(lgd_gf) == 0:
        return []

    results = []
    for numero, grp in lgd_gf.groupby('numero'):
        max_ir = grp['ir'].max()
        if max_ir < 1:
            continue  # never went past first revision

        latest_rows = grp[grp['ir'] == max_ir]

        has_ref = False
        ref_status = ''
        obs_txt = ''
        for _, r in latest_rows.iterrows():
            worst, rank = get_worst_gf_status(r['visa_global'], r['statuts'])
            if rank <= 1:   # REF(0), DEF(0), SUS(1)
                has_ref = True
                ref_status = worst
                obs_txt = r.get('obs', '')
                break

        if not has_ref:
            continue

        first_deposit = grp['date_diffusion'].min()
        last_deposit  = latest_rows['date_diffusion'].max()
        n_versions    = int(grp['ir'].nunique())
        titre         = grp.sort_values('ir', ascending=False).iloc[0]['titre']
        lot           = grp.sort_values('ir', ascending=False).iloc[0]['lot_gf']
        latest_ind    = grp.sort_values('ir', ascending=False).iloc[0]['indice']

        days_since = None
        if pd.notna(first_deposit):
            days_since = (DATA_DATE - first_deposit).days

        results.append({
            'numero':           int(numero),
            'titre':            titre,
            'lot':              lot,
            'latest_indice':    latest_ind,
            'n_versions':       n_versions,
            'status':           ref_status,
            'first_deposit':    first_deposit,
            'last_deposit':     last_deposit,
            'days_since_first': days_since,
            'obs':              (obs_txt or '')[:300],
        })

    # Sort: REF/DEF first, then last_deposit DESC (most recent first)
    results.sort(key=lambda x: (
        0 if x['status'] in ('REF', 'DEF') else 1,
        -(x['last_deposit'].timestamp() if pd.notna(x.get('last_deposit')) else 0),
    ))
    return results


# ---------------------------------------------------------------------------
# BLOC 2B — Studies in progress (source: GrandFichier)
# ---------------------------------------------------------------------------

def compute_etudes_en_cours(lgd_gf: pd.DataFrame, DATA_DATE: datetime) -> list:
    """Find multi-revision documents not yet definitively approved.

    Returns list of dicts sorted by first_deposit DESC.
    """
    if len(lgd_gf) == 0:
        return []

    results = []
    for numero, grp in lgd_gf.groupby('numero'):
        max_ir = grp['ir'].max()
        if max_ir < 1:
            continue

        latest_rows = grp[grp['ir'] == max_ir]

        all_statuts = []
        for _, r in latest_rows.iterrows():
            all_statuts.append(r['visa_global'].upper())
            all_statuts += [s.upper() for s in r['statuts']]

        # Resolved = VSO or FAV on latest, no REF/SUS/DEF
        is_resolved = (
            any(s in ('VSO', 'FAV') for s in all_statuts)
            and not any(s in ('REF', 'DEF', 'SUS') for s in all_statuts)
        )
        if is_resolved:
            continue

        # Worst status label
        worst_status = 'EN ATT'
        for s in all_statuts:
            if s in ('REF', 'DEF'):
                worst_status = 'REF'
                break
            elif s == 'SUS':
                worst_status = 'SUS'
            elif s == 'VAO' and worst_status == 'EN ATT':
                worst_status = 'VAO'

        first_deposit = grp['date_diffusion'].min()
        titre         = grp.sort_values('ir', ascending=False).iloc[0]['titre']
        lot           = grp.sort_values('ir', ascending=False).iloc[0]['lot_gf']
        latest_ind    = grp.sort_values('ir', ascending=False).iloc[0]['indice']
        n_versions    = int(grp['ir'].nunique())
        days          = (DATA_DATE - first_deposit).days if pd.notna(first_deposit) else None

        results.append({
            'numero':        int(numero),
            'titre':         titre,
            'lot':           lot,
            'latest_indice': latest_ind,
            'n_versions':    n_versions,
            'worst_status':  worst_status,
            'first_deposit': first_deposit,
            'days':          days,
        })

    # Sort by first_deposit DESC (most recent first)
    results.sort(
        key=lambda x: x['first_deposit'] if pd.notna(x.get('first_deposit'))
        else pd.Timestamp('2000-01-01'),
        reverse=True,
    )
    return results


# ---------------------------------------------------------------------------
# BLOC 3 — Monthly activity chart data
# ---------------------------------------------------------------------------

def compute_monthly_activity(lgd_all: list, lgd_visa: list,
                             DATA_DATE: datetime) -> dict:
    """Compute 12-month activity data for contractor chart.

    Returns dict with keys: labels, emit, vso, vao, ref (all lists of 12 ints).
    """
    from collections import defaultdict

    # Last 12 months ending at DATA_DATE
    months = []
    y, m = DATA_DATE.year, DATA_DATE.month
    for _ in range(12):
        months.insert(0, (y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1

    labels = [f"{y:04d}-{m:02d}" for y, m in months]
    month_idx = {(y, m): i for i, (y, m) in enumerate(months)}

    emit_counts = [0] * 12
    vso_counts  = [0] * 12
    vao_counts  = [0] * 12
    ref_counts  = [0] * 12

    # Emissions: first appearance of each NUMERO in lgd_all
    seen_numeros: set = set()
    for r in lgd_all:
        num = r.get('NUMERO_num', r.get('numero', ''))
        if num in seen_numeros:
            continue
        seen_numeros.add(num)
        dt = r.get('date_modif') or r.get('date_limite')
        if dt is None:
            continue
        key = (dt.year, dt.month)
        if key in month_idx:
            emit_counts[month_idx[key]] += 1

    # Responses given (answered rows)
    for r in lgd_visa:
        st = _s(r.get('status', ''))
        if st not in ('VSO', 'VAO', 'REF'):
            continue
        dt = r.get('date_rep')
        if dt is None:
            continue
        key = (dt.year, dt.month)
        if key not in month_idx:
            continue
        idx = month_idx[key]
        if   st == 'VSO': vso_counts[idx] += 1
        elif st == 'VAO': vao_counts[idx] += 1
        elif st == 'REF': ref_counts[idx] += 1

    return {
        'labels': labels,
        'emit':   emit_counts,
        'vso':    vso_counts,
        'vao':    vao_counts,
        'ref':    ref_counts,
    }


# ---------------------------------------------------------------------------
# ENTRY POINT — Compute all blocks for one emetteur
# ---------------------------------------------------------------------------

def compute_all_contractor(
    emetteur_code: str,
    emetteur_name: str,
    all_rows: list,
    ged_df_rows: list,       # all GED rows with EMETTEUR field
    gf_revisions: 'pd.DataFrame',
    DATA_DATE: datetime,
) -> dict:
    """Compute everything needed for one contractor fiche.

    Parameters
    ----------
    emetteur_code : str   e.g. 'LGD'
    emetteur_name : str   e.g. 'LEGENDRE'
    all_rows      : list  All normalised GED rows (with status, mission, lot)
    ged_df_rows   : list  Raw GED rows carrying EMETTEUR field
    gf_revisions  : pd.DataFrame  Full GF revision table (all emetteurs)
    DATA_DATE     : datetime

    Returns
    -------
    dict with keys: header, bloc1, bloc2a, bloc2b, bloc3
    """
    # Build subsets
    lgd_ged_raw = [r for r in ged_df_rows if r.get('EMETTEUR', '').strip() == emetteur_code]
    lgd_all     = [r for r in all_rows if r.get('EMETTEUR', '').strip() == emetteur_code]
    lgd_visa    = [r for r in lgd_all
                   if r.get('mission', '').strip() and r.get('lot', '').strip()]
    lgd_gf = gf_revisions[gf_revisions['emetteur'] == emetteur_code].copy() \
        if len(gf_revisions) else pd.DataFrame()

    header = compute_contractor_header(lgd_all, lgd_visa, lgd_gf, DATA_DATE)
    header['code'] = emetteur_code
    header['name'] = emetteur_name

    bloc1  = compute_bloc1_contractor(lgd_visa, DATA_DATE)
    bloc2a = compute_recidives_actives(lgd_gf, DATA_DATE)
    bloc2b = compute_etudes_en_cours(lgd_gf, DATA_DATE)
    bloc3  = compute_monthly_activity(lgd_all or lgd_ged_raw, lgd_visa, DATA_DATE)

    return {
        'code':   emetteur_code,
        'name':   emetteur_name,
        'header': header,
        'bloc1':  bloc1,
        'bloc2a': _serialise_bloc2(bloc2a),
        'bloc2b': _serialise_bloc2b(bloc2b),
        'bloc3':  bloc3,
    }


def _serialise_bloc2(bloc2a: list) -> list:
    """Make bloc2a JSON-serialisable (convert Timestamps to strings)."""
    out = []
    for item in bloc2a:
        d = dict(item)
        for k in ('first_deposit', 'last_deposit'):
            v = d.get(k)
            if v is not None and hasattr(v, 'strftime'):
                d[k] = v.strftime('%d/%m/%Y')
            elif v is None or (hasattr(v, '__class__') and 'NaT' in type(v).__name__):
                d[k] = None
        out.append(d)
    return out


def _serialise_bloc2b(bloc2b: list) -> list:
    """Make bloc2b JSON-serialisable."""
    out = []
    for item in bloc2b:
        d = dict(item)
        v = d.get('first_deposit')
        if v is not None and hasattr(v, 'strftime'):
            d['first_deposit'] = v.strftime('%d/%m/%Y')
        elif v is None or (hasattr(v, '__class__') and 'NaT' in type(v).__name__):
            d['first_deposit'] = None
        out.append(d)
    return out
