# How this history was made

This file records how the repository was made: the sources, the steps, the checks, the decisions made by hand, and
what an AI model did and did not do. It is rewritten by each documentation commit, so it describes the history up to
that commit; earlier versions are in the history of this file.

## Sources

All legal text and all information about revisions and amending laws come from **e-Gov 法令検索**
(https://laws.e-gov.go.jp), run by the Digital Agency (デジタル庁). Nothing was typed in, summarised or rewritten.

| What | Where |
| --- | --- |
| The text in force, and the text of each revision promulgated but not yet in force, of every law in e-Gov, as law XML (法令標準XML), with e-Gov's list of them (`all_law_list.csv`) | e-Gov's XML bulk download (XML一括ダウンロード), all laws: `https://laws.e-gov.go.jp/bulkdownload?file_section=1&only_xml_flag=true` (data of 2026-11-02, sha256 `8047be32c9424a4aba2029b0c5dff5bafbb292ed95a0dd11adf46125e05e8755`; for the append of 2026-12-10, data of 2026-12-10, sha256 `f1069b836bb12151a1ede06cfdae84c3abca0ff361949b0efca76e9546d1f65e`) |
| Each law's revisions (改正履歴): the revision ID, the amending law's ID, number and title, its promulgation day and the day the amendment took effect, with e-Gov's status (`CurrentEnforced`, `PreviousEnforced`, `UnEnforced`) | Law API Version 2: `https://laws.e-gov.go.jp/api/2/law_revisions/<law_id>` |
| The full text of each earlier revision, as law XML | Law API Version 2: `https://laws.e-gov.go.jp/api/2/law_data/<law_revision_id>?response_format=xml` |

The bulk download and the Law API serve the same XML: for every revision both hold that was compared, the `<Law>`
element was identical after XML canonicalisation. `data/revisions.json` lists every revision used, the address of its
text in the Law API, which of the two sources the text was taken from (`text_from`) and the sha256 of that XML.

e-Gov's terms of use (利用規約, https://laws.e-gov.go.jp/terms) apply the Public Data License 1.0 (公共データ利用規約
第1.0版, PDL1.0), which allows any use, including commercial use, with attribution and a note of any processing, and is
compatible with CC BY 4.0. See [LICENSE](LICENSE).

## What is in it

9004 laws (4109 Ministerial Ordinances (府省令), 2315 Cabinet Orders (政令), 2103 Acts (法律), 410 Rules (規則), 66 Imperial Ordinances (勅令), 1 the Constitution (憲法)): 49102 revisions in force and
1321 not yet in force (on `mishiko`); 8125 laws begin with a labelled
baseline; 5843 amending laws take effect in stages in at least one of them. [`data/laws.json`](data/laws.json)
lists each law with its folder, and [`laws.csv`](laws.csv) each amending law with its dates.

## How the history was made

1. **First build (2026-10-28).** The Constitution and the APPI, built from scratch; see the earlier versions of this
   file (`git log -- REPRODUCE.md`).
2. **Appends.** Since then the history only grows: nothing published is rewritten, no tag is moved. Each append adds,
   on top of `main`:
   - each new law as one block: its first revision in e-Gov (labelled `Kind: baseline` if e-Gov records it as made by
     an amending law, as above), then one commit per later revision in force, in e-Gov's order;
   - for a law already held, the revisions that have come into force since, as changes from the newest one held, after
     checking that the one held still reads back exactly as e-Gov has it (a difference would be a correction, made
     only in a labelled commit decided by hand);
   - for a law first published as its current text alone, its earlier revisions, as labelled correction commits after
     it (see the README): one per version in force at the end of its day, oldest first, each holding that version's
     whole text and naming its days (`Corrects:`), then one that sets the folder back to the text in force now. The
     current text published before must first read back exactly as e-Gov's current revision; a law where it does not
     is held. A revision e-Gov replaced on its own day was never in force at the end of a day and gets no commit;
   - a documentation commit (this file, the tables, `data/`).
   Then `mishiko` gets a merge of the new `main` (the folders of laws that already have changes on `mishiko` keep its
   text, which already holds every change `main` has since received), and each new law's revisions not yet in force.
   - Author dates are the in-force day, noon in Tokyo. Committer dates are the previous head's plus one second per
     commit, so they never go backwards and the same data on the same head gives the same hashes.
   - Tags: `<folder>/<day>` for each law and day. The amending-law tags of the first build (`ac/2021-37`, …) are kept;
     they are not made for laws added later, because a law that amends several acts added in separate blocks has no
     single commit with all its changes. Use `git log --author="Act No. 37 of 2021"` instead.
   - From the append of 2026-12-10 every law commit also names every law whose change to the act took effect that day, in the order e-Gov applied them, in one `Amending-law:` trailer each (`<law ID> <law number> <revision ID>`). For the commits made before, [`data/day-laws.csv`](data/day-laws.csv) gives the same from e-Gov's revision list (`law_revisions`) as it stood on 2026-12-10: one row per commit of `main` and `mishiko` that carries a `Revision:` trailer, with every revision of the law on its day (`day_laws`, `day_revisions`), its own place among them (`position`), and the laws whose change the commit holds (`merged_laws`: its own, and each earlier one of the day without a commit of its own). `python tools/jiten.py --laws <day> <folder>` prints them. In that file 51510 commits are listed; on 3142 of them the law was changed by more than one law that day, and 2971 hold the changes of more than one law.

