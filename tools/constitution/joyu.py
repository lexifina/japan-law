"""Adds the Imperial promulgation rescript (上諭) printed at the head of the Constitution of Japan as
constitution/1946/joyu.md, and optionally commits it.

    python -X utf8 tools/constitution/joyu.py --src DIR [--commit]

e-Gov's data for the Constitution (321CONSTITUTION) starts at the preamble and does not carry the rescript. Its text
is taken from the National Diet Library's "日本国憲法" page (https://www.ndl.go.jp/constitution/etc/j01.html,
DIR/j01.html): the rescript, 御名御璽, the date and the countersigning ministers, one line each as the page sets them.
It is checked against the House of Representatives' copy
(https://www.shugiin.go.jp/internet/itdb_annai.nsf/html/statics/shiryo/dl-constitution.htm, DIR/shugiin.htm, Shift_JIS):
the two must be equal once spaces are removed and the House's Arabic-numeral date is set aside.
--commit: one commit, Kind: constitution, author the rescript, dated 1970-01-01 noon (promulgated 1946-11-03; dates
before 1970 are clamped, the true date is in the trailer); committer Lexifina, now.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'constitution' / '1946' / 'joyu.md'
NDL = 'https://www.ndl.go.jp/constitution/etc/j01.html'
HOUSE = 'https://www.shugiin.go.jp/internet/itdb_annai.nsf/html/statics/shiryo/dl-constitution.htm'


def text(s: str) -> str:
    s = re.sub(r'<br\s*/?>', '', s)
    return re.sub(r'[ \t\r\n]+', '', html.unescape(re.sub(r'<[^>]+>', '', s)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', type=Path, required=True)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    t = (a.src / 'j01.html').read_bytes().decode('utf-8')
    i = t.index('<p>朕は')
    j = t.index('</ul>', i)
    block = t[i:j]
    lines = [text(m) for m in re.findall(r'<p>(.*?)</p>', block[:block.index('<p id="gyomei">')], re.S)]
    g = re.search(r'<p id="gyomei">(.*?)<br\s*/?><span class="date">(.*?)</span>', block, re.S)
    lines += [text(g.group(1)), text(g.group(2))]
    lines += [text(li) for li in re.findall(r'<li>(.*?)</li>', block, re.S)]
    body = '# 上諭\n\n' + '\n\n'.join(lines) + '\n'
    OUT.write_text(body, encoding='utf-8', newline='\n')
    h = (a.src / 'shugiin.htm').read_bytes().decode('shift_jis')
    hs = re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', h)))
    hs = hs[hs.index('朕は'):hs.index('日本国憲法日本国民は')]
    ours = ''.join(lines).replace('　', '')
    hs = hs.replace('　', '')
    date_ours, date_house = '昭和二十一年十一月三日', '昭和２１年１１月３日'
    same = ours.replace(date_ours, '') == hs.replace(date_house, '') and date_ours in ours and date_house in hs
    print(f'joyu.md: {len(lines)} lines; equal to the House of Representatives copy (date aside): {same}')
    if not same:
        return 1
    if a.commit:
        env = dict(os.environ, GIT_AUTHOR_NAME='日本国憲法 上諭', GIT_AUTHOR_EMAIL='joyu-1946-11-03@ndl.go.jp.invalid',
                   GIT_AUTHOR_DATE='1970-01-01T12:00:00+0900',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='japan-law@lexifina.com')
        env.pop('GIT_COMMITTER_DATE', None)
        msg = ('日本国憲法: 上諭 (constitution/1946/joyu.md)\n\n'
               '公布の際に憲法の冒頭に付された上諭（御名御璽、日付、副署）。e-Gov のデータには含まれない。\n'
               '国立国会図書館「日本国憲法」の本文により、衆議院の掲載文と照合。\n\n'
               'In-force: 1946-11-03\n'
               'In-force-basis: promulgated 3 November 1946 (the date of the rescript); author date clamped to 1970-01-01\n'
               f'Source: {NDL}\n'
               f'Source: {HOUSE}\n'
               'Kind: constitution\n')
        subprocess.run(['git', '-C', str(ROOT), 'add', '--sparse', '--', 'constitution/1946/joyu.md',
                        'tools/constitution/joyu.py'], check=True, env=env)
        subprocess.run(['git', '-C', str(ROOT), '-c', 'user.name=Lexifina', '-c', 'user.email=japan-law@lexifina.com',
                        'commit', '-q', '-F', '-'], input=msg.encode('utf-8'), check=True, env=env)
    return 0


if __name__ == '__main__':
    sys.exit(main())
