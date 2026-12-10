"""Turns e-Gov law XML (法令標準XML) into this repository's files: one file per article, suppl/ for the supplementary
provisions, appdx/ for the appended tables and forms, ruby readings left out, nothing else changed in a line.

    from build import convert
    files = convert(xml_bytes)        # {'title.md': '...', 'art-001.md': '...', 'suppl/r8-62.md': '...', ...}

Standard library and lxml only.
"""
from __future__ import annotations

import re

from lxml import etree

SP = '　'
ERA = {'明治': 'm', '大正': 't', '昭和': 's', '平成': 'h', '令和': 'r'}
KANJI = {'〇': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}


def kanji_num(s: str) -> int | None:
    """一二三 or 百二十三 or 元 -> int."""
    if not s:
        return None
    if s == '元':
        return 1
    if s.isdigit():
        return int(s)
    if all(c in KANJI for c in s):
        return int(''.join(str(KANJI[c]) for c in s))
    total, cur = 0, 0
    for c in s:
        if c in KANJI:
            cur = KANJI[c]
        elif c in '十百千':
            total += (cur or 1) * {'十': 10, '百': 100, '千': 1000}[c]
            cur = 0
        else:
            return None
    return total + cur


# ---- inline text ------------------------------------------------------------------------------------------------

INLINE = {'Ruby', 'Rb', 'Sup', 'Sub', 'Line'}


NL = re.compile(r'[ \t]*[\r\n][ \t\r\n]*')


def clean(t: str | None) -> str:
    """A text node without the XML's own line breaks and the indentation around them."""
    return NL.sub('', t or '')


def inline(e) -> str:
    return NL.sub('', _inline(e))


def _inline(e) -> str:
    """The text of an element as printed: every text node in document order, ruby readings (Rt) left out. A block
    inside a sentence (a quoted table, a formula, a figure) is its text pieces joined by a space, with a space on
    either side."""
    if e is None:
        return ''
    out = [e.text or '']
    for c in e:
        if not isinstance(c.tag, str) or c.tag == 'Rt':
            out.append(c.tail or '')
            continue
        if c.tag in INLINE:
            out.append(_inline(c))
        else:
            out.append(' ' + ' '.join(' '.join(pieces(c)).split()) + ' ')
        out.append(c.tail or '')
    return ''.join(out)


LEAF = ('Sentence', 'ParagraphNum', 'ArticleCaption', 'ParagraphCaption', 'RemarksLabel', 'RelatedArticleNum',
        'ArithFormulaNum', 'SupplProvisionLabel', 'ClassTitle', 'ItemTitle')


def is_leaf(x) -> bool:
    return x.tag in LEAF or x.tag.endswith('Title') or x.tag in INLINE


def leaves(e) -> list[str]:
    """The text pieces of a block, in document order, each a sentence, title or label."""
    if all(not isinstance(c.tag, str) or c.tag in INLINE or c.tag == 'Rt' for c in e):
        t = inline(e)
        return [t] if t.strip(' ') else []
    res = []
    for c in e:
        if not isinstance(c.tag, str):
            continue
        if is_leaf(c):
            t = inline(c)
            if t:
                res.append(t)
        else:
            res.extend(leaves(c))
    return res


RUN_AFTER = '。、）」 \u3000'
RUN_BEFORE = '（ \u3000'


def join(parts: list[str]) -> str:
    """Sentences run on as printed: no space after punctuation or before a bracket, a full-width space otherwise
    (old laws print their 但書 after a space)."""
    out = ''
    for t in parts:
        if not t:
            continue
        if out and not (out[-1] in RUN_AFTER or t[0] in RUN_BEFORE):
            out += SP
        out += t
    return out


