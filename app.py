#!/usr/bin/env python3
# app.py — JANSA Reporting Tool — Flask web application
# Usage:  python app.py
# Opens:  http://localhost:5173  (auto-opens browser)
#
# Architecture:
#   - One Flask server, one HTML page (SPA)
#   - POST /process  → upload ZIP → returns full JSON data for all consultants + contractors
#   - GET  /          → serves the SPA
#   - GET  /fiche/<slug>       → returns full computed data for one consultant fiche
#   - GET  /contractor/<code>  → returns full computed data for one contractor fiche
#   - GET  /print-all          → printable HTML for all consultant fiches
#   - GET  /print-contractors  → printable HTML for all contractor fiches
#   - GET  /print-combined     → printable HTML for all consultant + contractor fiches
#   PyInstaller-ready: all paths relative to sys._MEIPASS or script dir

import sys
import os
import json
import shutil
import threading
import webbrowser
import traceback
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, render_template, Response

# ── Path resolution (works both dev and PyInstaller) ──────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

from config import CONSULTANTS, EMETTEUR_NAMES, CONTRACTOR_MIN_DOCS, GED_COL_EMETTEUR, GED_COL_DATE_MODIF
from ged_reader import open_zip, extract_data_date, read_ged_rows
from gf_reader import read_gf
from rapport_merger import merge_rapport, apply_normalisation_only
from calculator import compute_all
from html_renderer import render_fiche
from gf_history_reader import load_all_gf_revisions
from contractor_calculator import compute_all_contractor
from contractor_renderer import render_contractor_fiche
from normalizer import parse_date

# ── Flask setup ───────────────────────────────────────────────────────────────
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB

# In-memory cache: stores last processed result per session
_cache = {}


@app.route('/')
def index():
    return send_from_directory(TEMPLATE_DIR, 'app.html')


