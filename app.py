#!/usr/bin/env python3
# app.py — JANSA Reporting Tool — Flask web application
# Usage:  python app.py
# Opens:  http://localhost:5173  (auto-opens browser)
#
# Architecture:
#   - One Flask server, one HTML page (SPA)
#   - POST /process  → upload ZIP → returns full JSON data for all 14 consultants
#   - GET  /          → serves the SPA
#   - GET  /print/<slug> → returns print-ready HTML for one fiche (for PDF)
#   PyInstaller-ready: all paths relative to sys._MEIPASS or script dir

import sys
import os
import json
import shutil
import threading
import webbrowser
import traceback
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, render_template

# ── Path resolution (works both dev and PyInstaller) ──────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

from config import CONSULTANTS
from ged_reader import open_zip, extract_data_date, read_ged_rows
from gf_reader import read_gf
from rapport_merger import merge_rapport, apply_normalisation_only
from calculator import compute_all
from html_renderer import render_fiche

# ── Flask setup ───────────────────────────────────────────────────────────────
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB

# In-memory cache: stores last processed result per session
# Key: 'last'  Value: dict {week_num, year, data_date_str, consultants: [...]}
_cache = {}


@app.route('/')
def index():
    return send_from_directory(TEMPLATE_DIR, 'app.html')