def sentences(e) -> str:
    """A sentence block (ParagraphSentence, ItemSentence, ...): its Sentences run on; Columns joined by a space."""
    if e is None:
        return ''
    cols = [c for c in e if c.tag == 'Column']
    if cols:
        return SP.join(join([inline(s) for s in c if s.tag == 'Sentence']) for c in cols)
    parts = []
    for c in e:
        if c.tag == 'Sentence':
            parts.append(inline(c))
        elif c.tag == 'Table':
            parts.append(flat(c))
    return join(parts)


def pieces(e) -> list[str]:
    """The text pieces of a block in document order: consecutive sentences run on as one piece (as in a sentence
    block), each title, label or column a piece of its own."""
    res: list[str] = []
    run: list[str] = []

    def walk(x):
        for c in x:
            if not isinstance(c.tag, str):
                continue
            if c.tag == 'Sentence':
                run.append(inline(c))
                continue
            if run:
                res.append(join(run))
                run.clear()
            if c.tag == 'Column':
                res.append(join([inline(s) for s in c if s.tag == 'Sentence']))
            elif is_leaf(c) or mixed(c):
                res.append(inline(c))
            else:
                walk(c)
                if run:
                    res.append(join(run))
                    run.clear()
    if mixed(e) or all(not isinstance(c.tag, str) or c.tag in INLINE or c.tag == 'Rt' for c in e):
        return [inline(e)]
    walk(e)
    if run:
        res.append(join(run))
    return [r for r in res if r]


def mixed(e) -> bool:
    """Whether an element has text of its own beside its child elements (a formula with sub- and superscripts)."""
    return bool(clean(e.text).strip()) or any(clean(c.tail).strip() for c in e)


def flat(e) -> str:
    """Everything inside a table cell on one line: its pieces joined by a full-width space."""
    return SP.join(pieces(e))


# ---- blocks -----------------------------------------------------------------------------------------------------

class Out:
    """A file's lines: blocks separated by one blank line; list items indented two spaces a level."""

    def __init__(self):
        self.blocks: list[str] = []

    def add(self, text: str, depth: int = -1):
        if depth < 0:
            self.blocks.append(text)
        else:
            self.blocks.append('  ' * depth + '- ' + text)

    def text(self) -> str:
        return '\n\n'.join(self.blocks) + '\n'


def table_rows(t, out: Out, depth: int):
    for row in t:
        if row.tag not in ('TableRow', 'TableHeaderRow'):
            continue
        cells = [flat(c) for c in row if c.tag in ('TableColumn', 'TableHeaderColumn')]
        out.add('| ' + ' | '.join(cells) + ' |', depth)


def struct(e, out: Out, depth: int):
    """TableStruct, FigStruct, StyleStruct, NoteStruct, FormatStruct, Remarks, List, ..."""
    tag = e.tag
    if tag in ('TableStruct', 'FigStruct', 'StyleStruct', 'NoteStruct', 'FormatStruct'):
        for c in e:
            if not isinstance(c.tag, str):
                continue
            if c.tag.endswith('Title'):
                t = inline(c)
                if t:
                    out.add(t, depth)
            elif c.tag == 'Table':
                table_rows(c, out, depth)
            elif c.tag == 'Remarks':
                remarks(c, out, depth, depth - 1 if tag == 'FigStruct' and depth > 0 else None)
            elif c.tag in ('Style', 'Note', 'Format'):
                free(c, out, depth)
    elif tag == 'Remarks':
        remarks(e, out, depth)
    elif tag == 'List':
        lst(e, out, max(depth, 0))
    elif tag == 'Table':
        table_rows(e, out, depth)
    elif tag == 'Fig':
        pass
    else:
        body(e, out, depth)


def free(e, out: Out, depth: int):
    """The free content of a Style, Note or Format: sentences on one line, joined by a space; other content as
    blocks."""
    if not all(c.tag in ('Sentence', 'Fig') for c in e if isinstance(c.tag, str)):
        body(e, out, depth)
        return
    tmp = Out()
    body(e, tmp, -1)
    t = ' '.join(b.lstrip(' ').removeprefix('- ') for b in tmp.blocks if b)
    t = re.sub(' +', ' ', t).strip(' ')
    if t:
        out.add(t, depth)