@app.route('/process', methods=['POST'])
def process():
    """Receive a ZIP file, process it, return full JSON (consultants + contractors summary)."""
    if 'zip' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    zip_file = request.files['zip']
    if not zip_file.filename.endswith('.zip'):
        return jsonify({'error': 'File must be a .zip'}), 400

    import tempfile
    tmp = tempfile.mktemp(suffix='.zip')
    zip_file.save(tmp)

    temp_dir = None
    try:
        temp_dir, ged_path, gf_path = open_zip(tmp)
        data_date = extract_data_date(ged_path)
        week_num = data_date.isocalendar()[1]
        year = data_date.year

        all_rows = read_ged_rows(ged_path)
        lot_sheets, rapports = read_gf(gf_path)

        # ── PASS 1: Normalize / merge status for every row ────────────────────
        from collections import defaultdict
        for consultant in CONSULTANTS:
            c_missions = set(consultant.missions)
            c_rows = [r for r in all_rows if r.get('mission') in c_missions]
            if consultant.merge_key and consultant.merge_key in rapports:
                merge_rapport(c_rows, rapports[consultant.merge_key], consultant.is_bureau_controle)
            else:
                apply_normalisation_only(c_rows, consultant.is_bureau_controle)

        # ── Build document-mission index ──────────────────────────────────────
        doc_missions = defaultdict(list)
        for row in all_rows:
            num = (row.get("numero") or "").strip().lstrip("0") or "0"
            ind = (row.get("indice") or "").strip()
            doc_missions[(num, ind)].append(row.get("status", "EN_ATTENTE"))

        # ── MOEX actionability filter ─────────────────────────────────────────
        def moex_is_actionable(row):
            if row.get("status") != "EN_ATTENTE":
                return True
            num = (row.get("numero") or "").strip().lstrip("0") or "0"
            ind = (row.get("indice") or "").strip()
            all_statuses = doc_missions.get((num, ind), [])
            en_attente_others = sum(1 for s in all_statuses if s == "EN_ATTENTE") - 1
            return en_attente_others <= 0

        # ── PASS 2: Build per-consultant output ───────────────────────────────
        consultants_out = []

        for consultant in CONSULTANTS:
            rows = [r for r in all_rows if r.get('mission') in set(consultant.missions)]
            merged_count = 0
            rapport_total = 0

            if consultant.merge_key and consultant.merge_key in rapports:
                rapport = rapports[consultant.merge_key]
                rapport_total = len(rapport)
                rows = [r for r in rows if r.get("numero", "").strip()]
                merged_count = sum(1 for r in rows if r.get("merged"))

            if consultant.slug == "MOEX_GEMO":
                before = len(rows)
                rows = [r for r in rows if moex_is_actionable(r)]
                blocked = before - len(rows)
                print(f"  [moex] Total: {before}, Blocked upstream: {blocked}, Actionable: {len(rows)}")

            computed = compute_all(
                rows, data_date,
                merged_count=merged_count,
                total_rapport_records=rapport_total,
                is_bc=consultant.is_bureau_controle,
            )

            fiche_html = render_fiche(consultant, computed, TEMPLATE_DIR)

            h = computed['header']
            consultants_out.append({
                'id':           consultant.id,
                'slug':         consultant.slug,
                'display_name': consultant.display_name,
                'role':         consultant.role,
                'is_bc':        consultant.is_bureau_controle,
                'has_merge':    consultant.merge_key is not None,
                'total':        h['total'],
                's1':           h['s1'],
                's2':           h['s2'],
                's3':           h['s3'],
                's1_count':     h['s1_count'],
                's2_count':     h['s2_count'],
                's3_count':     h['s3_count'],
                'hm_count':     h['hm_count'],
                'open_count':   h['open_count'],
                'open_ok':      h['open_ok'],
                'open_late':    h['open_late'],
                's1_pct':       h['s1_pct'],
                's2_pct':       h['s2_pct'],
                's3_pct':       h['s3_pct'],
                'hm_pct':       h['hm_pct'],
                'open_pct':     h['open_pct'],
                'merged_count': h['merged_count'],
                'non_saisi_pct':h['non_saisi_pct'],
                'badge':        h['badge'],
                'week_num':     h['week_num'],
                'data_date_str':h['data_date_str'],
                'bloc1':        computed['bloc1'],
                'bloc2':        computed['bloc2'],
                'bloc3':        _serialise_bloc3(computed['bloc3']),
                'fiche_html':   fiche_html,
            })

        # ── CONTRACTOR PIPELINE ───────────────────────────────────────────────
        print('\n  [contractor] Starting contractor pipeline...')

        # Read extra GED columns (EMETTEUR, date_modif, NUMERO_num)
        ged_df_rows = _read_ged_for_contractors(ged_path)

        # Build numero → emetteur lookup
        num_to_emetteur = {}
        for r in ged_df_rows:
            num = r.get('NUMERO_num')
            em  = r.get('EMETTEUR', '').strip()
            if num is not None and em:
                num_to_emetteur[int(num)] = em

        print(f'  [contractor] EMETTEUR lookup: {len(num_to_emetteur):,} numeros')

        # Load GF revision history — done once, ~3–5 s
        gf_revisions = load_all_gf_revisions(gf_path, num_to_emetteur)

        # Count unique NUMEROs per emetteur
        emetteur_counts: dict = {}
        for r in ged_df_rows:
            em  = r.get('EMETTEUR', '').strip()
            num = r.get('NUMERO_num')
            if em and num is not None:
                emetteur_counts.setdefault(em, set()).add(int(num))

        active_emetteurs = sorted([
            em for em, nums in emetteur_counts.items()
            if len(nums) >= CONTRACTOR_MIN_DOCS
        ])
        print(f'  [contractor] Active emetteurs ({CONTRACTOR_MIN_DOCS}+ docs): {active_emetteurs}')

        # Enrich all_rows with EMETTEUR / NUMERO_num / date_modif from ged_df_rows
        id_to_extra = {r['id']: r for r in ged_df_rows if r.get('id')}
        for row in all_rows:
            extra = id_to_extra.get(row.get('id', ''), {})
            if extra:
                row['EMETTEUR']   = extra.get('EMETTEUR', '')
                row['NUMERO_num'] = extra.get('NUMERO_num')
                row['date_modif'] = extra.get('date_modif')

        # Compute all contractor fiches
        contractors_out = []
        for em_code in active_emetteurs:
            em_name = EMETTEUR_NAMES.get(em_code, em_code)
            print(f'  [contractor] Computing {em_code} ({em_name})...')
            try:
                data = compute_all_contractor(
                    emetteur_code=em_code,
                    emetteur_name=em_name,
                    all_rows=all_rows,
                    ged_df_rows=ged_df_rows,
                    gf_revisions=gf_revisions,
                    DATA_DATE=data_date,
                )
                fiche_html = render_contractor_fiche(
                    em_code, em_name, data, DATA_DATE=data_date
                )
                h = data['header']
                contractors_out.append({
                    'code':          em_code,
                    'name':          em_name,
                    'total':         h.get('total', 0),
                    'recidives':     h.get('recidives_actives', 0),
                    'open_ok':       h.get('open_ok', 0),
                    'open_late':     h.get('open_late', 0),
                    'vso':           h.get('vso', 0),
                    'vao':           h.get('vao', 0),
                    'ref':           h.get('ref', 0),
                    'hm':            h.get('hm', 0),
                    'pct_vso':       h.get('pct_vso', 0),
                    'pct_vao':       h.get('pct_vao', 0),
                    'pct_ref':       h.get('pct_ref', 0),
                    'pct_hm':        h.get('pct_hm', 0),
                    'pct_open':      h.get('pct_open', 0),
                    'lots_str':      h.get('lots_str', ''),
                    'week_num':      h.get('week_num', week_num),
                    'data_date_str': h.get('data_date_str', data_date.strftime('%d/%m/%Y')),
                    'bloc1':         data['bloc1'],
                    'bloc2a':        data['bloc2a'],
                    'bloc2b':        data['bloc2b'],
                    'bloc3':         data['bloc3'],
                    'fiche_html':    fiche_html,
                })
            except Exception as exc:
                print(f'  [contractor] ERROR for {em_code}: {exc}')
                traceback.print_exc()

        print(f'  [contractor] Done: {len(contractors_out)} contractor fiches')

        result = {
            'week_num':      week_num,
            'year':          year,
            'data_date_str': data_date.strftime('%d/%m/%Y'),
            'grand_total':   sum(c['total'] for c in consultants_out),
            'grand_open':    sum(c['open_count'] for c in consultants_out),
            'consultants':   consultants_out,
            'contractors':   contractors_out,
        }

        _cache['last'] = result

        # Return slim payload for fast initial response
        result_slim = {k: v for k, v in result.items()
                       if k not in ('consultants', 'contractors')}
        result_slim['consultants'] = [
            {k: v for k, v in c.items()
             if k not in ('fiche_html', 'bloc1', 'bloc2', 'bloc3')}
            for c in consultants_out
        ]
        result_slim['contractors'] = [
            {k: v for k, v in c.items()
             if k not in ('fiche_html', 'bloc1', 'bloc2a', 'bloc2b', 'bloc3')}
            for c in contractors_out
        ]
        return jsonify(result_slim)

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
    finally:
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)
        try:
            os.unlink(tmp)
        except Exception:
            pass