| Day | Onto | Commits | New laws | Laws extended | Not yet in force |
| --- | --- | ---: | ---: | --- | ---: |
| 2026-11-02 | `9d587c504273` | 130 | 6 | kojin-joho | 16 |
| 2026-11-03 | `959dcff3d6bd` | 500 | 500 | - | 0 |
| 2026-11-03 | `c6522fbb8abc` | 500 | 500 | - | 0 |
| 2026-11-03 | `a8315924f803` | 500 | 500 | - | 0 |
| 2026-11-03 | `87d60a193fe2` | 500 | 500 | - | 0 |
| 2026-11-03 | `c077311d8bca` | 500 | 500 | - | 0 |
| 2026-11-03 | `fe6dfc72b496` | 500 | 500 | - | 0 |
| 2026-11-03 | `b70e780587a6` | 500 | 500 | - | 0 |
| 2026-11-03 | `6f0d502da15b` | 500 | 500 | - | 0 |
| 2026-11-03 | `7d2fe1a87bb6` | 500 | 500 | - | 0 |
| 2026-11-03 | `449ae959f821` | 500 | 500 | - | 0 |
| 2026-11-03 | `6e087e54b093` | 500 | 500 | - | 0 |
| 2026-11-03 | `81b2d868fbab` | 500 | 500 | - | 0 |
| 2026-11-03 | `f5a963b0a6ac` | 500 | 500 | - | 0 |
| 2026-11-03 | `ff68ac047371` | 500 | 500 | - | 0 |
| 2026-11-03 | `f9792f8f7d09` | 500 | 500 | - | 0 |
| 2026-11-03 | `45c7156e1824` | 500 | 500 | - | 0 |
| 2026-11-03 | `68af551f1603` | 500 | 500 | - | 0 |
| 2026-11-03 | `acb8292f7fd2` | 474 | 474 | - | 0 |
| 2026-11-03 | `a9244402cd5d` | 3357 | 0 | 299 laws given their earlier versions (3357 correction commits) | 231 |
| 2026-11-03 | `2a41972f04c3` | 2675 | 0 | 299 laws given their earlier versions (2675 correction commits) | 194 |
| 2026-11-03 | `43b5135ae5b2` | 2352 | 0 | 300 laws given their earlier versions (2352 correction commits) | 128 |
| 2026-11-03 | `8b1cc92fbc69` | 2361 | 0 | 298 laws given their earlier versions (2361 correction commits) | 161 |
| 2026-11-05 | `c6bac009c3ae` | 2274 | 0 | 300 laws given their earlier versions (2274 correction commits) | 87 |
| 2026-11-05 | `4c3a56e73aa1` | 2226 | 0 | 300 laws given their earlier versions (2226 correction commits) | 46 |
| 2026-11-05 | `b70e090ee225` | 1989 | 0 | 299 laws given their earlier versions (1989 correction commits) | 28 |
| 2026-11-05 | `7e7a10fb72fb` | 2122 | 0 | 300 laws given their earlier versions (2122 correction commits) | 26 |
| 2026-11-05 | `509b479bcb6f` | 2272 | 0 | 299 laws given their earlier versions (2272 correction commits) | 37 |
| 2026-11-05 | `bbb4b5b66782` | 2777 | 0 | 300 laws given their earlier versions (2777 correction commits) | 56 |
| 2026-11-06 | `0f7036149ad2` | 2483 | 0 | 299 laws given their earlier versions (2483 correction commits) | 52 |
| 2026-11-06 | `d1a94add3df1` | 2522 | 0 | 298 laws given their earlier versions (2522 correction commits) | 41 |
| 2026-11-06 | `6f204be92d47` | 2204 | 0 | 300 laws given their earlier versions (2204 correction commits) | 13 |
| 2026-11-06 | `06f271c2d072` | 4017 | 0 | 599 laws given their earlier versions (4017 correction commits) | 28 |
| 2026-11-06 | `00963acc6c59` | 3330 | 0 | 596 laws given their earlier versions (3330 correction commits) | 36 |
| 2026-11-06 | `1acbfcb287f9` | 2216 | 0 | 347 laws given their earlier versions (2216 correction commits) | 13 |
| 2026-12-10 | `8b61299148ed` | 444 | 22 | 256 laws given their new versions (281 commits); 13 corrected (e-Gov changed the text) | 433 |