def block_sentence(s, out: Out, depth: int):
    """A sentence standing as a block (in remarks, a form, a note): its text, with any quoted table, formula or figure
    inside it as blocks of their own."""
    buf = clean(s.text)
    for c in s:
        if not isinstance(c.tag, str) or c.tag == 'Rt':
            buf += clean(c.tail)
            continue
        if c.tag in INLINE:
            buf += inline(c)
        else:
            if buf:
                out.add(buf, depth)
            buf = ''
            if mixed(c) or all(not isinstance(x.tag, str) or x.tag in INLINE or x.tag == 'Rt' for x in c):
                t = inline(c)
                if t:
                    out.add(t, depth)
            else:
                body(c, out, depth)
        buf += clean(c.tail)
    if buf:
        out.add(buf, depth)


def remarks(e, out: Out, depth: int, label_depth: int | None = None):
    """Remarks (備考): label and contents at one level; under a figure the label stands one level up."""
    for c in e:
        if not isinstance(c.tag, str):
            continue
        if c.tag == 'RemarksLabel':
            t = inline(c)
            if t:
                out.add(t, depth if label_depth is None else label_depth)
        elif c.tag == 'Sentence':
            block_sentence(c, out, depth)
        elif c.tag == 'Item':
            item(c, out, max(depth, 0), True)
        else:
            struct(c, out, depth)


def lst(e, out: Out, depth: int):
    for c in e:
        if not isinstance(c.tag, str):
            continue
        if c.tag == 'ListSentence' or re.fullmatch(r'Sublist\dSentence', c.tag):
            out.add(sentences(c), depth)
        elif re.fullmatch(r'Sublist\d', c.tag):
            lst(c, out, depth + 1)


def item(e, out: Out, depth: int, flat_subitems: bool = False):
    """Item or Subitem<n>: '- title　sentence', its children one level deeper."""
    title, sent = '', ''
    for c in e:
        if not isinstance(c.tag, str):
            continue
        if c.tag.endswith('Title') and title == '':
            title = inline(c)
        elif c.tag.endswith('Sentence'):
            sent = sentences(c)
    out.add(title + ('' if title[-1:] in '、。' else SP) + sent if title and sent else title or sent, depth)
    # in remarks, the sub-items of an item without a number stand at its level
    sub = depth if flat_subitems and not title else depth + 1
    for c in e:
        if not isinstance(c.tag, str) or c.tag.endswith('Title') or c.tag.endswith('Sentence'):
            continue
        if re.fullmatch(r'Subitem\d+', c.tag):
            item(c, out, sub)
        else:
            struct(c, out, depth + 1)


def paragraph(p, out: Out, head: str | None):
    """A paragraph (項): caption, then '<article title or paragraph number>　<sentences>', then its items."""
    for c in p:
        if c.tag == 'ParagraphCaption':
            out.add(inline(c))
    num = inline(p.find('ParagraphNum'))
    lead = head if head is not None else num
    s = sentences(p.find('ParagraphSentence'))
    out.add(lead + SP + s if lead and s else lead or s)
    for c in p:
        if not isinstance(c.tag, str) or c.tag in ('ParagraphCaption', 'ParagraphNum', 'ParagraphSentence'):
            continue
        if c.tag == 'Item':
            item(c, out, 0)
        elif c.tag == 'AmendProvision':
            amend(c, out)
        elif c.tag == 'Class':
            cls(c, out)
        else:
            struct(c, out, -1)


def cls(c, out: Out):
    t = inline(c.find('ClassTitle'))
    s = sentences(c.find('ClassSentence'))
    out.add(t + SP + s if t and s else t or s)
    for x in c:
        if x.tag == 'Item':
            item(x, out, 0)


