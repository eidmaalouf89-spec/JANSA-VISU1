# html_renderer.py — Generate HTML from computed data using Jinja2
import json
import os
from jinja2 import Environment, FileSystemLoader, select_autoescape
from config import ConsultantDef
from svg_chart import render_bloc2_svg


def _make_env(template_dir: str) -> Environment:
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(["html"]),
    )
    # Custom filter: format large numbers with narrow non-breaking space
    def fmt_number(n):
        return f"{n:,}".replace(",", "\u202f")
    env.filters["fmt"] = fmt_number
    return env


def render_fiche(
    consultant: ConsultantDef,
    computed: dict,
    template_dir: str,
) -> str:
    """Render one consultant fiche HTML string."""
    env = _make_env(template_dir)
    tpl = env.get_template("fiche_consultant.html")

    header = computed["header"]
    bloc1  = computed["bloc1"]
    bloc2  = computed["bloc2"]
    bloc3  = computed["bloc3"]
    is_bc  = computed["is_bc"]

    # Serialise Bloc 3 lot data to JSON for the JS infographics
    def lot_to_js(lot: dict) -> dict:
        s1, s2, s3 = bloc3["s1"], bloc3["s2"], bloc3["s3"]
        return {
            "name":     lot["name"],
            "total":    lot["total"],
            s1:         lot.get(s1, 0),
            s2:         lot.get(s2, 0),
            s3:         lot.get(s3, 0),
            "HM":       lot.get("HM", 0),
            "open_ok":  lot.get("open_ok", 0),
            "open_late":lot.get("open_late", 0),
        }

    lots_js     = [lot_to_js(l) for l in bloc3["lots"]]
    critical_js = [lot_to_js(l) for l in bloc3["critical_lots"]]
    refus_js    = [
        {"name": l["name"], "pct": round(pct, 1)}
        for l, pct in bloc3["refus_lots"]
    ]

    html = tpl.render(
        consultant=consultant,
        header=header,
        bloc1=bloc1,
        bloc1_s1=bloc2["s1"],
        bloc1_s2=bloc2["s2"],
        bloc1_s3=bloc2["s3"],
        bloc2=bloc2,
        bloc2_svg=render_bloc2_svg(bloc2),
        bloc3=bloc3,
        bloc3_lots_json=json.dumps(lots_js),
        bloc3_critical_json=json.dumps(critical_js),
        bloc3_refus_json=json.dumps(refus_js),
        is_bc=is_bc,
    )
    return html


def render_index(
    fiches_meta: list[dict],
    week_num: int,
    year: int,
    template_dir: str,
) -> str:
    """Render the INDEX HTML page with links to all 14 fiches."""
    rows = ""
    for m in fiches_meta:
        rows += (
            f'<tr>'
            f'<td>{m["id"]}</td>'
            f'<td><a href="{m["filename"]}">{m["display_name"]}</a></td>'
            f'<td>{m["role"]}</td>'
            f'<td style="text-align:right">{m["total"]:,}</td>'
            f'<td style="text-align:right">{m["open_count"]:,}</td>'
            f'<td style="text-align:right">{m["open_late"]:,}</td>'
            f'</tr>\n'
        )

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<title>Index — Bilan Visa P17&amp;CO T2 — S{week_num} {year}</title>
<style>
body{{margin:0;padding:24px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:#f5f4f0;color:#1a1a1a}}
h1{{font-size:18px;font-weight:500;margin:0 0 4px}}
p{{font-size:12px;color:#6b6b6b;margin:0 0 20px}}
table{{border-collapse:collapse;width:100%;max-width:860px;background:#fff;
  border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,0.1)}}
th,td{{padding:8px 12px;border-bottom:0.5px solid rgba(0,0,0,0.08);font-size:12px}}
th{{background:#fff;font-weight:500;color:#6b6b6b;font-size:10px;
  border-bottom:1.5px solid rgba(0,0,0,0.15)}}
a{{color:#185FA5;text-decoration:none;font-weight:500}}
a:hover{{text-decoration:underline}}
</style>
</head>
<body>
<h1>P17&amp;CO TRANCHE 2 — BILAN VISA</h1>
<p>Index des fiches consultant — S{week_num} {year}</p>
<table>
<thead><tr>
  <th>#</th><th>Consultant</th><th>Rôle</th>
  <th style="text-align:right">Total docs</th>
  <th style="text-align:right">En attente</th>
  <th style="text-align:right">En retard</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>
</body>
</html>"""
    return html