@app.route('/process', methods=['POST'])
def process():
    """Receive a ZIP file, process it, return full JSON."""
    if 'zip' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    zip_file = request.files['zip']
    if not zip_file.filename.endswith('.zip'):
        return jsonify({'error': 'File must be a .zip'}), 400

    # Save to temp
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

        # ── PASS 1: Normalize / merge status for every row in all_rows ────────
        # Mutates row["status"] in-place so that all_rows reflects post-merge
        # statuses before we build the document-mission index for the MOEX filter.
        from collections import defaultdict
        for consultant in CONSULTANTS:
            c_missions = set(consultant.missions)
            c_rows = [r for r in all_rows if r.get('mission') in c_missions]
            if consultant.merge_key and consultant.merge_key in rapports:
                merge_rapport(c_rows, rapports[consultant.merge_key], consultant.is_bureau_controle)
            else:
                apply_normalisation_only(c_rows, consultant.is_bureau_controle)

        # ── Build document-mission index (uses post-merge statuses) ───────────
        # Maps (numero_normalized, indice) → list of statuses across ALL missions.
        doc_missions = defaultdict(list)
        for row in all_rows:
            num = (row.get("numero") or "").strip().lstrip("0") or "0"
            ind = (row.get("indice") or "").strip()
            doc_missions[(num, ind)].append(row.get("status", "EN_ATTENTE"))

        # ── MOEX actionability filter ─────────────────────────────────────────
        def moex_is_actionable(row):
            """A MOEX EN_ATTENTE doc is actionable only if all other missions on
            the same NUMERO+INDICE have been answered (none still EN_ATTENTE).
            Already-answered MOEX rows are always kept.
            """
            if row.get("status") != "EN_ATTENTE":
                return True
            num = (row.get("numero") or "").strip().lstrip("0") or "0"
            ind = (row.get("indice") or "").strip()
            all_statuses = doc_missions.get((num, ind), [])
            # Subtract 1 to exclude the MOEX row itself from the EN_ATTENTE count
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
                # Replicate the empty-numero filter that merge_rapport applies internally
                rows = [r for r in rows if r.get("numero", "").strip()]
                # Status already set in pass 1 — just count merged rows
                merged_count = sum(1 for r in rows if r.get("merged"))

            # MOEX filter: exclude docs still blocked upstream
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

            # Render full fiche HTML for print (embed in JSON as string)
            fiche_html = render_fiche(consultant, computed, TEMPLATE_DIR)

            h = computed['header']
            consultants_out.append({
                'id':           consultant.id,
                'slug':         consultant.slug,
                'display_name': consultant.display_name,
                'role':         consultant.role,
                'is_bc':        consultant.is_bureau_controle,
                'has_merge':    consultant.merge_key is not None,
                # Header summary (for cards)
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
                # Full computed data for fiche view
                'bloc1':        computed['bloc1'],
                'bloc2':        computed['bloc2'],
                'bloc3':        _serialise_bloc3(computed['bloc3']),
                # Pre-rendered HTML for print
                'fiche_html':   fiche_html,
            })

        result = {
            'week_num':     week_num,
            'year':         year,
            'data_date_str': data_date.strftime('%d/%m/%Y'),
            'grand_total':  sum(c['total'] for c in consultants_out),
            'grand_open':   sum(c['open_count'] for c in consultants_out),
            'consultants':  consultants_out,
        }

        _cache['last'] = result
        # Return without fiche_html to keep response fast; fiche html served separately
        result_slim = {k: v for k, v in result.items() if k != 'consultants'}
        result_slim['consultants'] = [
            {k: v for k, v in c.items() if k != 'fiche_html' and k != 'bloc1' and k != 'bloc2' and k != 'bloc3'}
            for c in consultants_out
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


@app.route('/fiche/<slug>')
def get_fiche(slug):
    """Return full computed data (bloc1/bloc2/bloc3) + html for one consultant."""
    if 'last' not in _cache:
        return jsonify({'error': 'No data — upload a ZIP first'}), 404
    consultants = _cache['last']['consultants']
    match = next((c for c in consultants if c['slug'] == slug), None)
    if not match:
        return jsonify({'error': f'Consultant {slug!r} not found'}), 404
    from flask import Response
    import json
    payload = {
        'bloc1': match['bloc1'],
        'bloc2': match['bloc2'],
        'bloc3': match['bloc3'],
        'fiche_html': match['fiche_html'],
    }
    return Response(
        json.dumps(payload, ensure_ascii=False),
        mimetype='application/json'
    )


@app.route('/print-all')
def print_all():
    """Return a single printable HTML page with all 14 fiches concatenated."""
    if 'last' not in _cache:
        return 'No data — upload a ZIP first', 404

    data = _cache['last']
    parts = []
    parts.append(f'''<!DOCTYPE html><html lang="fr"><head>
<meta charset="UTF-8">
<title>Bilan Visa P17&CO T2 — S{data["week_num"]:02d} {data["year"]} — Toutes les fiches</title>
<style>
@page {{size: A3 portrait; margin: 10mm}}
.page-break {{page-break-after: always; break-after: page}}
body {{margin: 0; padding: 0}}
</style>
</head><body>''')

    consultants = data['consultants']
    for i, c in enumerate(consultants):
        html = c['fiche_html']
        # Extract body content
        import re
        body_match = re.search(r'<body[^>]*>([\s\S]*?)</body>', html, re.IGNORECASE)
        style_matches = re.findall(r'<style[^>]*>[\s\S]*?</style>', html, re.IGNORECASE)
        body_content = body_match.group(1) if body_match else html
        styles = '\n'.join(style_matches)
        is_last = (i == len(consultants) - 1)
        cls = '' if is_last else ' page-break'
        parts.append(f'<div class="fiche{cls}">{styles}{body_content}</div>')

    parts.append('</body></html>')
    from flask import Response
    return Response('\n'.join(parts), mimetype='text/html')


def _serialise_bloc3(bloc3: dict) -> dict:
    """Make bloc3 JSON-serialisable (keys may contain status codes as dict keys)."""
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
    # Auto-open browser in a thread
    threading.Thread(target=open_browser, daemon=True).start()
    print('\n' + '='*55)
    print('  JANSA Reporting Tool')
    print('  → http://localhost:5173')
    print('  Ctrl+C to quit')
    print('='*55 + '\n')
    app.run(host='0.0.0.0', port=5173, debug=False)
