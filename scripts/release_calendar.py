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
    for key, day, topics in entries:
        start = date.fromisoformat(day)
        text = unescape(topics).replace('\\', r'\\').replace(',', r'\,').replace(';', r'\;')
        lines.extend(['BEGIN:VEVENT', f'UID:census-2026-{key}@coolcode.ca',
                      f'DTSTAMP:{reviewed:%Y%m%d}T000000Z', f'DTSTART;VALUE=DATE:{start:%Y%m%d}',
                      f'DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}', 'TRANSP:TRANSPARENT',
                      'SUMMARY:2026 Census - ' + text,
                      'URL:https://coolcode.ca/census-lens/2026-release-calendar.html#' + key,
                      'END:VEVENT'])
    lines.append('END:VCALENDAR')
    (stage / '2026-census.ics').write_bytes(''.join(part + '\r\n' for line in lines for part in fold(line)).encode())