# ── GED CONTRACTOR READER ─────────────────────────────────────────────────────

def _read_ged_for_contractors(ged_path: str) -> list:
    """Read GED columns needed for contractor pipeline: id, EMETTEUR, NUMERO_num, date_modif."""
    import openpyxl
    from config import GED_COL, GED_COL_EMETTEUR, GED_COL_DATE_MODIF

    wb = openpyxl.load_workbook(ged_path, read_only=True, data_only=True)
    rows_out = []
    try:
        sheet_name = "Vue détaillée des documents 1"
        candidates = [s for s in wb.sheetnames if 'Vue' in s and 'document' in s.lower()]
        if sheet_name not in wb.sheetnames and candidates:
            sheet_name = candidates[0]

        ws = wb[sheet_name]
        for row in ws.iter_rows(min_row=3, values_only=True):
            r = list(row)
            id_val = r[GED_COL['id']] if len(r) > GED_COL['id'] else None
            if not id_val:
                continue

            numero     = r[GED_COL['numero']] if len(r) > GED_COL['numero'] else None
            emetteur   = r[GED_COL_EMETTEUR]  if len(r) > GED_COL_EMETTEUR  else None
            date_raw   = r[GED_COL_DATE_MODIF] if len(r) > GED_COL_DATE_MODIF else None

            numero_num = None
            if numero:
                try:
                    s = str(numero).strip().lstrip('0') or '0'
                    numero_num = int(float(s))
                except (ValueError, TypeError):
                    pass

            rows_out.append({
                'id':          str(id_val).strip(),
                'EMETTEUR':    str(emetteur).strip() if emetteur else '',
                'NUMERO_num':  numero_num,
                'date_modif':  parse_date(date_raw),
            })
    finally:
        wb.close()

    print(f'  [contractor_ged] Read {len(rows_out):,} rows with EMETTEUR info')
    return rows_out


