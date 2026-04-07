#!/usr/bin/env python3
# main.py — JANSA Reporting Tool
# Usage: python main.py <zip_path> [output_dir]
#
# Input:  ZIP from GrandFichier Updater pipeline
# Output: 14 consultant HTML fiches + INDEX + viewer.html
import sys
import os
import shutil
import json
import unicodedata
import re
from datetime import datetime

# Add project dir to path
sys.path.insert(0, os.path.dirname(__file__))

from config import CONSULTANTS, MISSION_TO_CONSULTANT
from ged_reader import open_zip, extract_data_date, read_ged_rows
from gf_reader import read_gf
from rapport_merger import merge_rapport, apply_normalisation_only
from calculator import compute_all
from html_renderer import render_fiche, render_index


def slugify(name: str) -> str:
    """Convert display name to filename-safe slug."""
    # Normalize unicode (remove accents)
    nfkd = unicodedata.normalize("NFKD", name)
    ascii_str = nfkd.encode("ascii", "ignore").decode("ascii")
    # Replace non-alphanumeric with underscore
    slug = re.sub(r"[^\w]+", "_", ascii_str).strip("_").upper()
    return slug


def fmt(n: int) -> str:
    """Format number with narrow non-breaking space as thousands separator."""
    return f"{n:,}".replace(",", "\u202f")


