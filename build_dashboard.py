"""Build the outreach dashboard. Totals only: no names, emails or websites.

Reads leads_staging.csv and writes dashboard/index.html. Charts are inline SVG
and the CSS is embedded, so the page has no external dependencies and works
the same locally and when published.
"""
import csv
import collections
import datetime as dt
import html
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "leads_staging.csv"
OUT = HERE / "dashboard" / "index.html"
TARGET = 160  # leads per niche across 16 batches of 10
PER_BATCH = 10
START = dt.date(2026, 12, 14)  # batch 1 start, Monday
ACCENT = "#1f4e79"
SOFT = "#7fb7be"
TRACK = "#eef1f6"
NICHE_COLOURS = ["#1f4e79", "#2e86ab", "#7fb7be", "#f2a541", "#d1495b", "#6c5b7b", "#355c7d"]


def esc(s):
    return html.escape(str(s))


def bar_chart(labels, values, target):
    """Horizontal bars. Values sit outside the bar so they stay readable at any size."""
    w, label_w, value_w, row_h, bar_h = 560, 190, 56, 40, 18
    maxv = max(target, max(values) if values else 0) or 1
    track_w = w - label_w - value_w
    parts = []
    for i, (lab, val) in enumerate(zip(labels, values)):
        y = i * row_h
        bw = track_w * val / maxv
        tx = label_w - 10
        parts.append(
            f'<text x="{tx}" y="{y + bar_h}" font-size="13" fill="#1d2433" text-anchor="end">{esc(lab)}</text>'
            f'<rect x="{label_w}" y="{y}" width="{track_w}" height="{bar_h}" fill="{TRACK}" rx="9"/>'
            f'<rect x="{label_w}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="{NICHE_COLOURS[i % len(NICHE_COLOURS)]}" rx="9"/>'
            f'<text x="{w}" y="{y + bar_h}" font-size="13" font-weight="bold" fill="#1d2433" text-anchor="end">{val}</text>'
        )
    # target line
    tx = label_w + track_w * target / maxv
    parts.append(
        f'<line x1="{tx:.1f}" x2="{tx:.1f}" y1="0" y2="{len(labels) * row_h - 8}" stroke="#d1495b" stroke-dasharray="4 4"/>'
        f'<text x="{tx + 4:.1f}" y="{len(labels) * row_h + 8}" font-size="11" fill="#d1495b">target {target}</text>'
    )
    h = len(labels) * row_h + 22
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Leads per niche against a target of {target}">{"".join(parts)}</svg>'
    )


def funnel(stages):
    """Vertical funnel. Labels sit to the right of each bar, so they never disappear."""
    w, bar_w, row_h, bar_h = 560, 300, 52, 36
    maxv = max(v for _, v in stages) or 1
    parts = []
    for i, (lab, val) in enumerate(stages):
        y = i * row_h
        bw = max(bar_w * val / maxv, 6)  # keep a sliver visible at zero
        x = 0
        parts.append(
            f'<text x="0" y="{y + 23}" font-size="13" fill="#1d2433">{esc(lab)}</text>'
            f'<rect x="110" y="{y + 4}" width="{bar_w}" height="{bar_h}" fill="{TRACK}" rx="9"/>'
            f'<rect x="110" y="{y + 4}" width="{bw:.1f}" height="{bar_h}" fill="{NICHE_COLOURS[i]}" rx="9"/>'
            f'<text x="{110 + bar_w + 12}" y="{y + 27}" font-size="14" font-weight="bold" fill="#1d2433">{val}</text>'
        )
    h = len(stages) * row_h
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Funnel: {"; ".join(f"{l} {v}" for l, v in stages)}">{"".join(parts)}</svg>'
    )


def batch_grid(names, batch_counts):
    """Rows are niches, columns are batches 1 to 16. Dark = 10 leads ready, light = partly filled, empty = none yet."""
    cell, label_w, top = 36, 190, 26
    w = label_w + 16 * cell
    h = top + len(names) * cell + 4
    parts = []
    for b in range(1, 17):
        parts.append(
            f'<text x="{label_w + (b - 1) * cell + cell / 2 - 2}" y="16" font-size="11" fill="#667" text-anchor="middle">{b}</text>'
        )
    for r, name in enumerate(names):
        y = top + r * cell
        parts.append(f'<text x="0" y="{y + 22}" font-size="13" fill="#1d2433">{esc(name)}</text>')
        for b in range(1, 17):
            n = batch_counts[name].get(b, 0)
            if n >= PER_BATCH:
                fill, stroke = ACCENT, ACCENT
            elif n > 0:
                fill, stroke = SOFT, SOFT
            else:
                fill, stroke = "#ffffff", "#c9cfdb"
            parts.append(
                f'<rect x="{label_w + (b - 1) * cell + 2}" y="{y + 2}" width="{cell - 6}" height="{cell - 6}" '
                f'fill="{fill}" stroke="{stroke}" rx="5"><title>{esc(name)}, batch {b}: {n} leads</title></rect>'
            )
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Batch progress grid for 16 batches and {len(names)} niches">{"".join(parts)}</svg>'
    )
    legend = (
        '<div class="legend">'
        f'<span><i style="background:{ACCENT}"></i>Batch full (10 leads)</span>'
        f'<span><i style="background:{SOFT}"></i>Partly filled</span>'
        '<span><i class="empty"></i>No leads yet</span>'
        "</div>"
    )
    return svg + legend


