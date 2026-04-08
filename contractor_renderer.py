# contractor_renderer.py — Generate HTML fiche for one contractor
# Follows spec JANSA_REPORTING_CONTRACTOR_SPEC_v1.md § 7
# Uses pure f-string rendering (no Jinja2 dependency)

import json


# ── Color constants ───────────────────────────────────────────────────────────
C_VSO   = '#5DCAA5'
C_VAO   = '#EF9F27'
C_REF   = '#F09595'
C_HM    = '#D3D1C7'
C_OPEN  = '#B5D4F4'
C_RED_HDR = '#E24B4A'

BG_VSO  = '#E1F5EE'; TXT_VSO = '#085041'
BG_VAO  = '#FAEEDA'; TXT_VAO = '#633806'
BG_REF  = '#FCEBEB'; TXT_REF = '#791F1F'
BG_HM   = '#F1EFE8'; TXT_HM  = '#444441'
BG_OPEN = '#E6F1FB'; TXT_OPEN= '#0C447C'


def _esc(s: str) -> str:
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def _fmt(n) -> str:
    """Format integer with narrow non-breaking space thousands separator."""
    try:
        return f'{int(n):,}'.replace(',', '\u202f')
    except (TypeError, ValueError):
        return str(n)


def _pill(label: str, bg: str, txt: str) -> str:
    return (f'<span style="display:inline-flex;align-items:center;padding:1px 5px;'
            f'border-radius:10px;font-size:9px;font-weight:500;'
            f'background:{bg};color:{txt}">{_esc(label)}</span>')


def _dash_or(val, fmt_fn=None, red_if=None, suffix='') -> str:
    if val is None:
        return '—'
    s = (fmt_fn(val) if fmt_fn else str(val)) + suffix
    if red_if is not None and red_if(val):
        return f'<span style="color:{TXT_REF};font-weight:600">{s}</span>'
    return s


# ── CSS ───────────────────────────────────────────────────────────────────────
STYLES = f"""<style>
:root{{
  --t1:#1a1a1a;--t2:#6b6b6b;--t3:#999;
  --bg1:#fff;--bg2:#f5f4f0;
  --bdr:rgba(0,0,0,0.12);--bdr2:rgba(0,0,0,0.3);
  --red-hdr:{C_RED_HDR};
}}
@media(prefers-color-scheme:dark){{
  :root{{--t1:#e8e8e8;--t2:#a0a0a0;--t3:#606060;
         --bg1:#1e1e1e;--bg2:#2a2a2a;
         --bdr:rgba(255,255,255,0.12);--bdr2:rgba(255,255,255,0.3)}}
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{margin:0;padding:16px;background:var(--bg1);color:var(--t1);
     font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:11px}}
.f{{max-width:960px;margin:0 auto}}
.f table{{border-collapse:collapse;width:100%;font-size:10px}}
.f th,.f td{{padding:3px 6px;border-bottom:1px solid var(--bdr)}}
.f th{{background:var(--bg2);font-weight:600;color:var(--t2);font-size:9px;
      text-transform:uppercase;letter-spacing:.04em;text-align:center;
      border-bottom:2px solid var(--bdr2)}}
.f tbody tr:hover{{background:rgba(226,75,74,.03)}}
.r{{text-align:right;font-variant-numeric:tabular-nums}}
.p{{color:var(--t3);font-size:8.5px;text-align:right}}
.bt{{font-size:12px;font-weight:700;color:var(--t1);margin:20px 0 8px;
    padding:4px 0;border-bottom:2px solid {C_RED_HDR}}}
.ob{{display:inline-flex;align-items:center;padding:1px 5px;border-radius:10px;
    font-size:9px;font-weight:500}}
.note{{font-size:9px;color:var(--t3);margin-top:4px}}
.g2{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:4px}}
.total-row{{font-weight:700;border-top:2px solid var(--bdr2)!important}}
@media print{{
  @page{{size:A3 portrait;margin:10mm}}
  *{{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
  .no-print{{display:none!important}}
  .page-break{{page-break-after:always;break-after:page}}
  .f th{{position:static!important}}
}}
</style>"""


# ── SECTION RENDERERS ─────────────────────────────────────────────────────────

