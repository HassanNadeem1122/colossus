"""Compare two files written by replay.py and print every difference, grouped.

Usage: python compare.py old.json new.json [--show N]
"""
import collections
import difflib
import json
import sys

from bs4 import BeautifulSoup


def content(html):
    """What a person gets from a page: its text, links, images and form fields, in order."""
    soup = BeautifulSoup(html, 'html.parser')
    # The log-out link became a form. replay.py uses it on both versions.
    for control in soup.select('a[href="/accounts/logout/"], form[action="/accounts/logout/"]'):
        control.replace_with('LOG OUT')
    out = []
    for node in soup.descendants:
        if node.name is None:
            text = ' '.join(str(node).split())
            if text and node.parent.name != 'html':
                out.append(text)
            continue
        for key in ('href', 'src', 'action', 'method', 'name', 'type', 'value', 'checked', 'selected', 'maxlength',
                    'required', 'placeholder', 'min', 'max', 'step', 'content', 'multiple', 'disabled'):
            if node.has_attr(key):
                out.append('%s %s=%s' % (node.name, key, node[key] or 'yes'))
    return out


def main(old, new, show=4):
    a, b = (json.load(open(p, encoding='utf-8')) for p in (old, new))
    total = 0

    kinds, examples = collections.Counter(), collections.defaultdict(list)
    same_bytes = same_content = 0
    steps = [[p['what'] for p in run['pages']] for run in (a, b)]
    if steps[0] != steps[1]:
        print('THE STEPS DIFFER')
        for line in difflib.unified_diff(*steps, lineterm='', n=0):
            print('   ', line[:200])
    others = {(p['who'], p['what'], n): p for p, n in numbered(b['pages'])}
    compared = 0
    for p, n in numbered(a['pages']):
        q = others.get((p['who'], p['what'], n))
        if q is None:
            continue
        compared += 1
        where = '%s %s (%d)' % (p['who'], p['what'][:110], n)
        clean = True
        for key in ('status', 'type', 'location', 'frame'):
            if p.get(key) != q.get(key):
                clean = False
                kind = '%s: %s -> %s' % (key, p.get(key), q.get(key))
                kinds[kind] += 1
                examples[kind].append(where)
        if p['body'] == q['body']:
            same_bytes += clean
            same_content += clean
            continue
        is_html = 'html' in (p.get('type') or '')
        x, y = (content(p['body']), content(q['body'])) if is_html else ([p['body']], [q['body']])
        if x == y:
            same_content += clean
            continue
        for line in difflib.unified_diff(x, y, lineterm='', n=0):
            if line[:3] in ('---', '+++') or line[:2] == '@@':
                continue
            kinds[line[:170]] += 1
            examples[line[:170]].append(where)
    print('pages: %d compared, %d the same to the byte, %d the same in text, links and forms' % (
        compared, same_bytes, same_content))
    for kind, count in kinds.most_common():
        total += count
        print('%6d  %s\n          %s' % (count, kind, '\n          '.join(examples[kind][:show])))

    for when in ('before', 'after'):
        x, y = a[when], b[when]
        rows = 0
        for name in sorted(set(x) | set(y)):
            if name not in x or name not in y:
                print('%s: table %s is only in the %s one' % (when, name, 'old' if name in x else 'new'))
                total += 1
                continue
            rows += len(x[name]['rows'])
            if x[name] == y[name]:
                continue
            columns = x[name]['columns']
            if columns != y[name]['columns']:
                print('%s: %s has other columns: %s' % (when, name, set(columns) ^ set(y[name]['columns'])))
            if len(x[name]['rows']) != len(y[name]['rows']):
                print('%s: %s has %d rows, then %d' % (when, name, len(x[name]['rows']), len(y[name]['rows'])))
                total += 1
            changed = collections.Counter()
            sample = {}
            for r, s in zip(x[name]['rows'], y[name]['rows']):
                for column, v, w in zip(columns, r, s):
                    if v != w:
                        changed[column] += 1
                        sample.setdefault(column, (v[:90], w[:90]))
            for column, count in changed.items():
                total += count
                print('%s: %s.%s differs in %d rows, e.g. %r -> %r' % (when, name, column, count, *sample[column]))
        print('%s: %d tables, %d rows' % (when, len(x), rows))

    if len(a['mail']) != len(b['mail']):
        print('mail: %d messages, then %d' % (len(a['mail']), len(b['mail'])))
        total += 1
    for n, (m, w) in enumerate(zip(a['mail'], b['mail'])):
        for key in m:
            if m[key] != w[key]:
                total += 1
                print('mail %d %r %s: %r -> %r' % (n, m['subject'][:40], key, str(m[key])[:160], str(w[key])[:160]))
    print('mail: %d messages' % len(a['mail']))
    print('differences:', total)


def numbered(pages):
    seen = collections.Counter()
    for p in pages:
        key = (p['who'], p['what'])
        seen[key] += 1
        yield p, seen[key]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    show = int(args[args.index('--show') + 1]) if '--show' in args else 4
    main(args[0], args[1], show)