def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8")))
    niches = collections.OrderedDict()
    for r in rows:
        niches.setdefault(r["niche"], []).append(r)
    names = list(niches.keys())

    today = dt.date.today()
    current_batch = max(1, min(16, (today - START).days // 7 + 1))

    def count(rs, status):
        return sum(1 for r in rs if r.get("status", "").strip().lower() == status)

    total = len(rows)
    sent = sum(count(rs, "sent") for rs in niches.values())
    replied = sum(count(rs, "replied") for rs in niches.values())
    unsub = sum(count(rs, "unsubscribed") for rs in niches.values())
    booked = sum(1 for r in rows if r.get("call_status", "").strip().lower() == "booked")
    reply_rate = f"{(replied / sent * 100):.0f}%" if sent else "–"
    conv_rate = f"{(booked / sent * 100):.1f}%" if sent else "–"

    batch_counts = {
        n: collections.Counter(int(r["batch"]) for r in rs if r.get("batch", "").isdigit())
        for n, rs in niches.items()
    }
    full_batches = sum(1 for n in names for b in range(1, 17) if batch_counts[n].get(b, 0) >= PER_BATCH)
    total_batches = len(names) * 16
    pct_full = f"{full_batches / total_batches * 100:.0f}%" if total_batches else "0%"

    table_rows = []
    for name in names:
        rs = niches[name]
        done = sum(1 for b in range(1, 17) if batch_counts[name].get(b, 0) >= PER_BATCH)
        table_rows.append(
            f"<tr><th scope='row'>{esc(name)}</th><td>{len(rs)}</td>"
            f"<td><div class='mini'><span style='width:{done / 16 * 100:.0f}%'></span></div>{done}/16</td>"
            f"<td>{count(rs, 'sent')}</td><td>{count(rs, 'replied')}</td><td>{count(rs, 'unsubscribed')}</td></tr>"
        )

    page = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="robots" content="noindex, nofollow">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Outreach dashboard</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;font-family:Arial,Helvetica,sans-serif;background:#f4f6fa;color:#1d2433}}
header{{background:{ACCENT};color:#fff;padding:28px 32px}}
header h1{{margin:0;font-size:24px}}
header p{{margin:6px 0 0;opacity:.85;font-size:14px}}
main{{max-width:1040px;margin:0 auto;padding:24px 16px 48px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px}}
.kpi{{background:#fff;border-radius:12px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.kpi .label{{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#667}}
.kpi .value{{font-size:30px;font-weight:bold;color:{ACCENT};margin-top:6px}}
.kpi .sub{{font-size:12px;color:#667;margin-top:4px}}
.panel{{background:#fff;border-radius:12px;padding:22px 24px;margin-top:18px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.panel h2{{margin:0 0 4px;font-size:16px}}
.panel .hint{{margin:0 0 14px;font-size:13px;color:#667}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.legend{{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:#445;margin-top:10px}}
.legend i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}}
.legend i.empty{{background:#fff;border:1px solid #c9cfdb}}
.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:14px;min-width:560px}}
th,td{{text-align:left;padding:10px 10px;border-bottom:1px solid #eef0f4}}
thead th{{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#667;font-weight:bold}}
tbody th{{font-weight:bold}}
.mini{{display:inline-block;width:90px;height:8px;background:{TRACK};border-radius:4px;overflow:hidden;vertical-align:middle;margin-right:8px}}
.mini span{{display:block;height:100%;background:{ACCENT}}}
footer{{margin-top:22px;font-size:12px;color:#667}}
@media (max-width:760px){{.two{{grid-template-columns:1fr}}header{{padding:22px 18px}}}}
</style></head><body>
<header>
<h1>Outreach dashboard</h1>
<p>Week {current_batch} of 16 &middot; Updated {dt.datetime.now():%d %b %Y, %H:%M}</p>
</header>
<main>
<section class="kpis" aria-label="Headline numbers">
<div class="kpi"><div class="label">Leads loaded</div><div class="value">{total}</div><div class="sub">{pct_full} of batch slots full</div></div>
<div class="kpi"><div class="label">Emails sent</div><div class="value">{sent}</div><div class="sub">this campaign</div></div>
<div class="kpi"><div class="label">Replies</div><div class="value">{replied}</div><div class="sub">reply rate {reply_rate}</div></div>
<div class="kpi"><div class="label">Booked calls</div><div class="value">{booked}</div><div class="sub">goal: 4 in 4 months</div></div>
<div class="kpi"><div class="label">Conversion</div><div class="value">{conv_rate}</div><div class="sub">{booked} booked out of {sent} sent</div></div>
<div class="kpi"><div class="label">Unsubscribed</div><div class="value">{unsub}</div><div class="sub">never emailed again</div></div>
</section>

<section class="two">
<div class="panel">
<h2>Leads per niche</h2>
<p class="hint">Dashed line marks the {TARGET}-lead target.</p>
{bar_chart(names, [len(niches[n]) for n in names], TARGET)}
</div>
<div class="panel">
<h2>Outreach funnel</h2>
<p class="hint">From leads loaded to booked calls.</p>
{funnel([("Loaded", total), ("Sent", sent), ("Replied", replied), ("Booked", booked)])}
</div>
</section>

<section class="panel">
<h2>Batch progress</h2>
<p class="hint">Each cell is one week for one niche. Hover a cell to see its count.</p>
{batch_grid(names, batch_counts)}
</section>

<section class="panel">
<h2>By niche</h2>
<div class="scroll">
<table>
<thead><tr><th>Niche</th><th>Leads</th><th>Batches full</th><th>Sent</th><th>Replies</th><th>Unsubscribed</th></tr></thead>
<tbody>{''.join(table_rows)}</tbody>
</table>
</div>
</section>

<footer>Counts only. Names and contact details are kept in the team sheet.</footer>
</main>
</body></html>
"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT} ({total} leads, {sent} sent, {replied} replies, {booked} booked)")


if __name__ == "__main__":
    main()