# ── CONSULTANT FICHE ENDPOINT ─────────────────────────────────────────────────

@app.route('/fiche/<slug>')
def get_fiche(slug):
    """Return full computed data + html for one consultant fiche."""
    if 'last' not in _cache:
        return jsonify({'error': 'No data — upload a ZIP first'}), 404
    consultants = _cache['last']['consultants']
    match = next((c for c in consultants if c['slug'] == slug), None)
    if not match:
        return jsonify({'error': f'Consultant {slug!r} not found'}), 404
    payload = {
        'bloc1':      match['bloc1'],
        'bloc2':      match['bloc2'],
        'bloc3':      match['bloc3'],
        'fiche_html': match['fiche_html'],
    }
    return Response(json.dumps(payload, ensure_ascii=False), mimetype='application/json')


# ── CONTRACTOR FICHE ENDPOINT ─────────────────────────────────────────────────

@app.route('/contractor/<code>')
def get_contractor(code):
    """Return full computed data + html for one contractor fiche."""
    if 'last' not in _cache:
        return jsonify({'error': 'No data — upload a ZIP first'}), 404
    contractors = _cache['last'].get('contractors', [])
    match = next((c for c in contractors if c['code'] == code.upper()), None)
    if not match:
        return jsonify({'error': f'Contractor {code!r} not found'}), 404
    payload = {
        'bloc1':      match['bloc1'],
        'bloc2a':     match['bloc2a'],
        'bloc2b':     match['bloc2b'],
        'bloc3':      match['bloc3'],
        'fiche_html': match['fiche_html'],
    }
    return Response(json.dumps(payload, ensure_ascii=False), mimetype='application/json')


# ── PRINT ENDPOINTS ───────────────────────────────────────────────────────────

@app.route('/print-all')
def print_all():
    """Printable HTML — all consultant fiches."""
    if 'last' not in _cache:
        return 'No data — upload a ZIP first', 404
    return _build_print_page(
        title_suffix='Consultants',
        fiches=[c['fiche_html'] for c in _cache['last']['consultants']],
    )


@app.route('/print-contractors')
def print_contractors():
    """Printable HTML — all contractor fiches."""
    if 'last' not in _cache:
        return 'No data — upload a ZIP first', 404
    data = _cache['last']
    return _build_print_page(
        title_suffix='Contractors',
        fiches=[c['fiche_html'] for c in data.get('contractors', [])],
        week_num=data['week_num'],
        year=data['year'],
    )