def amend(a, out: Out):
    for c in a:
        if not isinstance(c.tag, str):
            continue
        if c.tag == 'AmendProvisionSentence':
            out.add(sentences(c))
        elif c.tag == 'NewProvision':
            body(c, out, -1)


def article(a, out: Out):
    """An article: its caption on a line of its own (or, where e-Gov puts it after the title, after the title on the
    first line), then its paragraphs."""
    kids = [c for c in a if isinstance(c.tag, str)]
    tpos = next((i for i, c in enumerate(kids) if c.tag == 'ArticleTitle'), -1)
    late = ''
    for i, c in enumerate(kids):
        if c.tag == 'ArticleCaption':
            if tpos >= 0 and i > tpos:
                late = inline(c)
            else:
                out.add(inline(c))
    title = inline(a.find('ArticleTitle'))
    if late:
        title = title + SP + late
    first = True
    for c in a:
        if c.tag == 'Paragraph':
            paragraph(c, out, title if first else None)
            first = False
        elif c.tag == 'SupplNote':
            out.add(inline(c))
    if first:
        out.add(title)


PARTS = ('Part', 'Chapter', 'Section', 'Subsection', 'Division')


def body(e, out: Out, depth: int):
    """Any block content in document order (inside a Style, Note, NewProvision, ...)."""
    for c in e:
        if not isinstance(c.tag, str):
            continue
        tag = c.tag
        if tag == 'Article':
            article(c, out)
        elif tag == 'Paragraph':
            paragraph(c, out, None)
        elif tag == 'Item' or re.fullmatch(r'Subitem\d+', tag):
            item(c, out, max(depth, 0))
        elif tag in PARTS:
            for x in c:
                if isinstance(x.tag, str) and x.tag.endswith('Title'):
                    out.add('## ' + inline(x))
            body([x for x in c if not (isinstance(x.tag, str) and x.tag.endswith('Title'))], out, depth)
        elif tag == 'Sentence':
            block_sentence(c, out, depth)
        elif tag.endswith('Title') or tag in ('RelatedArticleNum', 'RemarksLabel', 'ArithFormulaNum') or mixed(c):
            t = inline(c)
            if t:
                out.add(t, depth)
        elif tag.endswith('Sentence'):
            out.add(sentences(c), depth)
        else:
            struct(c, out, depth)


# ---- file names -------------------------------------------------------------------------------------------------

def art_name(num: str) -> str:
    """e-Gov Num '16_2' -> art-016-2; '38:84' -> art-038-to-084."""
    def one(n):
        p = n.split('_')
        return f'{int(p[0]):03d}' + ''.join(f'-{int(x)}' for x in p[1:])
    if ':' in num:
        a, b = num.split(':', 1)
        return f'art-{one(a)}-to-{one(b)}'
    return f'art-{one(num)}'


def amend_kind(kind: str) -> str:
    """The letter of an amending instrument's kind, for its supplementary provision's file name."""
    if kind == '法律':
        return ''
    if kind == '政令':
        return 'co'
    if kind == '勅令':
        return 'io'
    if kind.endswith(('省令', '府令', '庁令')):
        return 'm'
    if '規則' in kind:
        return 'r'
    if kind.startswith(('太政官布告', '太政官達')):
        return 'df'
    return 'x'