def _render_header(h: dict, code: str, name: str) -> str:
    lots = _esc(h.get('lots_str', ''))
    wk   = str(h.get('week_num', '')).zfill(2)
    dt   = _esc(h.get('data_date_str', ''))
    total = _fmt(h.get('total', 0))
    n_gf  = _fmt(h.get('gf_total', 0))
    n_rec = h.get('recidives_actives', 0)

    pct_vso  = h.get('pct_vso', 0)
    pct_vao  = h.get('pct_vao', 0)
    pct_ref  = h.get('pct_ref', 0)
    pct_hm   = h.get('pct_hm', 0)
    pct_open = h.get('pct_open', 0)
    vso = h.get('vso', 0); vao = h.get('vao', 0); ref = h.get('ref', 0)
    hm  = h.get('hm', 0);  ok  = h.get('open_ok', 0); late = h.get('open_late', 0)

    rec_color = TXT_REF if n_rec > 0 else TXT_VSO
    rec_bg    = BG_REF  if n_rec > 0 else BG_VSO

    bar = f"""<div style="display:flex;border-radius:4px;overflow:hidden;height:7px;margin:8px 0 4px">
  <div style="flex:{pct_vso};background:{C_VSO}"></div>
  <div style="flex:{pct_vao};background:{C_VAO}"></div>
  <div style="flex:{pct_ref};background:{C_REF}"></div>
  <div style="flex:{pct_hm}; background:{C_HM}"></div>
  <div style="flex:{pct_open};background:{C_OPEN}"></div>
</div>
<div style="display:flex;gap:10px;flex-wrap:wrap;font-size:9px;color:var(--t2)">
  <span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{C_VSO};margin-right:3px"></span>VSO {_fmt(vso)} ({pct_vso}%)</span>
  <span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{C_VAO};margin-right:3px"></span>VAO {_fmt(vao)} ({pct_vao}%)</span>
  <span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{C_REF};margin-right:3px"></span>REF {_fmt(ref)} ({pct_ref}%)</span>
  <span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{C_HM}; margin-right:3px"></span>HM {_fmt(hm)} ({pct_hm}%)</span>
  <span><span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:{C_OPEN};margin-right:3px"></span>En attente {_fmt(ok+late)} ({pct_open}%)</span>
</div>"""

    return f"""<div style="display:flex;justify-content:space-between;align-items:flex-start;
              margin-bottom:10px;border-bottom:3px solid {C_RED_HDR};padding-bottom:8px">
  <div>
    <p style="font-size:9px;color:var(--t3);margin:0;letter-spacing:.5px;font-weight:700">
      P17&amp;CO TRANCHE 2 — DOSSIER CONTRACTOR
    </p>
    <p style="font-size:22px;font-weight:700;margin:3px 0 0;letter-spacing:-.3px">
      {_esc(name)} <span style="font-size:14px;font-weight:400;color:var(--t2)">({_esc(code)})</span>
    </p>
    <p style="font-size:11px;color:var(--t2);margin:2px 0 0">
      Lots {lots} — GED+GF AxeoBIM — S{wk} {dt}
    </p>
  </div>
  <div style="text-align:right;min-width:120px">
    <p style="font-size:9px;color:var(--t3);margin:0">Docs émis (GED)</p>
    <p style="font-size:30px;font-weight:700;margin:0;color:{C_RED_HDR};line-height:1.1">{total}</p>
    <p style="font-size:9px;color:var(--t3);margin:2px 0 0">
      {n_gf} matchés GF &middot;
      <span style="background:{rec_bg};color:{rec_color};padding:1px 5px;border-radius:6px;font-weight:600">{n_rec} récidives actives</span>
    </p>
  </div>
</div>
{bar}"""