@app.route('/print-combined')
def print_combined():
    """Printable HTML — all consultant fiches + all contractor fiches."""
    if 'last' not in _cache:
        return 'No data — upload a ZIP first', 404
    data = _cache['last']
    all_fiches = (
        [c['fiche_html'] for c in data['consultants']] +
        [c['fiche_html'] for c in data.get('contractors', [])]
    )
    return _build_print_page(
        title_suffix='Complet — Consultants + Contractors',
        fiches=all_fiches,
        week_num=data['week_num'],
        year=data['year'],
    )


# ── SHARED PRINT PAGE BUILDER ─────────────────────────────────────────────────

def _build_print_page(title_suffix: str, fiches: list,
                      week_num: int = None, year: int = None) -> Response:
    import re
    if 'last' in _cache and week_num is None:
        week_num = _cache['last']['week_num']
        year     = _cache['last']['year']
    wn = f'S{str(week_num).zfill(2)}' if week_num else ''

    parts = [f'''<!DOCTYPE html><html lang="fr"><head>
<meta charset="UTF-8">
<title>P17&CO T2 — {wn} {year or ''} — {title_suffix}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
@page {{size: A3 portrait; margin: 10mm}}
.page-break {{page-break-after: always; break-after: page}}
body {{margin: 0; padding: 0; background: #fff}}
</style>
</head><body>''']

    for i, html in enumerate(fiches):
        body_match    = re.search(r'<body[^>]*>([\s\S]*?)</body>', html, re.IGNORECASE)
        style_matches = re.findall(r'<style[^>]*>[\s\S]*?</style>', html, re.IGNORECASE)
        body_content  = body_match.group(1) if body_match else html
        styles        = '\n'.join(style_matches)
        is_last       = (i == len(fiches) - 1)
        cls = '' if is_last else ' page-break'
        parts.append(f'<div class="fiche{cls}">{styles}{body_content}</div>')

    parts.append('</body></html>')
    return Response('\n'.join(parts), mimetype='text/html')


# ── SERIALISERS ───────────────────────────────────────────────────────────────

def _serialise_bloc3(bloc3: dict) -> dict:
    """Make bloc3 JSON-serialisable."""
    s1, s2, s3 = bloc3['s1'], bloc3['s2'], bloc3['s3']

    def lot_to_dict(lot):
        return {
            'name':      lot['name'],
            'total':     lot['total'],
            's1':        lot.get(s1, 0),
            's2':        lot.get(s2, 0),
            's3':        lot.get(s3, 0),
            'hm':        lot.get('HM', 0),
            'open_ok':   lot.get('open_ok', 0),
            'open_late': lot.get('open_late', 0),
        }

    return {
        's1': s1, 's2': s2, 's3': s3,
        'lots':          [lot_to_dict(l) for l in bloc3['lots']],
        'total_row':     lot_to_dict(bloc3['total_row']),
        'health_lots':   [lot_to_dict(l) for l in bloc3['health_lots']],
        'critical_lots': [lot_to_dict(l) for l in bloc3['critical_lots']],
        'refus_lots':    [{'name': l['name'], 'pct': round(pct, 1)} for l, pct in bloc3['refus_lots']],
        'donut_ok':      bloc3['donut_ok'],
        'donut_late':    bloc3['donut_late'],
        'donut_total':   bloc3['donut_total'],
    }


def open_browser():
    import time
    time.sleep(1.2)
    webbrowser.open('http://localhost:5173')


if __name__ == '__main__':
    threading.Thread(target=open_browser, daemon=True).start()
    print('\n' + '='*55)
    print('  JANSA Reporting Tool')
    print('  → http://localhost:5173')
    print('  Ctrl+C to quit')
    print('='*55 + '\n')
    app.run(host='0.0.0.0', port=5173, debug=False)
