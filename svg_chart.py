# svg_chart.py — Pure-Python SVG stacked-bar + line chart for Bloc 2
# Replaces Chart.js canvas so the chart prints natively in all browsers.
import math
import html as _html


def _nice_max(max_val: int) -> int:
    """Round up to the next 'round' number for a clean Y-axis ceiling."""
    if max_val <= 0:
        return 100
    mag = 10 ** (len(str(max_val)) - 1)
    return math.ceil(max_val / mag) * mag


def render_bloc2_svg(bloc2: dict) -> str:
    """
    Build an inline SVG stacked bar + line chart for Bloc 2.

    bloc2 must contain: labels, totals, s1_series, s2_series, s3_series,
                        hm_series, open_series, has_hm, s1, s2, s3
    Returns an <svg>…</svg> string safe to inject with {{ bloc2_svg | safe }}.
    """
    labels   = bloc2["labels"]
    totals   = bloc2["totals"]
    s1_data  = bloc2["s1_series"]
    s2_data  = bloc2["s2_series"]
    s3_data  = bloc2["s3_series"]
    hm_data  = bloc2["hm_series"]
    op_data  = bloc2["open_series"]
    has_hm   = bloc2["has_hm"]
    s1_lbl   = bloc2["s1"]
    s2_lbl   = bloc2["s2"]
    s3_lbl   = bloc2["s3"]

    n = len(labels)
    if n == 0:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0 0 800 220" preserveAspectRatio="none" '
            'style="width:100%;height:100%;display:block">'
            '</svg>'
        )

    # ── Layout constants ─────────────────────────────────────────────────────
    W, H   = 800, 220
    PAD_L  = 44   # left  — Y-axis labels
    PAD_R  = 12   # right
    PAD_T  = 12   # top
    PAD_B  = 56   # bottom — rotated X labels
    CW     = W - PAD_L - PAD_R   # chart area width
    CH     = H - PAD_T - PAD_B   # chart area height

    slot_w = CW / n
    bar_w  = slot_w * 0.72
    bar_off = slot_w * 0.14      # left gap within slot

    max_val  = max(totals) if totals else 1
    nice_max = _nice_max(max_val)
    N_TICKS  = 5

    def fy(v):
        """Value → SVG y coordinate."""
        return PAD_T + CH - (v / nice_max * CH)

    def bx(i):
        """Bar left-edge x for bar i."""
        return PAD_L + i * slot_w + bar_off

    def bcx(i):
        """Bar centre x for bar i."""
        return bx(i) + bar_w / 2

    # ── Series (order = bottom to top of stack) ───────────────────────────────
    series = [
        (s1_data, '#5DCAA5', s1_lbl),
        (s2_data, '#EF9F27', s2_lbl),
        (s3_data, '#F09595', s3_lbl),
    ]
    if has_hm:
        series.append((hm_data, '#D3D1C7', 'HM'))
    series.append((op_data, '#B5D4F4', 'En attente'))

    p = []   # SVG parts

    p.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {W} {H}" '
        f'preserveAspectRatio="none" '
        f'style="width:100%;height:100%;display:block">'
    )

    # ── Y-axis grid lines + labels ────────────────────────────────────────────
    for i in range(N_TICKS + 1):
        v = nice_max * i / N_TICKS
        y = fy(v)
        p.append(
            f'<line x1="{PAD_L}" y1="{y:.1f}" '
            f'x2="{W - PAD_R}" y2="{y:.1f}" '
            f'stroke="rgba(0,0,0,0.06)" stroke-width="1"/>'
        )
        p.append(
            f'<text x="{PAD_L - 4}" y="{y + 3.5:.1f}" '
            f'text-anchor="end" font-size="9" fill="#aaa">'
            f'{int(v)}</text>'
        )

    # ── Stacked bars ──────────────────────────────────────────────────────────
    for i in range(n):
        bottom_y = PAD_T + CH   # start at axis base, grow upward
        for data, color, _ in series:
            v = data[i]
            if v <= 0:
                continue
            seg_h = v / nice_max * CH
            seg_y = bottom_y - seg_h
            p.append(
                f'<rect x="{bx(i):.1f}" y="{seg_y:.1f}" '
                f'width="{bar_w:.1f}" height="{seg_h:.1f}" '
                f'fill="{color}"/>'
            )
            bottom_y = seg_y

    # ── Total line ────────────────────────────────────────────────────────────
    pts = [(bcx(i), fy(totals[i])) for i in range(n)]
    if len(pts) > 1:
        d = 'M' + ' L'.join(f'{px:.1f},{py:.1f}' for px, py in pts)
        p.append(
            f'<path d="{d}" fill="none" stroke="#185FA5" '
            f'stroke-width="2.5" stroke-linejoin="round"/>'
        )
    for px, py in pts:
        p.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" '
            f'r="3" fill="#185FA5"/>'
        )

    # ── X-axis labels (rotated 40°) ───────────────────────────────────────────
    y_lbl = PAD_T + CH + 8
    for i, label in enumerate(labels):
        cx = bcx(i)
        p.append(
            f'<text transform="translate({cx:.1f},{y_lbl}) rotate(40)" '
            f'font-size="9" fill="#888" text-anchor="start">'
            f'{_html.escape(label)}</text>'
        )

    p.append('</svg>')
    return '\n'.join(p)
