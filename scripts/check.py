#!/usr/bin/env python3
"""Validate index.html rows. Usage: scripts/check.py FILE"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ESC = r'(?:[^<>&\n]|&(?:amp|lt|gt|quot|#39);)'
IND = '<i>indisponível</i>'
DESC = '<i>desconhecido</i>'
SLUGS = {'clinica', 'neuropsicologia', 'psicoterapia', 'educacao',
         'organizacoes', 'justica', 'comunitaria', 'desporto'}
ROW = re.compile(r'^<tr id="e(\d{4,})"((?: data-removed="1"| data-src="[^"<>]*"| data-loc="[^"<>]*")*)>((?:<td>(?:' + ESC
                 + r'|<i>(?:indisponível|desconhecido)</i>)*</td>){11})</tr>$')
CELLS = re.compile(r'<td>(.*?)</td>')
TEXT = re.compile(ESC + '+')
URL = re.compile(r'https?://[^\s<>\\]+')
EMAIL = re.compile(r'[^\s@<>&]+@[^\s@<>&.]+(?:\.[^\s@<>&.]+)+')
PHONE = re.compile(r'\+\d{1,3}(?: ?\d)+')
NAMES = ['Status', 'Nº', 'Nome', 'Local', 'Distrito', 'Morada', 'Áreas',
         'Adicional', 'Website', 'E-mail', 'Telefone']
_LK = Path(__file__).resolve().parent.parent / 'lookup'
def _lines(f):
    """The non-comment lines of a lookup file."""
    return [l for l in f.read_text(encoding='utf-8').splitlines() if l and l[0] != '#']


# distritos in rank order (biggest first): the position in lookup/distritos.txt is the rank
DISTRITOS = _lines(_LK / 'distritos.txt')
RANK = {d: i for i, d in enumerate(DISTRITOS)}
# geographic phone prefix -> the distritos its code area covers (main one first)
PREFIXOS = {p: ds for p, *ds in (l.split('\t') for l in _lines(_LK / 'prefixos.txt'))}
# distrito -> its allowed Local names (municípios, plus Lisboa's freguesias); '#' lines are comments
LOOKUP = {f.stem: set(_lines(f)) for f in _LK.glob('*.txt') if f.stem not in ('distritos', 'prefixos')}


def _url_ok(v):
    """A URL the browser can open: a host and a valid port."""
    if not URL.fullmatch(v):
        return False
    try:
        u = urlsplit(v)
        u.port
    except ValueError:
        return False
    return bool(u.hostname)


def _filled_ok(i, v):
    """Is v a valid cell value for column index i on a FILLED row?"""
    if i == 2:
        return bool(TEXT.fullmatch(v))
    if i in (3, 5, 7):
        return v == IND or bool(TEXT.fullmatch(v))
    if i == 4:
        return v == DESC or bool(TEXT.fullmatch(v))
    if i == 6:
        if v == DESC:
            return True
        s = v.split(' ')
        return all(x in SLUGS for x in s) and len(set(s)) == len(s)
    if i == 8:
        return v == IND or _url_ok(v)
    return v == IND or bool({9: EMAIL, 10: PHONE}[i].fullmatch(v))


LOC_ATTR = re.compile(r' data-loc="([^"<>]*)"')
LOC_KEYS = {'local', 'distrito', 'morada', 'telefone', 'email', 'main'}


def loc_key(i, loc):
    """Sort key of location i: the main one first, then by Distrito rank, then as given."""
    return (not loc.get('main'), RANK.get(loc.get('distrito'), 99), i)


def _esc(s):
    return s.strip().replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def visible(data):
    """The cells [Local, Distrito, Morada, E-mail, Telefone] the row shows for its first location (placeholders if none)."""
    first = data['l'][0] if data['l'] else {}
    def cell(v, none=IND):
        return _esc(v) if v else none
    emails, phones = data.get('e') or [None], data.get('t') or [None]
    return [cell(first.get('local')), cell(first.get('distrito'), DESC), cell(first.get('morada')),
            cell(first.get('email') or emails[0]), cell(first.get('telefone') or phones[0])]


def needs_loc(data):
    """Does the row need data-loc: more than one location, phone or e-mail?"""
    phones = {x for x in [l.get('telefone') for l in data['l']] + data['t'] if x}
    emails = {x for x in [l.get('email') for l in data['l']] + data['e'] if x}
    return len(data['l']) > 1 or len(phones) > 1 or len(emails) > 1


def _loc_errs(raw, cells):
    try:
        d = json.loads(html.unescape(raw))
    except ValueError:
        return ['data-loc: not valid JSON']
    if not (isinstance(d, dict) and set(d) == {'l', 't', 'e'} and all(isinstance(d[k], list) for k in d) and (d['l'] or d['t'] or d['e'])):
        return ['data-loc: must be {"l": [location...], "t": [...], "e": [...]} with at least one location, phone or e-mail']
    errs = []
    for k, rx in (('t', PHONE), ('e', EMAIL)):
        if not all(isinstance(x, str) and rx.fullmatch(x) for x in d[k]):
            errs.append(f'data-loc: "{k}" items must be valid {"phones" if k == "t" else "e-mails"}')
    for n, loc in enumerate(d['l']):
        if not (isinstance(loc, dict) and set(loc) <= LOC_KEYS):
            return errs + [f'data-loc: location {n} must be an object with keys {sorted(LOC_KEYS)}']
        if not all(v is None or (v is True if k == 'main' else isinstance(v, str) and v and v == v.strip() and '\n' not in v) for k, v in loc.items()):
            return errs + [f'data-loc: location {n} has an empty, non-string or untrimmed value']
        dis, lc = loc.get('distrito'), loc.get('local')
        if dis is not None and dis not in LOOKUP:
            errs.append(f'data-loc: location {n} Distrito {dis!r} is not in lookup/distritos.txt')
        elif lc is not None and (dis is None or lc not in LOOKUP[dis]):
            errs.append(f'data-loc: location {n} Local {lc!r} is not in its Distrito')
        for k, rx in (('telefone', PHONE), ('email', EMAIL)):
            if loc.get(k) is not None and not rx.fullmatch(loc[k]):
                errs.append(f'data-loc: location {n} {k} is invalid')
    if errs:
        return errs
    if sum(1 for l in d['l'] if l.get('main')) > 1:
        return ['data-loc: at most one main location']
    if d['l'] != [l for _, l in sorted(enumerate(d['l']), key=lambda t: loc_key(*t))]:
        return ['data-loc: locations must be sorted (main first, then by Distrito rank)']
    if not needs_loc(d):
        return ['data-loc: not needed (one location, at most one phone and one e-mail): remove it']
    v = visible(d)
    if cells[3:6] + cells[9:11] != v:
        return [f'data-loc: cells 3, 4, 5, 9, 10 must equal the first location {v}']
    return []


def check_row(line):
    m = ROW.match(line)
    if not m:
        return ['line does not match row shape (id, optional data-removed/data-src/data-loc, 11 cells)']
    rid, cells = m.group(1), CELLS.findall(m.group(3))
    src = SRC.search(m.group(2))
    if src and not (src.group(1) and all(map(_url_ok, src.group(1).split(' ')))):
        return ['data-src: must be space-separated http(s) URLs']
    if len(cells) != 11:
        return [f'expected 11 cells, got {len(cells)}']
    errs = []
    status = cells[0]
    if status not in ('⬜', '✅', '🔄', '🔒'):
        return [f'Status: unknown value {status!r}']
    if src and status not in ('✅', '🔄'):
        errs.append(f'data-src: not allowed on a {status} row')
    lattr = LOC_ATTR.search(m.group(2))
    if lattr and status not in ('✅', '🔄'):
        errs.append(f'data-loc: not allowed on a {status} row')
    if cells[1] != rid:
        errs.append(f'Nº: {cells[1]!r} does not match id {rid}')
    if not TEXT.fullmatch(cells[2]):
        errs.append('Nome: must be non-empty plain/escaped text')
    for i in range(3, 11):
        v = cells[i]
        if status == '⬜':
            if v != '':
                errs.append(f'{NAMES[i]}: must be empty on a ⬜ row')
        elif status == '🔒':
            if v not in (IND, DESC):
                errs.append(f'{NAMES[i]}: must be indisponível/desconhecido on a 🔒 row')
        elif not _filled_ok(i, v):
            errs.append(f'{NAMES[i]}: invalid value {v!r} on a {status} row')
    if status in ('✅', '🔄') and not errs:
        loc, dis = cells[3], cells[4]
        if dis != DESC and dis not in LOOKUP:
            errs.append(f'Distrito: {dis!r} is not in lookup/distritos.txt')
        elif loc != IND and loc not in LOOKUP.get(dis, ()):
            errs.append(f'Local: {loc!r} is not in lookup/{dis}.txt' if dis != DESC else 'Local: needs a known Distrito')
    if status in ('✅', '🔄') and not errs and lattr:
        errs += _loc_errs(lattr.group(1), cells)
    return errs


def check_file(path):
    errs, last = [], -1
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip('\n')
            if not line.lstrip().startswith('<tr'):
                continue
            errs += [f'line {n}: {e}' for e in check_row(line)]
            m = re.search(r'<tr id="e(\d+)"', line)
            if m:
                rid = int(m.group(1))
                if rid <= last:
                    errs.append(f'line {n}: id e{m.group(1)} not strictly ascending')
                last = rid
    return errs


ROWID = re.compile(r'^<tr id="e(\d+)"')
FLAG = ' data-removed="1"'
SRC = re.compile(r' data-src="([^"<>]*)"')
BATCH = ('feat/fill-batch-', 'feat/refill-batch-')
# The footer's "Última atualização" date (scripts/stamp.py): fill and sync PRs may change it, nothing else on its line.
STAMP = re.compile(r'<time id="atualizado" datetime="\d{4}-\d{2}-\d{2}">[^<]*</time>')


def _drop_stamp(other):
    """other without one -/+ pair of lines that differ only in the footer date."""
    rm = [l for l in other if l[0] == '-' and STAMP.search(l)]
    add = [l for l in other if l[0] == '+' and STAMP.search(l)]
    if len(rm) == len(add) == 1 and STAMP.sub('', rm[0][1:]) == STAMP.sub('', add[0][1:]):
        return [l for l in other if l not in (rm[0], add[0])]
    return other


def _bare(l):
    return SRC.sub('', l.replace(FLAG, ''))


def _unloc(l):
    """A fill may change data-loc (a refill); a sync may not."""
    return LOC_ATTR.sub('', l)


def _rid(line):
    return ROWID.match(line).group(1)


def check_diff(diff_text, changed_files, branch):
    """Validate the --unified=0 diff of index.html (entity or sync mode)."""
    rm, add, other, started = [], [], [], False
    for l in diff_text.splitlines():
        if l.startswith('@@'):
            started = True
        elif started and l[:1] in '+-' and l[1:]:
            body = l[1:]
            if body.startswith('<tr'):
                (rm if l[0] == '-' else add).append(body)
            else:
                other.append(l)
    if not rm and not add:
        return []
    errs = []
    for l in rm + add:
        if not ROWID.match(l):
            errs.append(f'row without a valid id: {l[:60]}')
    if errs:
        return errs
    pairs = list(zip(rm, add))
    fills = (len(rm) == len(add) and len({_rid(l) for l in rm}) == len(rm)
             and all(_rid(a) == _rid(b) and _unloc(_bare(a)) != _unloc(_bare(b))
                     for a, b in pairs))
    if fills:
        errs += [f'non-row line of index.html changed: {l[:60]}' for l in _drop_stamp(other)]
        errs += [f'file changed besides index.html: {f}' for f in changed_files
                 if f != 'index.html']
        for a, b in pairs:
            errs += _entity(a, b, branch if len(pairs) == 1 else None,
                            bool(branch) and branch.startswith(BATCH))
        return errs
    return errs + _sync(rm, add)


def _migration(oc, nc, m, n):
    """One-off shapes, never on batch branches: ✅ -> 🔄 (status only), or ✅ without sources -> ⬜."""
    if oc[0] != '✅':
        return False
    if nc[0] == '🔄':
        return n.group(0) == m.group(0).replace('<td>✅</td>', '<td>🔄</td>', 1)
    return (nc[0] == '⬜' and SRC.search(m.group(2)) is None and not (SRC.search(n.group(2)) or LOC_ATTR.search(n.group(2)))
            and nc[1:3] == oc[1:3] and not any(nc[3:]))


def _entity(old, new, branch, batch=False):
    rid = _rid(new)
    errs = [f'e{rid}: {e}' for e in check_row(new)]
    m = ROW.match(old)
    n = ROW.match(new)
    if not (m and n):
        return errs or [f'e{rid}: old row is malformed']
    oc, nc = CELLS.findall(m.group(3)), CELLS.findall(n.group(3))
    if nc[0] not in ('✅', '🔒') and (batch or not _migration(oc, nc, m, n)):
        errs.append(f'e{rid}: new row must be ✅ or 🔒')
    if oc[2] != nc[2]:
        errs.append(f'e{rid}: Nome changed')
    if (FLAG in m.group(2)) != (FLAG in n.group(2)):
        errs.append(f'e{rid}: data-removed changed')
    b = re.search(r'e(\d{4,})', branch or '')
    if b and b.group(1) != rid:
        errs.append(f'branch names e{b.group(1)} but the row is e{rid}')
    return errs


def _sync(rm, add):
    errs = []
    old = {_rid(l): l for l in rm}
    new = {_rid(l): l for l in add}
    for rid, l in new.items():
        if rid in old:
            if _bare(l) != _bare(old[rid]) or l == old[rid]:  # _bare keeps data-loc: a sync may not change it
                errs.append(f'e{rid}: existing row changed beyond data-removed')
        else:
            if not l.startswith(f'<tr id="e{rid}"><td>⬜</td>'):
                errs.append(f'e{rid}: new row must be ⬜ without data-removed')
            errs += [f'e{rid}: {e}' for e in check_row(l)]
    for rid in old:
        if rid not in new:
            errs.append(f'e{rid}: row removed from index.html')
    if len(old) != len(rm) or len(new) != len(add):
        errs.append('duplicate row ids in diff')
    return errs


def _git(*args):
    r = subprocess.run(['git', *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr.strip() or 'git failed')
    return r.stdout


def main_diff(argv):
    a = argv[2:]
    branch = None
    if '--branch' in a:
        i = a.index('--branch')
        branch = a[i + 1] if i + 1 < len(a) else None
        del a[i:i + 2]
    if len(a) != 1 or branch is None and '--branch' in argv:
        print('usage: scripts/check.py --diff BASE_REF [--branch NAME]', file=sys.stderr)
        return 2
    rng = a[0] + '...HEAD'
    text = _git('diff', '--unified=0', rng, '--', 'index.html')
    files = _git('diff', '--name-only', rng).split('\n')
    errs = check_diff(text, [f for f in files if f], branch)
    for e in errs:
        print(e)
    return 1 if errs else 0


def main(argv):
    if len(argv) >= 3 and argv[1] == '--diff':
        return main_diff(argv)
    if len(argv) != 2:
        print('usage: scripts/check.py FILE', file=sys.stderr)
        return 2
    errs = check_file(argv[1])
    text = open(argv[1], encoding='utf-8').read()
    todo = len(re.findall(r'^<tr id="e\d+"[^>]*><td>⬜', text, re.M))
    done = len(re.findall(r'^<tr id="e\d+"[^>]*><td>✅', text, re.M))
    redo = len(re.findall(r'^<tr id="e\d+"[^>]*><td>🔄', text, re.M))
    priv = len(re.findall(r'^<tr id="e\d+"[^>]*><td>🔒', text, re.M))
    for e in errs:
        print(e)
    print(f'rows: {todo + done + redo + priv}  ⬜ {todo}  ✅ {done}  🔄 {redo}  🔒 {priv}')
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