def run(zip_path: str, output_dir: str | None = None):
    print(f"\n{'='*60}")
    print(f"  JANSA Reporting Tool")
    print(f"  Input: {zip_path}")

    # ── Step 1: Open ZIP ──────────────────────────────────────────
    print("\n[1/5] Extracting ZIP...")
    temp_dir, ged_path, gf_path = open_zip(zip_path)

    try:
        # ── Step 2: Extract DATA_DATE ────────────────────────────
        print("[2/5] Extracting DATA_DATE...")
        data_date = extract_data_date(ged_path)
        week_num = data_date.isocalendar()[1]
        year = data_date.year
        print(f"  DATA_DATE = {data_date.strftime('%d/%m/%Y')} (S{week_num} {year})")

        # ── Step 3: Read GED rows ────────────────────────────────
        print("[3/5] Reading GED dump...")
        all_rows = read_ged_rows(ged_path)
        print(f"  Total GED rows: {len(all_rows):,}")

        # ── Step 4: Read GrandFichier ────────────────────────────
        print("[4/5] Reading GrandFichier...")
        lot_sheets, rapports = read_gf(gf_path)

        # ── Step 5: Generate fiches ──────────────────────────────
        print("[5/5] Generating fiches...")

        # Prepare output dir
        if not output_dir:
            zip_name = os.path.splitext(os.path.basename(zip_path))[0]
            output_dir = os.path.join(
                os.path.dirname(zip_path),
                f"REPORTING_S{week_num:02d}_{year}"
            )
        os.makedirs(output_dir, exist_ok=True)

        template_dir = os.path.join(os.path.dirname(__file__), "templates")

        fiches_meta = []
        errors = []

        for consultant in CONSULTANTS:
            print(f"  → {consultant.display_name}...", end=" ", flush=True)

            # Filter GED rows for this consultant
            rows = [r for r in all_rows if r.get("mission") in set(consultant.missions)]
            print(f"{len(rows):,} rows", end=" ", flush=True)

            if not rows:
                print("⚠ no data")
                errors.append(f"{consultant.display_name}: no rows found")
                continue

            # Apply merge or plain normalisation
            merged_count = 0
            rapport_total = 0
            if consultant.merge_key and consultant.merge_key in rapports:
                rapport = rapports[consultant.merge_key]
                rapport_total = len(rapport)
                rows, merged_count = merge_rapport(
                    rows, rapport, consultant.is_bureau_controle
                )
                print(f"merged={merged_count}", end=" ", flush=True)
            else:
                rows = apply_normalisation_only(rows, consultant.is_bureau_controle)

            # Compute all metrics
            try:
                computed = compute_all(
                    rows, data_date,
                    merged_count=merged_count,
                    total_rapport_records=rapport_total,
                    is_bc=consultant.is_bureau_controle,
                )
            except Exception as e:
                print(f"✗ compute error: {e}")
                errors.append(f"{consultant.display_name}: compute error — {e}")
                import traceback
                traceback.print_exc()
                continue

            # Render HTML
            try:
                html = render_fiche(consultant, computed, template_dir)
            except Exception as e:
                print(f"✗ render error: {e}")
                errors.append(f"{consultant.display_name}: render error — {e}")
                import traceback
                traceback.print_exc()
                continue

            # Write file
            filename = f"FICHE_{consultant.slug}_S{week_num:02d}_{year}.html"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(html)

            header = computed["header"]
            fiches_meta.append({
                "id":           consultant.id,
                "slug":         consultant.slug,
                "display_name": consultant.display_name,
                "role":         consultant.role,
                "filename":     filename,
                "total":        header["total"],
                "open_count":   header["open_count"],
                "open_late":    header["open_late"],
            })

            print(f"✓ → {filename}")

        # ── INDEX ─────────────────────────────────────────────────
        index_html = render_index(fiches_meta, week_num, year, template_dir)
        index_filename = f"INDEX_REPORTING_S{week_num:02d}_{year}.html"
        with open(os.path.join(output_dir, index_filename), "w", encoding="utf-8") as f:
            f.write(index_html)
        print(f"  → {index_filename} ✓")

        # ── VIEWER ────────────────────────────────────────────────
        viewer_html = _render_viewer(fiches_meta, week_num, year)
        viewer_filename = "viewer.html"
        with open(os.path.join(output_dir, viewer_filename), "w", encoding="utf-8") as f:
            f.write(viewer_html)
        print(f"  → {viewer_filename} ✓")

        # ── SUMMARY ───────────────────────────────────────────────
        print(f"\n{'='*60}")
        print(f"  Done. {len(fiches_meta)} fiches generated.")
        print(f"  Output: {output_dir}")
        if errors:
            print(f"\n  ⚠ {len(errors)} error(s):")
            for e in errors:
                print(f"    - {e}")
        print(f"{'='*60}\n")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _render_viewer(fiches_meta: list[dict], week_num: int, year: int) -> str:
    """Generate the viewer.html with dropdown + PDF print."""
    options = ""
    for m in fiches_meta:
        options += f'<option value="{m["filename"]}">{m["display_name"]}</option>\n'

    fiches_json = json.dumps([
        {"filename": m["filename"], "name": m["display_name"]}
        for m in fiches_meta
    ])

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<title>Viewer — Bilan Visa P17&CO T2 — S{week_num:02d} {year}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:#f5f4f0;color:#1a1a1a;height:100vh;display:flex;flex-direction:column}}
.topbar{{
  display:flex;align-items:center;gap:12px;padding:8px 16px;
  background:#fff;border-bottom:1.5px solid rgba(0,0,0,0.12);
  position:sticky;top:0;z-index:100;flex-shrink:0
}}
.topbar-title{{font-size:13px;font-weight:500;color:#185FA5;white-space:nowrap}}
.topbar-sub{{font-size:11px;color:#6b6b6b;white-space:nowrap}}
select{{
  font-size:12px;padding:5px 8px;border:1px solid rgba(0,0,0,0.2);
  border-radius:6px;background:#fff;flex:1;max-width:400px;cursor:pointer
}}
.btn{{
  font-size:12px;font-weight:500;padding:5px 14px;border-radius:6px;
  border:none;cursor:pointer;white-space:nowrap
}}
.btn-print{{background:#185FA5;color:#fff}}
.btn-print:hover{{background:#0C447C}}
.btn-index{{background:#f5f4f0;color:#185FA5;border:1px solid rgba(0,0,0,0.2)}}
iframe{{flex:1;width:100%;border:none;background:#fff}}

@media print {{
  .topbar{{display:none}}
  iframe{{display:none}}
  #print-container{{display:block !important}}
  .print-page{{page-break-after:always;page-break-inside:avoid}}
}}
#print-container{{display:none}}
@page{{size:A3 portrait;margin:10mm}}
</style>
</head>
<body>

<div class="topbar">
  <span class="topbar-title">P17&amp;CO T2 — BILAN VISA</span>
  <span class="topbar-sub">S{week_num:02d} {year}</span>
  <select id="sel" onchange="loadFiche(this.value)">
    {options}
  </select>
  <button class="btn btn-index" onclick="loadFiche('{f"INDEX_REPORTING_S{week_num:02d}_{year}.html"}')">Index</button>
  <button class="btn btn-print" onclick="printAll()">🖨 Imprimer / PDF (A3)</button>
</div>

<iframe id="frame" src="{fiches_meta[0]["filename"] if fiches_meta else ""}"></iframe>
<div id="print-container"></div>

<script>
var fiches = {fiches_json};

function loadFiche(url) {{
  document.getElementById('frame').src = url;
}}

async function printAll() {{
  var btn = document.querySelector('.btn-print');
  btn.textContent = '⏳ Chargement...';
  btn.disabled = true;

  var container = document.getElementById('print-container');
  container.innerHTML = '';

  // Load each fiche and inject into print container
  for (var i = 0; i < fiches.length; i++) {{
    try {{
      var resp = await fetch(fiches[i].filename);
      var html = await resp.text();
      // Extract body content
      var bodyMatch = html.match(/<body[^>]*>([\\s\\S]*?)</body>/i);
      var styleMatch = html.match(/<style[^>]*>([\\s\\S]*?)</style>/ig);
      var content = bodyMatch ? bodyMatch[1] : html;
      var styles = styleMatch ? styleMatch.join('\\n') : '';

      var page = document.createElement('div');
      page.className = 'print-page';
      // Inline styles + content
      page.innerHTML = styles + content;
      // Remove Chart.js script tags (charts pre-rendered as canvas won't print well)
      page.querySelectorAll('script').forEach(function(s) {{ s.remove(); }});
      container.appendChild(page);
    }} catch(e) {{
      console.error('Error loading ' + fiches[i].filename, e);
    }}
  }}

  btn.textContent = '🖨 Imprimer / PDF (A3)';
  btn.disabled = false;
  window.print();
  // Cleanup after print
  setTimeout(function() {{ container.innerHTML = ''; }}, 2000);
}}
</script>
</body>
</html>"""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python main.py <zip_path> [output_dir]")
        print("Example: python main.py run_20260406_125055.zip")
        sys.exit(1)

    zip_path = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else None

    if not os.path.isfile(zip_path):
        print(f"Error: file not found — {zip_path}")
        sys.exit(1)

    run(zip_path, out_dir)
