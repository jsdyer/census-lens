"""Generate floating all-day events from the same dates that readers see."""
from datetime import date, timedelta
from html import unescape
import re


def fold(line):
    # RFC 5545 limits physical lines to 75 octets, including continuation spaces.
    part = ''
    for char in line:
        if len((part + char).encode()) > 75:
            yield part
            part = ' '
        part += char
    yield part


def calendar_file(stage):
    page = (stage / '2026-release-calendar.html').read_text(encoding='utf-8')
    reviewed = date.fromisoformat(re.search(r'id="review" datetime="([^"]+)"', page)[1])
    entries = re.findall(r'<li id="([a-z-]+)"><time datetime="([^"]+)">[^<]+</time><span>([^<]+)</span></li>', page)
    if len(entries) != page.count('<li ') or not entries or len({key for key, _, _ in entries}) != len(entries):
        raise ValueError('Check the release rows and unique event IDs')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//CoolCode.ca//Census Lens//EN']
    header = lines.copy()
    def save(name, content):
        (stage / name).write_bytes(''.join(part + '\r\n' for line in content + ['END:VCALENDAR']
                                          for part in fold(line)).encode())
    for key, day, topics in entries:
        start = date.fromisoformat(day)
        text = unescape(topics).replace('\\', r'\\').replace(',', r'\,').replace(';', r'\;')
        event = ['BEGIN:VEVENT', f'UID:census-2026-{key}@coolcode.ca',
                      f'DTSTAMP:{reviewed:%Y%m%d}T000000Z', f'DTSTART;VALUE=DATE:{start:%Y%m%d}',
                      f'DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}', 'TRANSP:TRANSPARENT',
                      'SUMMARY:2026 Census - ' + text,
                      'URL:https://coolcode.ca/census-lens/2026-release-calendar.html#' + key,
                      'END:VEVENT']
        lines.extend(event)
        name = f'2026-census-{key}.ics'
        save(name, header + event)
        row = re.search(r'<li id="' + key + r'">.*?</li>', page)[0]
        label = f'Save {start:%B} {start.day}, {start.year} (.ics)'
        dated = row.replace('<time ', f'<a class="date-link" href="#{key}" aria-label="Link to {start:%B} {start.day}, {start.year}"><time ').replace('</time>', '</time></a>')
        page = page.replace(row, dated[:-5] + f'<a href="./{name}" aria-label="{label}" download>Save date (.ics)</a></li>')
    save('2026-census.ics', lines)
    (stage / '2026-release-calendar.html').write_text(page, encoding='utf-8')