def _render_bloc1(bloc1: dict) -> str:
    rows = bloc1.get('rows', [])
    total = bloc1.get('total', {})
    if not rows:
        return '<p class="note">Aucune donnée de mission disponible.</p>'

    def row_html(r, is_total=False):
        cls = ' class="total-row"' if is_total else ''
        name = r.get('display_name', '')
        is_bc = r.get('is_bc', False)
        ref_v = r.get('ref', 0)
        vao_v = r.get('vao', 0)
        vso_v = r.get('vso', 0)
        hm_v  = r.get('hm', 0)
        ok_v  = r.get('open_ok', 0)
        late_v= r.get('open_late', 0)
        tot_v = r.get('total', 0)
        dm    = r.get('delay_moy')
        dx    = r.get('delay_max')

        ref_html  = f'<span style="color:{TXT_REF};font-weight:600">{_fmt(ref_v)}</span>' if ref_v else '—'
        ok_html   = _pill(f'{ok_v} ok', BG_VSO, TXT_VSO) if ok_v else '—'
        late_html = _pill(f'{late_v} retard', BG_REF, TXT_REF) if late_v else '—'
        dm_html   = _dash_or(dm, lambda v: f'{v:+.0f}j' if v else '—',
                              red_if=lambda v: v is not None and v > 30)
        dx_html   = _dash_or(dx, lambda v: f'{v:+.0f}j' if v else '—',
                              red_if=lambda v: v is not None and v > 60)
        bc_note   = (' <span style="font-size:8px;color:var(--t3)">(FAV/SUS/DEF)</span>'
                     if is_bc else '')

        return (f'<tr{cls}>'
                f'<td>{_esc(name)}{bc_note}</td>'
                f'<td class="r">{ref_html}</td>'
                f'<td class="r">{_fmt(vao_v) if vao_v else "—"}</td>'
                f'<td class="r">{_fmt(vso_v) if vso_v else "—"}</td>'
                f'<td class="r">{_fmt(hm_v) if hm_v else "—"}</td>'
                f'<td class="r">{ok_html}</td>'
                f'<td class="r">{late_html}</td>'
                f'<td class="r">{dm_html}</td>'
                f'<td class="r">{dx_html}</td>'
                f'<td class="r">{_fmt(tot_v)}</td>'
                f'</tr>')

    body = ''.join(row_html(r) for r in rows)
    body += row_html(total, is_total=True)

    return f"""<table>
<thead><tr>
  <th style="text-align:left">Consultant</th>
  <th>REF/DEF</th><th>VAO/SUS</th><th>VSO/FAV</th><th>HM</th>
  <th>Open ok</th><th>Open retard</th>
  <th>Délai moy.</th><th>Délai max</th><th>Total</th>
</tr></thead>
<tbody>{body}</tbody>
</table>"""


def _render_bloc2a(bloc2a: list, DATA_DATE=None) -> str:
    if not bloc2a:
        return (f'<div style="background:{BG_VSO};border-radius:6px;padding:8px 12px;'
                f'color:{TXT_VSO};font-size:10px;font-weight:600">'
                f'✓ Aucune récidive active sur ce dossier</div>')

    n_ref = sum(1 for r in bloc2a if r.get('status') in ('REF', 'DEF'))
    n_sus = sum(1 for r in bloc2a if r.get('status') == 'SUS')

    cutoff_recent = None
    cutoff_old    = None
    if DATA_DATE:
        from datetime import timedelta
        cutoff_recent = DATA_DATE - timedelta(days=90)
        cutoff_old    = DATA_DATE - timedelta(days=180)

    rows_html = ''
    for r in bloc2a:
        num     = r.get('numero', '')
        titre   = _esc(str(r.get('titre', ''))[:48])
        lot     = _esc(r.get('lot', ''))
        ind     = _esc(r.get('latest_indice', ''))
        ver     = r.get('n_versions', '')
        status  = r.get('status', '')
        days    = r.get('days_since_first')
        last_d  = r.get('last_deposit')

        # Determine row style
        row_style = ''
        if last_d and cutoff_old:
            from datetime import datetime
            try:
                ld_dt = datetime.strptime(last_d, '%d/%m/%Y') if isinstance(last_d, str) else last_d
                if ld_dt < cutoff_old:
                    row_style = 'opacity:.55'
            except Exception:
                pass

        last_bold = ''
        if last_d and cutoff_recent:
            from datetime import datetime
            try:
                ld_dt = datetime.strptime(last_d, '%d/%m/%Y') if isinstance(last_d, str) else last_d
                if ld_dt >= cutoff_recent:
                    last_bold = 'font-weight:700'
            except Exception:
                pass

        if status in ('REF', 'DEF'):
            pill_bg, pill_txt = BG_REF, TXT_REF
        else:
            pill_bg, pill_txt = BG_VAO, TXT_VAO

        status_pill = _pill(status, pill_bg, pill_txt)
        days_str = _fmt(days) if days is not None else '—'
        last_str = _esc(last_d) if last_d else '—'

        rows_html += (f'<tr style="{row_style}">'
                      f'<td class="r">{_fmt(num)}</td>'
                      f'<td>{titre}</td>'
                      f'<td>{lot}</td>'
                      f'<td style="text-align:center;font-weight:700">{ind}</td>'
                      f'<td class="r">{ver}</td>'
                      f'<td class="r" style="{last_bold}">{last_str}</td>'
                      f'<td style="text-align:center">{status_pill}</td>'
                      f'<td class="r">{days_str}j</td>'
                      f'</tr>')

    footer = f'<p class="note" style="margin-top:5px">' \
             f'Source : GrandFichier. {len(bloc2a)} total, dont {n_ref} REF et {n_sus} SUS.</p>'

    return f"""<table>
<thead><tr>
  <th>N° doc</th><th style="text-align:left">Titre</th><th>Lot</th>
  <th>Ind.</th><th>Ver.</th><th>Dernier dépôt</th><th>Statut</th><th>Depuis 1er</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>{footer}"""


