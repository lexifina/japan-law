"""Checks the git repository against the official text: every revision of every act in e-Gov, read back from git with
tools/jiten.py on the day it took effect, must equal that revision's full text.

    python -X utf8 tools/check_repo.py [--repo .] [--no-record]     # from inside the repository

It checks the laws of the latest append (data/appends.json, read by tools/build.py), from the e-Gov XML in the cache
(JAPAN_LAW_CACHE, or .cache/ next to this file).

Two checks per revision, from the cached e-Gov law XML (no network):
1. File by file: the act's files in git on that day are exactly the files the build's parser makes from that
   revision's XML (same set of files, same bytes).
2. Word for word: the whole act printed by jiten.py, with its markdown marks removed, has the same words in the same
   order as the whole official text, read independently of the parser: every text node of <Law> in document order
   (ruby readings, <Rt>, left out, as the build leaves them out), with the amending law's number of each supplementary
   provision (its AmendLawNum attribute, in brackets as the build prints it) after its label, joined with a space only at the boundary of a block element.
   Japanese has no spaces between words, so a word here is a run of letters between punctuation or block boundaries.
A file that differs from the parser's only in layout, with the same words (a file an earlier build published, which
today's parser lays out otherwise), is reported apart (LAYOUT) and does not fail the check; the word-for-word check
reads it as it is.
Revisions not yet in force are read from the branch "mishiko". The result is written to verification.json next to
this script (unless --no-record), for REPRODUCE.md.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

TOKEN = re.compile(r'\w+|[^\w\s]')
INLINE = {'Ruby', 'Sup', 'Sub', 'Line', 'Sentence'}


def official_words(raw: bytes) -> list[str]:
    root = etree.fromstring(raw)
    law = root if root.tag == 'Law' else root.find('law_full_text/Law')   # the bulk download's file, or the API's
    parts: list[str] = []

    def walk(e):
        if e.tag == 'Rt':
            parts.append(e.tail or '')
            return
        gap = '' if e.tag in INLINE else ' '
        parts.append(gap + (e.text or ''))
        if e.tag == 'SupplProvisionLabel' and e.getparent().get('AmendLawNum'):
            parts.append(' （' + e.getparent().get('AmendLawNum') + '） ')
        for c in e:
            if isinstance(c.tag, str):
                walk(c)
            else:
                parts.append(c.tail or '')
        parts.append(gap + (e.tail or ''))
    walk(law)
    return TOKEN.findall(''.join(parts))


def repo_words(text: str) -> list[str]:
    lines = []
    for l in text.split('\n'):
        l = re.sub(r'^\s*(#+ |- )', '', l)
        if l.startswith('| ') and l.endswith(' |'):
            l = l[2:-2].replace(' | ', ' ')   # the cell separators of a table row
        lines.append(l)
    return TOKEN.findall(' '.join(lines))


def tool(repo: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, 'tools/jiten.py', *args], cwd=repo, capture_output=True, text=True,
                          encoding='utf-8')


def files_at(repo: str, commit: str, slug: str) -> dict[str, str]:
    """The act's files at a commit, read with one ls-tree and one cat-file --batch (not one git show per file)."""
    out = subprocess.run(['git', 'ls-tree', '-r', commit, f'{slug}/'], cwd=repo, capture_output=True,
                         text=True, encoding='utf-8').stdout.split('\n')
    blobs = []
    for line in out:
        if not line:
            continue
        info, f = line.split('\t', 1)
        if f.endswith('.md') and not f.endswith('/README.md'):
            blobs.append((f[len(slug) + 1:], info.split()[2]))
    if not blobs:
        return {}
    data = subprocess.run(['git', 'cat-file', '--batch'], cwd=repo, input=''.join(f'{sha}\n' for _, sha in blobs).encode(),
                          capture_output=True).stdout
    res, pos = {}, 0
    for name, _ in blobs:
        nl = data.index(b'\n', pos)
        size = int(data[pos:nl].split()[2])
        res[name] = data[nl + 1:nl + 1 + size].decode('utf-8')
        pos = nl + 1 + size + 1
    return res