The text of each revision is turned into files exactly as in the first build: one file per article, `suppl/` for the
supplementary provisions, `appdx/` for the appended tables, ruby readings left out, nothing else changed in a line. From the append of 2026-12-10 this is done by [`tools/build.py`](tools/build.py), written anew for the appends; before it was used it gave, byte for byte, the files already published for 8,650 of the 8,710 laws whose newest version held was still e-Gov's current one, with the same XML, and a law whose files it does not give exactly is held, not extended.
Each commit's message has the amending law's title and number, the provisions it inserted, amended or removed (新設,
改正, 削除), its stages, and the trailers `Promulgated:`, `In-force:`, `Enforcement-note:` or `Date-note:`, `Stage:`,
`Affecting:`, `Evidence:`, `Amending-law:` (from 2026-12-10), `Revision:` and `Previous-revision:` (e-Gov's revision IDs), `Source:` and `Consolidated:`.

3. **Laws that have ended (2026-12-10).** e-Gov's revision record (Law API v2, `law_revisions`) marks some laws it
   holds as expired (`repeal_status` `Expire`, 失効) or as having lost effect (`LossOfEffectiveness`, 効力喪失), with
   the day (`repeal_date`). `tools/expire.py` appends, for each such law `main` still holds, a commit by the publisher
   dated noon in Tokyo on that day that deletes the law's folder (`Kind: expiry`, `In-force:` the day,
   `Repeal-status:`, `Revision:` the e-Gov revision that records it, `Source:`, `Act-path:`). From that day
   `tools/jiten.py` finds no text of the law; its earlier commits and tags stay. A `Repeal` (廃止) with no day yet is
   left for its day. Committer dates follow the head's, one second apart, as in the appends. No tags are added.

   | Day | e-Gov ID | Law | Status | Folder | Files | Commit |
   | --- | --- | --- | --- | --- | ---: | --- |
   | 2018-04-01 | 428CO0000000216 | 成年後見制度利用促進委員会令 | Expire | `cabinet-order/2016/216/` | 7 | `810f0581e4a` |
   | 2018-04-01 | 428M60000002041 | 成年後見制度利用促進委員会事務局組織規則 | Expire | `ministerial-ordinance/cabinet-office/2016/041/` | 6 | `233e8571bb9` |
   | 2024-04-26 | 506M60000008046 | 地方団体に対して交付すべき令和六年度分の震災復興特別交付税の額の算定方法、決定時期及び決定額並びに交付時期及び交付額等の特例に関する省令 | LossOfEffectiveness | `ministerial-ordinance/internal-affairs/2024/046/` | 13 | `32885df6285` |
   | 2026-04-01 | 504M60000400074 | 二千二十五年日本国際博覧会協賛のための競輪及び小型自動車競走の開催の範囲及び日取りの特例等に関する省令 | Expire | `ministerial-ordinance/economy-trade-industry/2022/074/` | 10 | `083f21de443` |
   | 2026-04-07 | 508M60000008057 | 令和八年度分の地方特例交付金の交付額の特例に関する省令 | Expire | `ministerial-ordinance/internal-affairs/2026/057/` | 10 | `a6f902d1634` |

   For 506M60000008046 the day e-Gov records is the day the ordinance took effect; its text names no end day. For 508M60000008057 its supplementary provisions (附則第二条) end it on the day the FY2026 initial budget
   is enacted.

## Checks of the latest append

1. **Against the official text.** Every revision of every law the append added, the revisions in force of the
   laws it extended (from the newest one held before) and the texts it corrected, read back from git on the day
   they took effect (the way `tools/jiten.py` reads them), compared file by file with the text parsed from
   e-Gov's XML, and word for word with every text node of the XML read without the parser, by
   `tools/check_repo.py`. Revisions not yet in force are read from `mishiko`. Result: 935 revisions checked (423599 files), 0 mismatches (50 more revisions with 232 files that differ only in layout, words equal); 935 revisions word for word (41043639 words), 0 mismatches, for 290 laws.
2. **Published history unchanged.** The previous `main` and `mishiko` are ancestors of the new ones; every tag that
   existed points where it did; on `main` only the folders of the laws appended, extended or corrected and the
   documentation change (4261 paths, 20 of them deleted files).