def _render_bloc2b(bloc2b: list, DATA_DATE=None) -> str:
    if not bloc2b:
        return '<p class="note">Aucune étude multi-indice en cours.</p>'

    cutoff_recent = None
    cutoff_old    = None
    if DATA_DATE:
        from datetime import timedelta
        cutoff_recent = DATA_DATE - timedelta(days=90)
        cutoff_old    = DATA_DATE - timedelta(days=180)

    STATUS_PILL = {
        'REF':    (BG_REF,  TXT_REF,  'REF'),
        'SUS':    (BG_VAO,  TXT_VAO,  'SUS'),
        'VAO':    ('#FAEEDA', '#633806', 'VAO'),
        'EN ATT': (BG_OPEN, TXT_OPEN, 'En att.'),
    }

    rows_html = ''
    for r in bloc2b[:80]:   # cap at 80 rows
        num    = r.get('numero', '')
        titre  = _esc(str(r.get('titre', ''))[:48])
        lot    = _esc(r.get('lot', ''))
        ind    = _esc(r.get('latest_indice', ''))
        ver    = r.get('n_versions', '')
        ws     = r.get('worst_status', 'EN ATT')
        days   = r.get('days')
        first  = r.get('first_deposit')

        row_style = ''
        first_bold = ''
        if first and cutoff_old:
            from datetime import datetime
            try:
                fd_dt = datetime.strptime(first, '%d/%m/%Y') if isinstance(first, str) else first
                if fd_dt < cutoff_old:
                    row_style = 'opacity:.55'
                elif cutoff_recent and fd_dt >= cutoff_recent:
                    first_bold = 'font-weight:700'
            except Exception:
                pass

        bg, txt, lbl = STATUS_PILL.get(ws, (BG_OPEN, TXT_OPEN, ws))
        status_pill = _pill(lbl, bg, txt)
        first_str = _esc(first) if first else '—'
        days_str  = _fmt(days) + 'j' if days is not None else '—'

        rows_html += (f'<tr style="{row_style}">'
                      f'<td class="r">{_fmt(num)}</td>'
                      f'<td>{titre}</td>'
                      f'<td>{lot}</td>'
                      f'<td style="text-align:center;font-weight:700">{ind}</td>'
                      f'<td class="r">{ver}</td>'
                      f'<td class="r" style="{first_bold}">{first_str}</td>'
                      f'<td style="text-align:center">{status_pill}</td>'
                      f'<td class="r">{days_str}</td>'
                      f'</tr>')

    more = ''
    if len(bloc2b) > 80:
        more = f'<p class="note" style="margin-top:4px">+ {len(bloc2b)-80} études supplémentaires non affichées.</p>'

    return f"""<table>
<thead><tr>
  <th>N° doc</th><th style="text-align:left">Titre</th><th>Lot</th>
  <th>Ind.</th><th>Ver.</th><th>1er dépôt</th><th>Statut</th><th>Âge</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>{more}"""