def suppl_name(amend: str | None) -> str:
    """The name of a supplementary provision's file from its AmendLawNum: 令和八年七月一七日法律第六二号 -> r8-62;
    令和八年三月三一日政令第八五号 -> r8-0331-co85; an instrument without a number has 0."""
    if not amend:
        return 'original'
    a = amend.translate(DIGITS)
    m = re.match(r'(明治|大正|昭和|平成|令和)([元〇一二三四五六七八九十0-9]+)年(?:([〇一二三四五六七八九十0-9]+)月'
                 r'([〇一二三四五六七八九十0-9]+)日)?(.*)$', a)
    if not m:
        return 'x'
    era, year = ERA[m.group(1)], kanji_num(m.group(2))
    mm, dd = kanji_num(m.group(3) or ''), kanji_num(m.group(4) or '')
    rest = re.sub('\u3000抄$', '', m.group(5))
    k = re.fullmatch(r'([^第\u3000]+?)第([〇一二三四五六七八九十百千0-9]+)号', rest)
    if k:
        kind, num = k.group(1), kanji_num(k.group(2))
        letter = amend_kind(kind)
        if letter == '':
            return f'{era}{year}-{num}'
    else:
        num, letter = 0, amend_kind(rest) or 'x'
    md = f'{mm:02d}{dd:02d}' if mm and dd else '0000'
    return f'{era}{year}-{md}-{letter}{num}'


# ---- the whole law ----------------------------------------------------------------------------------------------

APPDX = {'AppdxTable': 'table', 'AppdxNote': 'note', 'AppdxStyle': 'style', 'Appdx': 'appdx', 'AppdxFig': 'fig',
         'AppdxFormat': 'format'}


def law_element(raw: bytes):
    root = etree.fromstring(raw)
    if root.tag == 'Law':
        return root
    law = root.find('.//Law')
    if law is None:
        raise ValueError('no <Law> element')
    return law


def appdx(e, out: Out):
    title = ''.join(inline(c) for c in e if c.tag.endswith('Title') or c.tag == 'ArithFormulaNum')
    rel = ''.join(inline(c) for c in e if c.tag == 'RelatedArticleNum')
    if e.tag == 'AppdxTable':
        out.add('# ' + title + rel)
    else:
        if title:
            out.add(title)
        if rel:
            out.add(rel)
    for c in e:
        if c.tag.endswith('Title') or c.tag in ('RelatedArticleNum', 'ArithFormulaNum'):
            continue
        if c.tag == 'Item':
            item(c, out, 0)
        else:
            struct(c, out, -1)


def convert(raw: bytes, elements: dict | None = None, labels: dict | None = None) -> dict[str, str]:
    law = law_element(raw)
    cur = [None]
    lb = law.find('LawBody')
    files: dict[str, str] = {}
    order: list[str] = []
    seen_suppl = [False]
    clash = clashes(lb)

    def put(name: str, out: Out, el=None):
        key = name
        i = 2
        while key + '.md' in files:
            key = f'{name}-{i}'
            i += 1
        files[key + '.md'] = out.text()
        order.append(key + '.md')
        if elements is not None:
            elements[key + '.md'] = el
        if labels is not None:
            labels[key + '.md'] = label_of(name, el)

    o = Out()
    o.add(inline(law.find('LawNum')))
    o.add('# ' + inline(lb.find('LawTitle')))
    put('title', o)
    enact = [c for c in lb if c.tag == 'EnactStatement']
    if enact:
        o = Out()
        for c in enact:
            o.add(inline(c))
        put('enact', o)
    toc = lb.find('TOC')
    if toc is not None:
        o = Out()
        toc_lines(toc, o)
        put('toc', o)
    pre = lb.find('Preamble')
    if pre is not None:
        o = Out()
        body(pre, o, -1)
        put('preamble', o)
    mp = lb.find('MainProvision')
    if mp is not None:
        main_provision(mp, put)
    for c in lb:
        if c.tag == 'SupplProvision':
            o = Out()
            label = inline(c.find('SupplProvisionLabel'))
            amend_num = c.get('AmendLawNum')
            o.add('# ' + label + (SP + '（' + amend_num + '）' if amend_num else ''))
            for x in c:
                if x.tag == 'SupplProvisionLabel':
                    continue
                if x.tag in ('SupplProvisionAppdxTable', 'SupplProvisionAppdxStyle', 'SupplProvisionAppdx'):
                    appdx(x, o)
                else:
                    body_one(x, o)
            put('suppl/' + suppl_name(amend_num), o, c)
        elif c.tag in APPDX:
            o = Out()
            appdx(c, o)
            where = 'appdx/' if seen_suppl[0] else 'main-appdx/'
            put(where + appdx_name(c, [f for f in order if f.startswith(where)], clash), o, c)
        if c.tag == 'SupplProvision':
            seen_suppl[0] = True
    return files


