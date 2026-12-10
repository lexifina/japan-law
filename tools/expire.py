"""Laws e-Gov records as expired or as having lost effect leave the record: one commit per law that deletes its folder.

    python -X utf8 tools/expire.py --repo <clone> --revisions <folder of e-Gov law_revisions JSON> [--today YYYY-MM-DD]
                                   [--write]

e-Gov 法令検索's Law API (v2, law_revisions) gives each law's revisions; a revision whose `repeal_status` is `Expire`
(失効) or `LossOfEffectiveness` (効力喪失), with a `repeal_date` on or before --today, ends the law. For each law main
still holds (data/paths.json names its folder, and the folder is on main), this appends to main a commit by the
publisher, e-Gov 法令検索 (デジタル庁), dated noon in Tokyo on the repeal_date, that deletes every file of the law's
folder, labelled:

    In-force: <repeal_date>          the day the law ends; tools/jiten.py finds no text of it from that day
    Kind: expiry
    Repeal-status: Expire | LossOfEffectiveness
    Revision: <the e-Gov revision that records it>
    Source: https://laws.e-gov.go.jp/law/<law ID>
    Act-path: <folder>

Commits go in order of repeal_date, then law ID; committer Lexifina, at main's last committer time plus one second
per commit, as the appends do. A `Repeal` status with no repeal_date (a repeal not yet in force) is left for its day. Without
--write it prints the plan. With --write it moves main only (plain git plumbing, nothing rewritten); the
documentation commit and the merge into mishiko are made after it. A second run finds nothing to do.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from pathlib import Path

PUBLISHER = ('e-Gov 法令検索 (デジタル庁)', 'e-gov@e-gov.invalid')
COMMITTER = ('Lexifina', 'japan-law@lexifina.com')
STATUS = {'Expire': ('失効', 'expired'), 'LossOfEffectiveness': ('効力喪失', 'lost effect')}


def git(repo, *args, inp=None, env=None):
    r = subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=repo, input=inp, capture_output=True,
                       env={**os.environ, **(env or {})})
    if r.returncode:
        sys.exit(f'git {" ".join(args[:2])}: {r.stderr.decode("utf-8", "replace").strip()}')
    return r.stdout.decode('utf-8')


def plan(repo, revdir, today):
    paths = json.loads(git(repo, 'show', 'main:data/paths.json')).get('paths', {})
    out = []
    for f in sorted(Path(revdir).glob('*.json')):
        d = json.loads(f.read_text(encoding='utf-8'))
        lid = (d.get('law_info') or {}).get('law_id')
        if lid not in paths:
            continue
        ends = [r for r in d.get('revisions') or [] if r.get('repeal_status') in STATUS and r.get('repeal_date')
                and r['repeal_date'] <= today]
        if not ends:
            continue
        r = min(ends, key=lambda x: x['repeal_date'])
        folder = paths[lid]
        files = git(repo, 'ls-tree', '-r', '--name-only', 'main', '--', folder).split()
        if not files:
            continue
        first = min((x.get('amendment_enforcement_date') or '9999') for x in d['revisions'])
        out.append({'id': lid, 'folder': folder, 'files': len(files), 'status': r['repeal_status'],
                    'date': r['repeal_date'], 'revision': r['law_revision_id'], 'title': r['law_title'],
                    'num': d['law_info'].get('law_num', ''), 'first': first})
    return sorted(out, key=lambda x: (x['date'], x['id']))


def message(x):
    ja, en = STATUS[x['status']]
    same = x['date'] <= x['first']
    lines = [f'{x["title"]}: {ja}（{x["date"]}）', '',
             f'e-Gov 法令検索はこの法令（{x["num"]}）を{ja}（{x["status"]}）と記録し、その日を {x["date"]} とする。'
             f'この日にこの法令のファイル {x["files"]} 件をすべて削除する。それまでの本文は git log に残る。'
             + ('e-Gov が記録する日は、この法令が施行された日と同じである。' if same else ''), '',
             *wrap(f'e-Gov 法令検索 records this law ({x["num"]}) as {en} ({x["status"]}) on {x["date"]}. Its '
                   f'{x["files"]} files leave the record on that day; git log keeps the text it had until then.'
                   + (' The day e-Gov records is the day the law took effect.' if same else '')), '',
             f'In-force: {x["date"]}', 'Kind: expiry', f'Repeal-status: {x["status"]}', f'Revision: {x["revision"]}',
             f'Source: https://laws.e-gov.go.jp/law/{x["id"]}', f'Act-path: {x["folder"]}']
    return '\n'.join(lines) + '\n'


def wrap(text, width=100):
    out, cur = [], ''
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = f'{cur} {w}' if cur else w
    return out + ([cur] if cur else [])


def drop(repo, tree, parts):
    """`tree` without the folder `parts` (git mktree)."""
    rows = {}
    for rec in git(repo, 'ls-tree', '-z', tree).split('\0'):
        if rec:
            meta, name = rec.split('\t', 1)
            rows[name] = meta
    if len(parts) == 1:
        if parts[0] not in rows:
            sys.exit(f'{parts[0]} not in tree')
        del rows[parts[0]]
    else:
        sub = drop(repo, rows[parts[0]].split()[2], parts[1:])
        if git(repo, 'ls-tree', sub).strip():
            rows[parts[0]] = f'040000 tree {sub}'
        else:
            del rows[parts[0]]
    body = ''.join(f'{meta}\t{name}\0' for name, meta in sorted(rows.items()))
    return git(repo, 'mktree', '-z', inp=body.encode('utf-8')).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--revisions', required=True)
    ap.add_argument('--today', default=dt.date.today().isoformat())
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    todo = plan(a.repo, a.revisions, a.today)
    for x in todo:
        print(x['date'], x['id'], x['status'], x['folder'], x['files'], 'files', x['title'][:40])
    if not a.write or not todo:
        return
    head = git(a.repo, 'rev-parse', 'main').strip()
    n0 = len(git(a.repo, 'ls-tree', '-r', '--name-only', head).splitlines())
    # Committer dates: the head's plus one second per commit, as the appends do (the same head gives the same hashes).
    ct = int(git(a.repo, 'log', '-1', '--format=%ct', head)) + 1
    parent, tree = head, git(a.repo, 'rev-parse', f'{head}^{{tree}}').strip()
    for x in todo:
        tree = drop(a.repo, tree, x['folder'].split('/'))
        env = {'GIT_AUTHOR_NAME': PUBLISHER[0], 'GIT_AUTHOR_EMAIL': PUBLISHER[1],
               'GIT_AUTHOR_DATE': f'{x["date"]}T12:00:00+09:00',
               'GIT_COMMITTER_NAME': COMMITTER[0], 'GIT_COMMITTER_EMAIL': COMMITTER[1],
               'GIT_COMMITTER_DATE': f'{ct} +0900'}
        parent = git(a.repo, 'commit-tree', tree, '-p', parent, '-F', '-', inp=message(x).encode('utf-8'),
                     env=env).strip()
        ct += 1
    n1 = len(git(a.repo, 'ls-tree', '-r', '--name-only', parent).splitlines())
    gone = sum(x['files'] for x in todo)
    if n1 != n0 - gone:
        sys.exit(f'file count {n1}, expected {n0 - gone}')
    git(a.repo, 'update-ref', 'refs/heads/main', parent, head)
    print('main', parent[:11], 'over', head[:11], f'({len(todo)} laws, {gone} files)')


if __name__ == '__main__':
    main()