def _render_bloc3_chart(bloc3: dict, code: str) -> str:
    """Render a Chart.js bar+line combo for monthly activity."""
    chart_id = f'chart-{code}'
    labels_js  = json.dumps(bloc3.get('labels', []))
    emit_js    = json.dumps(bloc3.get('emit', []))
    vso_js     = json.dumps(bloc3.get('vso', []))
    vao_js     = json.dumps(bloc3.get('vao', []))
    ref_js     = json.dumps(bloc3.get('ref', []))

    return f"""<div style="position:relative;height:230px">
  <canvas id="{chart_id}"></canvas>
</div>
<script>
(function(){{
  const ctx = document.getElementById('{chart_id}');
  if(!ctx) return;
  new Chart(ctx, {{
    data:{{
      labels:{labels_js},
      datasets:[
        {{type:'bar',  label:'VSO/FAV', data:{vso_js},  backgroundColor:'{C_VSO}', stack:'r', order:2}},
        {{type:'bar',  label:'VAO/SUS', data:{vao_js},  backgroundColor:'{C_VAO}', stack:'r', order:2}},
        {{type:'bar',  label:'REF/DEF', data:{ref_js},  backgroundColor:'{C_REF}', stack:'r', order:2}},
        {{type:'line', label:'Émissions', data:{emit_js},
          borderColor:'#185FA5', backgroundColor:'rgba(181,212,244,0.12)',
          borderWidth:1.5, borderDash:[4,3], pointRadius:2, fill:true, order:1}},
      ]
    }},
    options:{{
      responsive:true, maintainAspectRatio:false,
      interaction:{{mode:'index', intersect:false}},
      plugins:{{legend:{{position:'bottom',labels:{{boxWidth:10,font:{{size:9}}}}}}}},
      scales:{{
        x:{{stacked:true, ticks:{{font:{{size:9}}}}}},
        y:{{stacked:true, title:{{display:true, text:'Docs', font:{{size:9}}}}, ticks:{{font:{{size:9}}}}}}
      }}
    }}
  }});
}})();
</script>"""


# ── FULL FICHE ────────────────────────────────────────────────────────────────

def render_contractor_fiche(
    emetteur_code: str,
    emetteur_name: str,
    data: dict,
    DATA_DATE=None,
) -> str:
    """Render the full standalone HTML fiche for one contractor.

    Parameters
    ----------
    emetteur_code : str   e.g. 'LGD'
    emetteur_name : str   e.g. 'LEGENDRE'
    data : dict           Output of compute_all_contractor()
    DATA_DATE : datetime  Used for date comparisons in tables

    Returns
    -------
    str — complete HTML document
    """
    h      = data.get('header', {})
    bloc1  = data.get('bloc1', {})
    bloc2a = data.get('bloc2a', [])
    bloc2b = data.get('bloc2b', [])
    bloc3  = data.get('bloc3', {})

    wk = str(h.get('week_num', '')).zfill(2)
    yr = h.get('data_date_str', '')[-4:] if h.get('data_date_str') else ''

    header_html = _render_header(h, emetteur_code, emetteur_name)
    b1_html     = _render_bloc1(bloc1)
    b2a_html    = _render_bloc2a(bloc2a, DATA_DATE)
    b2b_html    = _render_bloc2b(bloc2b, DATA_DATE)
    b3_html     = _render_bloc3_chart(bloc3, emetteur_code)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dossier Contractor {_esc(emetteur_name)} ({_esc(emetteur_code)}) — S{wk} {yr}</title>
{STYLES}
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
</head>
<body>
<div class="f">

{header_html}

<p class="bt">Bloc 1 — Par consultant : qui traite les documents {_esc(emetteur_name)} ?</p>
{b1_html}

<p class="bt" style="margin-top:22px">Bloc 2 — Analyse des révisions (source : GrandFichier)</p>
<div class="g2">
  <div>
    <p style="font-size:10px;font-weight:600;margin-bottom:6px;color:var(--t2)">2A — Récidives actives (REF/SUS sur dernier indice)</p>
    {b2a_html}
  </div>
  <div>
    <p style="font-size:10px;font-weight:600;margin-bottom:6px;color:var(--t2)">2B — Études multi-indice non résolues</p>
    {b2b_html}
  </div>
</div>

<p class="bt" style="margin-top:22px">Bloc 3 — Activité mensuelle : émissions vs réponses (12 derniers mois)</p>
{b3_html}

</div>
</body>
</html>"""