FIXED_LABELS = {'title': '題名', 'enact': '制定文', 'toc': '目次', 'preamble': '前文', 'main': '本則'}


def label_of(name: str, el) -> str:
    """The provision's name as the per-law README and the commit messages give it."""
    if name in FIXED_LABELS:
        return FIXED_LABELS[name]
    if el is None:
        return name
    if el.tag == 'Article':
        return inline(el.find('ArticleTitle'))
    if el.tag == 'SupplProvision':
        amend = el.get('AmendLawNum')
        return '附則' + ('（' + amend + '）' if amend else '')
    if el.tag == 'Appdx':
        return 'appdx'
    if el.tag in APPDX:
        return ''.join(inline(c) for c in el if c.tag.endswith('Title')) or APPDX[el.tag]
    return name


def clashes(lb) -> set:
    """The table names two appended tables of one part (main-appdx or appdx) of the law would share."""
    seen: dict[tuple, int] = {}
    after = False
    for c in lb:
        if c.tag == 'SupplProvision':
            after = True
        elif c.tag == 'AppdxTable':
            n = table_name(c)
            if n:
                seen[(after, n)] = seen.get((after, n), 0) + 1
    return {n for (_, n), k in seen.items() if k > 1}


DIGITS = str.maketrans('０１２３４５６７８９', '0123456789')


def table_name(e) -> str | None:
    """別表第一の二 -> table-1-2; 別表 -> table; None for another title."""
    title = ''.join(inline(c) for c in e if c.tag.endswith('Title')).strip()
    title = re.sub('\u3000?（.*）$', '', title)
    if title == '別表':
        return 'table'
    m = re.fullmatch(r'別表第([0-9０-９〇一二三四五六七八九十百]+)((?:の[0-9０-９〇一二三四五六七八九十百]+)*)', title)
    if m:
        nums = [m.group(1)] + [x for x in m.group(2).split('の') if x]
        vals = [kanji_num(n.translate(DIGITS)) for n in nums]
        if None not in vals:
            return 'table-' + '-'.join(str(v) for v in vals)
    return None


def appdx_name(e, earlier: list[str], clash: set | None = None) -> str:
    """別表第一の二 -> table-1-2; 別表 -> table; another table title, or one whose name two tables of the law would
    share (別表 thirteen times; 別表第二（一） and 別表第二（二）), -> tablex-<n>; other appendices <kind>-<n>."""
    kind = APPDX[e.tag]
    if kind == 'table':
        name = table_name(e)
        if name and name not in (clash or set()):
            return name
        kind = 'tablex'
    n = sum(1 for f in earlier if re.fullmatch(rf'[a-z-]+/{kind}-\d+\.md', f)) + 1
    return f'{kind}-{n}'


def body_one(x, o: Out):
    wrap = etree.Element('x')
    wrap.append(etree.fromstring(etree.tostring(x)))
    body(wrap, o, -1)


def toc_lines(toc, o: Out):
    def entry(e, depth):
        if not any(isinstance(c.tag, str) for c in e):
            o.add(inline(e), depth)
            return
        title = ''.join(inline(c) for c in e if c.tag.endswith('Title') or c.tag.endswith('Label'))
        rng = ''.join(inline(c) for c in e if c.tag == 'ArticleRange')
        o.add(title + rng, depth)
        for c in e:
            if c.tag.startswith('TOC'):
                entry(c, depth + 1)
    for c in toc:
        if c.tag == 'TOCLabel':
            o.add('# ' + inline(c))
        elif c.tag.startswith('TOC'):
            entry(c, 0)