3. **`tools/test_repo.py`** (7 of 7 passed):
   - pass: blame names a law: kojin-joho/art-002.md lines by e-Gov 法令検索 (デジタル庁), 令和三年法律第三十七号 (Act No. 37 of 2021), 令和二年法律第四十四号 (Act No. 44 of 2020), 令和八年法律第六十二号 (Act No. 62 of 2026), 平成二十七年法律第六十五号 (Act No. 65 of 2015)
   - pass: text before and after an amendment: kojin-joho/art-001.md 2022-03-31 != 2022-04-01; kojin-joho/art-132.md 2025-03-31 != 2025-04-01; kenpo 第九条 on 2000-01-01; APPI before 2017-03-01 refused
   - pass: log --follow in date order: kojin-joho/art-002.md 6 commits; kojin-joho/art-027.md 4 commits; kojin-joho/appdx/table-1.md 6 commits
   - pass: tags resolve, In-force on every commit, trailers parse: 10283 tags resolve; 52360 commits carry In-force; the trailer blocks of 2002 commits parse; no CR in any commit object
   - pass: only documentation commits are by Lexifina: 48 documentation commits by Lexifina, the last one on top; 19021 labelled baselines; 11935 authors
   - pass: README commands run: 5 README commands ran and printed output
   - pass: future branch: 1490 commits not yet in force, all after 2026-12-10; 68 since in force, and on main too (26 of them under the new revision ID e-Gov gave a change when it fixed its day); main has none after that day

Software: Python 3.14.0, lxml 6.0.2, git version 2.52.0.windows.1.

## Decisions made by hand

1. **Scope and order.** Every law in e-Gov's bulk download, in force or promulgated: the six codes first, then a
   hand-picked list of the most-cited laws, then the rest by type (法律, 政令, 勅令, 府省令, 規則), each by law ID.
2. **e-Gov's revision record is the evidence.** The amending laws' own texts (改め文) were not parsed. Each revision
   names one law and one day.
3. **The baseline is the publisher's.** See the README.
4. **Supplementary provisions are text of the law.** Each is one file, added by the law it belongs to.
5. **Ruby readings and the extract flag are left out**, as in the first build.
6. **Earlier versions as corrections.** The published history only grows, so the earlier revisions of a law published
   first as its current text cannot go before it: they are appended after it as correction commits in the shared
   git-for-law format (`Kind: correction`, `In-force:`, `Corrects:`, `Supersedes:`, `Reason:`, `Act-path:`, `Files:`),
   which readers apply by day. No tag is added for a correction.
7. **Breadth first.** Every law not yet given its history is published as its current text alone, one version labelled
   `oldest version available`, so the whole statute book is here before the histories are; the histories follow as
   new commits on top. A current text the reader cannot split into provisions is published as a single-file act
   (`text.md`, `Layout: single file`), its words still checked against the XML. A law whose history the parser
   cannot read exactly is held, not approximated, and listed for later work.
8. **Japanese only**, the official language.
9. **Appended tables that would share a file.** Two laws in force were left out of the breadth-first build of
   2026-11-03 because two or more of their appended tables would have been written to one file, and a law the
   build cannot lay out exactly is held: 保険業法施行規則 (平成八年大蔵省令第五号, 408M50000040005) has thirteen
   tables titled 別表, and 厚生労働省組織規則 (平成十三年厚生労働省令第一号, 413M60000100001) has 別表第二（一） and
   別表第二（二）, both `appdx/table-2.md` once the bracket is read as the related-article note it is in other laws.
   No other law in e-Gov has such a pair. From the append of 2026-12-10 the tables of a law that would share a
   name are each `appdx/tablex-<n>.md`, numbered in the order of the text (the name already used for a table
   title that is not of the form 別表第…), and both laws were added with their full history. e-Gov's records of
   the other twenty laws that append added were all entered after its data of 2026-11-02 (the earliest on
   2026-11-09, by their `updated` field).
10. **A text e-Gov changed after it was published here** (the same revision ID, other words) is set to e-Gov's
   current XML in a labelled correction commit by the publisher (`Kind: correction`, `Reason: e-Gov changed the
   text of this revision after it was published here`), dated the revision's day, before any later revision of
   that law. A law whose text held differs from e-Gov's only in layout (a case the converter does not yet lay
   out as the first build did) is held and not extended.

## What an AI model did

The history was built by an AI model, working from a brief by the user at Lexifina. The model wrote the code that turns e-Gov's data into
this history and these documents, ran it, and checked the results. It did **not** write or edit any legal text: every
word of every provision, every date and every law's number and title is copied by the code from e-Gov. No AI model is
called when the history is built or checked. The work was not reviewed line by line by a lawyer. e-Gov's law data is
for reference: the authoritative text of a law is the one promulgated in the Official Gazette (官報).
