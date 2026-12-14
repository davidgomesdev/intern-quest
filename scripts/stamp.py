#!/usr/bin/env python3
"""Set the "atualizada a …" date in index.html's footer to today (Lisbon time).

Usage: scripts/stamp.py [FILE]   (default index.html)
Prints the new date, or "date unchanged". A file without the footer date is left alone.
Run by sync.py and apply_batch.py; the change is one line that check.py --diff accepts.
"""
import datetime
import re
import sys
from zoneinfo import ZoneInfo

MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
          'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
# The footer's date: <time id="atualizado" datetime="YYYY-MM-DD">D de mês de YYYY</time>
DATE = re.compile(r'<time id="atualizado" datetime="\d{4}-\d{2}-\d{2}">[^<]*</time>')


def today():
    return datetime.datetime.now(ZoneInfo('Europe/Lisbon')).date()


def tag(d):
    return f'<time id="atualizado" datetime="{d.isoformat()}">{d.day} de {MONTHS[d.month - 1]} de {d.year}</time>'


def stamp(text, d):
    """text with the footer date set to d (unchanged if there is no footer date)."""
    return DATE.sub(tag(d), text, count=1)


def main(argv):
    path = argv[1] if len(argv) > 1 else 'index.html'
    with open(path, encoding='utf-8', newline='') as f:
        old = f.read()
    d = today()
    new = stamp(old, d)
    if new == old:
        print('date unchanged')
        return 0
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(new)
    print(f'date: {d.isoformat()}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