def main_provision(mp, put):
    pending: list[str] = []
    has_articles = mp.find('.//Article') is not None
    if not has_articles:
        o = Out()
        body(mp, o, -1)
        put('main', o)
        return

    def walk(e):
        for c in e:
            if c.tag in ('Part', 'Chapter', 'Section', 'Subsection', 'Division'):
                for x in c:
                    if x.tag.endswith('Title'):
                        pending.append('## ' + inline(x))
                walk(c)
            elif c.tag == 'Article':
                o = Out()
                for h in pending:
                    o.add(h)
                pending.clear()
                article(c, o)
                put(art_name(c.get('Num')), o, c)
            elif c.tag == 'Paragraph':
                o = Out()
                for h in pending:
                    o.add(h)
                pending.clear()
                paragraph(c, o, None)
                put('main', o, c)
    walk(mp)


# ---- what tools/check_repo.py reads -----------------------------------------------------------------------------
# check_repo.py checks the laws of the latest append (data/appends.json): every revision of each law the append added
# or extended, from the XML in the cache (JAPAN_LAW_CACHE, default .cache/ next to this file: law_data/<revision>.xml
# from the Law API, bulk/<revision>.xml from the bulk download). Offline only.

import json as _json
import os as _os
from pathlib import Path as _Path

ROOT = _Path(__file__).resolve().parent
_REPO = ROOT.parent
CACHE = _Path(_os.environ.get('JAPAN_LAW_CACHE', ROOT / '.cache'))


def _latest():
    appends = _json.loads((_REPO / 'data' / 'appends.json').read_text(encoding='utf-8'))
    return appends[-1]


def _acts():
    a = _latest()
    paths = _json.loads((_REPO / 'data' / 'paths.json').read_text(encoding='utf-8'))
    folder = dict(paths['paths'])
    for slug, lid in paths['law_ids'].items():
        folder[lid] = paths['paths'][slug]
    ids = list(dict.fromkeys(list(a.get('laws', [])) + list(a.get('extended', [])) + list(a.get('corrected', []))))
    return [{'id': lid, 'slug': folder[lid]} for lid in ids if lid in folder]


class _Acts(list):
    """The laws to check, read when first used (so that importing this module needs no repository)."""
    _done = False

    def _load(self):
        if not self._done:
            self._done = True
            self.extend(_acts())

    def __iter__(self):
        self._load()
        return super().__iter__()

    def __len__(self):
        self._load()
        return super().__len__()


ACTS = _Acts()


def revisions(act: dict, offline: bool = True):
    """The revisions of the act the latest append added or now holds in force (and its changes not yet in force)."""
    a = _latest()
    start = a.get('checked_from', {}).get(act['id'], '')      # the first revision of the act the append checks
    acts = _json.loads((_REPO / 'data' / 'revisions.json').read_text(encoding='utf-8'))['acts']
    rec = next(x for x in acts if x['law_id'] == act['id'])
    ids = [v['law_revision_id'] for v in rec['revisions']]
    first = ids.index(start) if start in ids else 0
    out = [{'id': v['law_revision_id'], 'from': v['in_force'], 'url': v['xml'], 'status': v['status']}
           for v in rec['revisions'][first:]]
    return rec, out


def fetch(url: str, offline: bool = True) -> bytes:
    rev = url.split('/law_data/')[1].split('?')[0]
    for p in (CACHE / 'law_data' / f'{rev}.xml', CACHE / 'bulk' / f'{rev}.xml'):
        if p.exists():
            return p.read_bytes()
    raise FileNotFoundError(f'{rev} is not in the cache {CACHE}')


def read_version(raw: bytes) -> dict:
    return {'units': {name: {'text': text} for name, text in convert(raw).items()}}


def file_name(key: str) -> str:
    return key


def unit_order(name: str):
    import jiten
    return jiten.order('x/' + name + '.md')
