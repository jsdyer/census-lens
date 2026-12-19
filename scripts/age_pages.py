"""Build the age directory, linked place profiles and source rows offline."""
import csv
from html import escape
import json
from xml.etree import ElementTree as ET

BASE = 'https://coolcode.ca/census-lens/'
TABLE = 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710014801'
GROUPS = ('children', 'seniors')
BOUNDARIES = ('Areas follow 2021 census metropolitan area (CMA) or census agglomeration (CA) '
              'boundaries and can extend beyond the municipality.')


def write(stage, path, title, intro, body):
    folder = stage / path
    folder.mkdir(parents=True, exist_ok=True)
    url = BASE + path + '/'
    (folder / 'index.html').write_text(f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | Census Lens</title><meta name="description" content="{escape(intro, quote=True)}">
<link rel="canonical" href="{url}"><link rel="stylesheet" href="/census-lens/style.css">
<script defer src="/census-lens/ages.js"></script></head><body class="ages">
<header><nav><a href="/">CoolCode</a> <a href="/census-lens/">Census Lens</a></nav>
<div class="heading"><p class="over">July 1 population estimates · Statistics Canada</p>
<h1>{escape(title)}</h1><p>{escape(intro)}</p></div></header>
<main>{body}<p><a href="{TABLE}">Statistics Canada, table 17-10-0148-01</a> ·
<a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a></p>
<p><a href="/census-lens/">Compare 2021 Census community profiles</a></p></main></body></html>''', encoding='utf-8')
    return url


def complete(row):
    return row.get('total') and all(row[k] is not None for k in GROUPS)


def share(row, group):
    return 100 * row[group] / row['total']


def leader(row):
    return ('More children' if row['children'] > row['seniors'] else
            'More seniors' if row['seniors'] > row['children'] else 'Equal counts')


def history(years, dates):
    first, last = dates[0], dates[-1]
    row = years[last]
    gap = row['seniors'] - row['children']
    summary = (f'In {last}, the estimated counts were equal.' if not gap else
               f'In {last}, there were {abs(gap):,} more ' +
               ('seniors than children.' if gap > 0 else 'children than seniors.'))
    if first == last:
        return summary
    group = 'seniors'
    summary += (f' From {first} to {last}, the share aged 65 or older went from '
                f'{share(years[first], group):.1f}% to {share(row, group):.1f}%.')
    changes = [(a, b) for a, b in zip(dates, dates[1:])
               if int(b) == int(a) + 1 and leader(years[a]) != leader(years[b])]
    if changes:
        a, b = changes[-1]
        summary += (f' The latest annual switch was from '
                    f'<a href="#y{a}">{leader(years[a]).lower()} in {a}</a> to '
                    f'<a href="#y{b}">{leader(years[b]).lower()} in {b}</a>.')
    return summary


def chart(years, dates):
    # Both groups start at zero on the same scale. Exclude incomplete years
    # from comparisons but keep all available values in the source table.
    peaks = [max((share(years[y], k) if pct else years[y][k])
                 for y in dates for k in GROUPS) or 1 for pct in (True, False)]
    bars = []
    for year in dates:
        row = years[year]
        pair = []
        for k in GROUPS:
            pct = share(row, k)
            count = row[k]
            pair.append(f'<span class="track {k}"><i style="--share:{100*pct/peaks[0]:.5f}%;'
                        f'--count:{100*count/peaks[1]:.5f}%"></i></span>'
                        f'<span class="value"><span class="age-label">{"Age 0–14" if k == "children" else "Age 65+"} </span><span class="pct">{pct:.1f}%</span>'
                        f'<span class="number">{count:,}</span></span>')
        bars.append(f'<a class="pair" href="#y{year}"><b>{year}</b>{"".join(pair)}</a>')
    return f'''<section id="trend"><h2>Children and seniors over time</h2>
<p>{history(years, dates)}</p>
<label id="measure-box" hidden>Compare by <select id="measure"><option value="share">Share of all residents</option>
<option value="count">Number of residents</option></select></label>
<p class="fine">Both bars start at zero and use the same scale. Each year links to the counts below.
Only years with both groups and a population total appear here.</p>
<div class="pair key"><b>July 1</b><b>Age 0–14</b><b>Age 65+</b></div>
{''.join(bars)}</section>'''


def evidence(stage, path, code, place, checked):
    folder = stage / path
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    with (folder / 'estimates.csv').open('w', newline='', encoding='utf-8') as f:
        out = csv.writer(f)
        out.writerow(['DGUID', 'Area', 'July 1 year', 'Age 0–14', 'Age 65+', 'All ages', 'Source', 'Retrieved'])
        for year, row in sorted(place['years'].items(), reverse=True):
            values = [row[k] for k in (*GROUPS, 'total')]
            out.writerow([code, place['name'], year, *values, TABLE, checked])
            cells = ''.join('<td>' + ('Unavailable' if v is None else f'{v:,}') + '</td>' for v in values)
            rows.append(f'<tr id="y{year}"><th scope="row">{year}</th>{cells}</tr>')
    return f'''<section id="counts"><h2>Check the annual estimates</h2>
<p>{BOUNDARIES} Find geography <strong>{escape(code)}</strong> in
<a href="{TABLE}">table 17-10-0148-01</a> and select “Total - gender”.
Divide each age count by the all-ages estimate for the same July 1 to get its share.
Other ages are included in the denominator. Statistics Canada may revise estimates. Retrieved {escape(checked)}.</p>
<p><a href="estimates.csv" download="{code}-age-estimates.csv">Download these source rows (CSV)</a> · <a href="#trend">Back to chart</a></p>
<table><thead><tr><th>July 1</th><th>Age 0–14</th><th>Age 65+</th><th>All ages</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section>'''


def peers(code, year, places):
    target = share(places[code]['years'][year], 'seniors')
    others = []
    for key, place in places.items():
        row = place['years'].get(year, {})
        if key != code and complete(row):
            pct = share(row, 'seniors')
            others.append((abs(pct-target), place['name'], key, pct))
    links = ''.join(f'<li><a href="../{key.lower()}/">{escape(name)}</a> · {pct:.1f}%</li>'
                    for _, name, key, pct in sorted(others)[:4])
    if not links:
        return ''
    return f'''<h2>Similar shares aged 65+ in {year}</h2>
<p>These areas are closest to {target:.1f}% among the areas with complete estimates that year.
The comparison uses unrounded shares.</p><ul>{links}</ul>'''


def directory(places, dates, year, checked):
    groups = {label: [] for label in ('More children', 'More seniors', 'Equal counts', 'Other years')}
    for code in sorted(dates, key=lambda key: places[key]['name']):
        place = places[code]
        date = dates[code][-1]
        row = place['years'][date]
        label = leader(row) if date == year else 'Other years'
        groups[label].append(f'<li><a href="{code.lower()}/">{escape(place["name"])}</a>'
                             f'<br>{date} · Ages 0–14 {share(row,"children"):.1f}% · Ages 65+ {share(row,"seniors"):.1f}%</li>')
    n = len(dates) - len(groups['Other years'])
    intro = (f'On July 1, {year}, children aged 0–14 outnumbered seniors in {len(groups["More children"])} '
             f'of {n} areas with complete estimates. Residents aged 65 or older outnumbered children in '
             f'{len(groups["More seniors"])} areas.')
    sections = ''.join(f'<section><h2>{label}</h2><ul class="area-list">{"".join(items)}</ul></section>'
                       for label, items in groups.items() if items)
    return intro, f'''<p>{BOUNDARIES} Groups use counts before rounding. Shares use all residents.
Choose an area to see how its age mix changed and download the annual counts. Retrieved {escape(checked)}.</p>
<div id="filter-box" hidden><label>Find an area or province <input type="search" id="find-area"></label>
<p id="matches" role="status"></p></div>{sections}'''


def build_ages(stage):
    edition = json.loads((stage / 'data/age-estimates.json').read_text())
    places = edition['places']
    checked = edition['checked']
    dates = {code: sorted(y for y, row in p['years'].items() if complete(row)) for code, p in places.items()}
    dates = {k: v for k, v in dates.items() if v}
    urls = [BASE, BASE + 'poland/', BASE + 'japan/', BASE + '2026-release-calendar.html']
    for code, available in dates.items():
        place = places[code]
        year = available[-1]
        row = place['years'][year]
        path = 'ages/' + code.lower()
        title = f'{place["name"]} population by age, {year}'
        intro = (f'{place["name"]} had an estimated {row["total"]:,} residents on July 1, {year}. '
                 f'Children aged 0–14 accounted for {row["children"]:,} ({share(row,"children"):.1f}%) '
                 f'and seniors aged 65+ for {row["seniors"]:,} ({share(row,"seniors"):.1f}%).')
        body = (f'<a href="../">Compare age groups across Canada</a>' + chart(place['years'], available)
                + peers(code, year, places) + evidence(stage, path, code, place, checked))
        urls.append(write(stage, path, title, intro, body))
    year = max(v[-1] for v in dates.values())
    intro, body = directory(places, dates, year, checked)
    urls.append(write(stage, 'ages', 'Where do children outnumber seniors in Canada?', intro, body))
    root = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in sorted(urls):
        ET.SubElement(ET.SubElement(root, 'url'), 'loc').text = url
    ET.ElementTree(root).write(stage / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