class History:
    """Each act's commits on main and on mishiko, newest first, read with one `git log --name-only` per branch rather
    than one `git log -- <folder>` per revision; commit_on() then picks a day's commit exactly as tools/jiten.py does
    (the first commit, in git log's order, that is not documentation and whose In-force is on or before the day; a
    day after today reads mishiko)."""

    def __init__(self, repo: str, acts: list[dict]):
        sys.path.insert(0, str(Path(repo) / 'tools'))
        import jiten
        self.jiten = jiten
        self.repo = repo
        self.names: dict[str, str] = {}          # folder name (now or before the layout move) -> act folder
        for act in acts:
            for n in jiten.folders_of(act['slug']):
                self.names[n] = act['slug']
        self.mishiko = bool(subprocess.run(['git', 'branch', '--list', 'mishiko'], cwd=repo, capture_output=True,
                                           text=True).stdout.strip())
        self.log = {b: self.read(b) for b in (['main', 'mishiko'] if self.mishiko else ['main'])}

    def read(self, branch: str) -> dict[str, list[tuple]]:
        fmt = ('%x01%H%x09%(trailers:key=In-force,valueonly,separator=)%x09%(trailers:key=Kind,valueonly,separator=)'
               '%x09%(trailers:key=Revision,valueonly,separator=)')
        out = subprocess.run(['git', 'log', f'--format={fmt}', '--name-only', branch], cwd=self.repo,
                             capture_output=True).stdout.decode('utf-8')
        by_act: dict[str, list[tuple]] = {}
        for rec in out.split('\x01')[1:]:
            head, _, names = rec.partition('\n')
            h, day, kind, rev = (head.split('\t') + ['', '', ''])[:4]
            acts = set()
            for path in names.split('\n'):
                parts = path.split('/')
                for k in range(1, min(len(parts), 6)):
                    a = self.names.get('/'.join(parts[:k]))
                    if a:
                        acts.add(a)
                        break
            for a in acts:
                by_act.setdefault(a, []).append((h, day.strip(), kind.strip(), rev.strip()))
        return by_act

    def commit_on(self, day: str, act: str) -> str:
        import datetime as dt
        branch = 'mishiko' if day > dt.date.today().isoformat() and self.mishiko else 'main'
        for h, d, kind, _ in self.log[branch].get(act, []):
            if kind == 'documentation':
                continue
            if d and d <= day:
                return h
        return ''

    def by_revision(self, act: str, rev: str) -> str:
        for branch in self.log:
            for h, _, _, r in self.log[branch].get(act, []):
                if r == rev:
                    return h
        return ''

    def folder(self, commit: str, act: str) -> str:
        """The act's folder as named at that commit (before the layout move of 2026-11-10, e.g. shoho/)."""
        return self.jiten.at(commit, self.jiten.folders_of(act), '')

    def files(self, commit: str, act: str) -> dict[str, str]:
        return files_at(self.repo, commit, self.folder(commit, act))

    def whole(self, commit: str, act: str) -> str:
        """The act on that commit as tools/jiten.py prints it: every file, in the official order."""
        name = self.folder(commit, act)
        got = files_at(self.repo, commit, name)
        names = self.jiten.official_order(commit, name, [f'{name}/{f}' for f in got])
        return ''.join(got[n[len(name) + 1:]] + '\n' for n in names)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=str(HERE.parent))
    ap.add_argument('--no-record', action='store_true')
    args = ap.parse_args()
    versions = files = bad = words = wbad = layout = layout_files = 0
    nwords = 0
    per_act = {}
    import os
    os.chdir(args.repo)
    hist = History(args.repo, list(build.ACTS))
    for act in build.ACTS:
        _, revs = build.revisions(act, offline=True)
        for v in revs:
            raw = build.fetch(v['url'], offline=True)
            parsed = build.read_version(raw)
            expected = {build.file_name(k): u['text'] for k, u in parsed['units'].items()}
            commit = hist.commit_on(v['from'], act['slug'])
            got = hist.files(commit, act['slug']) if commit else {}
            # Two revisions on one day: git holds the last one on that day; check the earlier one at its own commit.
            same_day = [w for w in revs if w['from'] == v['from']]
            if len(same_day) > 1 and same_day[-1] is not v:
                commit = hist.by_revision(act['slug'], v['id'])
                got = hist.files(commit, act['slug']) if commit else {}
            versions += 1
            per_act[act['slug']] = per_act.get(act['slug'], 0) + 1
            files += len(expected)
            if got != expected:
                diff = sorted(set(got) ^ set(expected)) or [k for k in expected if got.get(k) != expected[k]]
                # a file published by an earlier build that today's parser lays out otherwise, with the same words, is
                # counted apart (the word-for-word check below still reads it)
                if all(k in got and k in expected and repo_words(got[k]) == repo_words(expected[k]) for k in diff):
                    layout += 1
                    layout_files += len(diff)
                    print(f'LAYOUT {act["slug"]} {v["id"]}: {diff[:5]}')
                else:
                    bad += 1
                    print(f'MISMATCH {act["slug"]} {v["id"]}: {diff[:5]}')
            if len(same_day) > 1 and same_day[-1] is not v:
                # in the official order: by order.txt where the act has one, as tools/jiten.py reads it
                text, rc = (hist.whole(commit, act['slug']), 0) if commit else ('', 1)
            else:
                text, rc = (hist.whole(commit, act['slug']), 0) if commit else ('', 1)
            words += 1
            ow, rw = official_words(raw), repo_words(text)
            nwords += len(ow)
            if rc or ow != rw:
                wbad += 1
                i = next((i for i, (a, b) in enumerate(zip(ow, rw)) if a != b), min(len(ow), len(rw)))
                print(f'WORDS {act["slug"]} {v["id"]}: official {len(ow)} vs repo {len(rw)} words; first difference at '
                      f'{i}: {" ".join(ow[max(0, i - 5):i + 5])!r} / {" ".join(rw[max(0, i - 5):i + 5])!r}')
    print(f'{versions} revisions checked ({files} files), {bad} mismatches ({layout} more revisions with {layout_files} '
          f'files that differ only in layout, words equal); {words} revisions word for word ({nwords} words), '
          f'{wbad} mismatches')
    print('per act:', per_act)
    if not args.no_record:
        p = HERE / 'verification.json'
        rec = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
        rec['check'] = {'versions': versions, 'files': files, 'mismatches': bad, 'wordcheck': words,
                        'words': nwords, 'word_mismatches': wbad, 'per_act': per_act}
        p.write_text(json.dumps(rec, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    raise SystemExit(1 if bad or wbad else 0)


if __name__ == '__main__':
    main()
