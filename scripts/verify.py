#!/usr/bin/env python3
"""核验七份原件、五篇主文、篇内定位与离线索引。可指定目录另从 PDF 重读核验。"""

import argparse
import json
import re
import sys
from collections import defaultdict

sys.dont_write_bytecode = True
import lookup as lib
from reading import ASPECTS, PAPERS, TYPES


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def check_links():
    checked = 0
    for p in lib.ROOT.rglob("*.md"):
        if ".git" in p.parts or lib.ROOT / "sources" in p.parents:
            continue
        for target in re.findall(r"\]\(([^()\s]+)\)", p.read_text(encoding="utf-8")):
            if target.startswith(("https://", "#")):
                continue
            file = (p.parent / target.split("#")[0]).resolve()
            require(lib.ROOT in file.parents and file.is_file(), f"无效链接 {p.name} → {target}")
            checked += 1
    return checked


def check_tables(idx):
    # 分步查阅必须覆盖完整的实践流程。
    whole = lib.workflow().partition("\n---\n")[0]
    body = whole[whole.index("## 1") :].strip()
    parts = [lib.workflow(str(i)) for i in range(1, 8)]
    require(" ".join(parts).split() == body.split(), "分步流程与正文不一致")
    for name, size in (
        ("topics", 64),
        ("catalog", 654),
        ("methods", 88),
        ("evidence", 736),
        ("ocr-pages", 1568),
        ("ocr-sources", 4),
        ("applications", 649),
        ("pathways", 8),
    ):
        rows = lib.table(name)
        require(
            len(rows) == size and all(None not in r and None not in r.values() for r in rows),
            f"{name} 字段不齐或行数不符",
        )
    require(set(idx.chapters) == set(range(1, 65)), "专题号重复或缺失")
    routes = lib.table("questions")
    routed = set()
    for route in routes:
        key = route["专题号"]
        terms = route["检索短语"].split("、")
        require(
            key.isdecimal()
            and int(key) in idx.chapters
            and int(key) not in routed
            and len(terms) == len(set(terms))
            and all(lib.norm(t) for t in terms)
            and bool(route["先核哪件事"].strip()),
            f"问题表的专题号、检索短语或提问异常 {key}",
        )
        routed.add(int(key))
    require(bool(routed), "问题表为空")
    require(set(idx.entries) == set(range(1, 655)), "目录号重复或缺失")
    require(
        len(idx.cautions) == len(lib.table("cautions"))
        and all(k.isdecimal() and int(k) in idx.entries for k in idx.cautions),
        "校读提示对应的条目异常",
    )
    require(set(idx.methods) == {(g, n) for g in [12, 60, 16] for n in range(1, g + 1)}, "条号不全")
    files = {p.name for p in (lib.ROOT / "chapters").glob("ch*.md")}
    require(
        len(files) == 64 and files == {x["文件"] for x in idx.chapters.values()}, "专题文件不符"
    )
    notes = {}
    for n, row in idx.chapters.items():
        body = (lib.ROOT / "chapters" / row["文件"]).read_text(encoding="utf-8")
        require(body.startswith(f"# {n:02}　{row['题名']}\n"), f"专题 {n} 题名错位")
        require("## Worked Example" in body and "## 实践检验" in body, f"专题 {n} 缺实例")
        notes[n] = set()
        labels = re.findall(r"^- \*\*([^*]+)\*\*", body.split("## 按篇核查")[-1], re.MULTILINE)
        for label in labels:
            for a, b in re.findall(r"(\d{3})(?:[–-](\d{3}))?", label):
                notes[n].update(range(int(a), int(b or a) + 1))
        expect = {j for j, r in idx.entries.items() if int(r["专题号"]) == n}
        require(notes[n] == expect, f"专题 {n} 的札记与目录号不符 {notes[n] ^ expect}")
    covered = defaultdict(set)
    for j, row in idx.entries.items():
        a, b = int(row["起页"]), int(row["止页"])
        vol = int(row["卷"])
        lo, hi = lib.VOLUMES[vol]
        topic = idx.chapters[int(row["专题号"])]
        require(
            lo <= a <= b <= hi and lib.includes(topic, vol, a) and row["文件"] == topic["文件"],
            f"目录 {j} 错位",
        )
        covered[vol].update(range(a, b + 1))
        if row["总目号"] != lib.DASH:
            root = idx.entries[int(row["总目号"])]
            require(
                int(row["总目号"]) < j
                and lib.includes(root, vol, a)
                and lib.includes(root, vol, b),
                f"目录 {j} 所属总目错误",
            )
    covered[7].update((34, 35, 36))  # 分期扉页及空页
    covered[3].update(range(599, 619))  # 集体决议另行插排的残段
    for v, start in enumerate((6, 223, 502, 719, 961, 17, 25), 1):
        require(covered[v] == set(range(start, lib.VOLUMES[v][1] + 1)), f"卷{v}正文页不连续")
    for (g, n), row in idx.methods.items():
        doc = idx.entries[{12: 149, 60: 302, 16: 363}[g]]
        require(
            all(doc[k] == row[k] for k in ["目录号", "卷", "专题号"])
            and all(lib.includes(doc, int(row["卷"]), int(row[k])) for k in ["起页", "止页"]),
            f"{g}组第{n}条超出所属篇目",
        )
    hits = set()
    for row in idx.evidence:
        n = int(row["专题号"])
        p = int(row["PDF页"])
        require(lib.includes(idx.chapters[n], int(row["卷"]), p), f"专题 {n} 第{p}页超范围")
        hits.add((n, p, row["核对词"]))
    require(len(hits) == 736 and {n for n, p, k in hits} == set(idx.chapters), "定位词缺失或重复")
    markers = set()
    for row in lib.table("ocr-pages"):
        vol = int(row["卷"])
        markers.add((vol, int(row["文字版页"])))
        if row["合订本候选页"] != lib.DASH:
            require(
                all(int(p) in covered[vol] for p in row["合订本候选页"].split("/")),
                "文字版候选页越界",
            )
    expected = {
        (int(s["卷"]), p) for s in lib.table("ocr-sources") for p in range(1, int(s["页标数"]) + 1)
    }
    require(markers == expected, "文字版页标不全")
    print(
        f"索引通过 · 7 步实践流程，64 个专题，654 个目录项，88 条，736 个定位记录，1568 个分卷页标，{len(routed)} 组问题，{check_links()} 个本地链接"
    )


def check_reading(idx):
    """五篇 → 方法 → 条件对读。任何方向都不能有孤项。"""
    r = idx.reading
    main = set(PAPERS.values())
    require(set(r.applications) == set(idx.entries) - main, "主文与应用表未完整分开")
    require(len(r.cards) == 44, "方法总数不符")
    all_steps = set()
    for paper in main:
        filename = lib.REFS / "core" / f"{paper:03}.md"
        book = idx.entries[paper]
        require(filename.read_text(encoding="utf-8").startswith(f"# 《{book['题名']}》"),
                f"主文题名错位 {paper:03}")
        cards = [r.cards[k] for k in r.by_paper(paper)]
        require({c.aspect for c in cards} == set(ASPECTS), f"主文 {paper:03} 缺分析、认识或行动")
        for c in cards:
            steps = list(map(int, c.steps.split("、")))
            require(steps == sorted(set(steps)), f"{c.key} 步骤次序或重复")
            all_steps.update(steps)
            require(int(book["起页"]) <= c.page <= int(book["止页"]) and r.uses[c.key],
                    f"{c.key} 页码越界或没有应用")
    require(all_steps == set(range(1, 8)), "主文方法未贯穿七步")
    for n, row in r.applications.items():
        book = idx.entries[n]
        methods = row["主文方法"].split("+")
        require(row["类型"] in TYPES and row["目录号"] == book["目录号"]
                and all(t.strip() for t in row.values())
                and len(set(methods)) == len(methods)
                and int(book["起页"]) <= int(row["PDF页"]) <= int(book["止页"]),
                f"目录 {n:03} 应用字段、方法或定位页异常")
    require(len({p["入口"] for p in r.paths}) == len(r.paths), "入口重复")
    for path in r.paths:
        keys = set(path["主文方法"].split("+"))
        terms = path["检索短语"].split("、")
        require(keys and keys <= r.cards.keys() and all(t.strip() for t in path.values())
                and len(terms) == len(set(terms)) and all(path in r.matches(t) for t in terms),
                f"问题入口异常 {path['入口']}")
        for number in path["条件对读"].split("+"):
            example = r.applications[int(number)]
            require(keys.intersection(example["主文方法"].split("+")),
                    f"对读 {number} 无对应的入口方法")
    print(f"映射通过 · {len(main)} 篇主文，{len(r.cards)} 个方法，{len(r.applications)} 项条件对读，"
          f"{len(r.paths)} 组问题入口")


def title_span(n, name, page):
    """在物理页中定位正文题名。兼容原印异文、题中注号及短题名重现。"""
    title = "".join(name.removesuffix("（五·七指示）").split())
    if n != 248:
        title = title.replace("--", "——")
    if n == 133:
        title = title.replace("淮海战役的", "淮海战役的的")
    if n == 215:
        title = title.replace("我们党的一些", "我们党的—些")
    start = page.find(title)
    if start >= 0 and not (n > 230 and len(title) < 6):
        return start, start + len(title)
    gap = r"(?:\[\d+\]|[（(]\d+[）)]|[ *、—⑴])*"
    matches = list(re.finditer(gap.join(map(re.escape, title)), page))
    require(bool(matches), f"目录 {n:03} 未定位到标题 {name}")
    headers = [m for m in matches if re.match(r"[*（(]|\[\d+\]", page[m.end():])]
    return (headers[0] if len(headers) == 1 else matches[0]).span()


def entry_pages(entries, pages):
    """限制在本题名之后、下个同级题名之前。总目可含子目。"""
    base = {i: max(5, int(r["卷"])) for i, r in entries.items()}
    start = {i: int(r["起页"]) for i, r in entries.items()}
    positions = {
        i: title_span(i, r["题名"], pages[base[i]][start[i]]) for i, r in entries.items()
    }
    for i, r in entries.items():
        j = i + 1
        while j in entries and entries[j]["总目号"] == r["目录号"]:
            j += 1
        for p in range(start[i], int(r["止页"]) + 1):
            s = pages[base[i]][p]
            left = positions[i][1] if p == start[i] else 0
            right = positions[j][0] if base.get(j) == base[i] and start[j] == p else len(s)
            require(left <= right, f"相邻篇目 {i:03}、{j:03} 标题次序异常")
            yield (i, p), s[left:right]


def check_sources(idx, directory, direct=False):
    for row in lib.table("ocr-sources"):
        md = lib.local_source(row["文字版文件名"], row["字节SHA256"], directory)
        marks = re.findall(r"<!-- PDF page (\d+) -->", md.read_text(encoding="utf-8"))
        require(list(map(int, marks)) == list(range(1, int(row["页标数"]) + 1)),
                f"卷{row['卷']} 页标不连续")
    pages = {}
    for volume in (5, 6, 7):
        if direct:
            path = lib.pdf_source(volume, directory)
            raw = lib.extract_pages(path, range(1, lib.VOLUMES[volume][1] + 1))
        else:
            raw = dict(enumerate(lib.offline_pages(volume, directory), 1))
        pages[volume] = {p: "".join(text.split()) for p, text in raw.items()}
    bounded = dict(entry_pages(idx.entries, pages))
    misses = []
    for row in idx.evidence:
        p = int(row["PDF页"])
        if "".join(row["核对词"].split()) not in pages[max(5, int(row["卷"]))][p]:
            misses.append(f"专题{row['专题号']} PDF {p} · {row['核对词']}")
    for (g, k), row in idx.methods.items():
        lo, hi = int(row["起页"]), int(row["止页"])
        text = "".join(bounded[int(row["目录号"]), p] for p in range(lo, hi + 1))
        if "".join(row["核对词"].split()) not in text:
            misses.append(f"条文 {g}:{k} PDF {lo}–{hi} · {row['核对词']}")
    for c in idx.reading.cards.values():
        if "".join(c.term.split()) not in bounded[c.paper, c.page]:
            misses.append(f"主文 {c.key} PDF {c.page} · {c.term}")
    for n, row in idx.reading.applications.items():
        p = int(row["PDF页"])
        if "".join(row["定位词"].split()) not in bounded[n, p]:
            misses.append(f"目录 {n:03} PDF {p} · {row['定位词']}")
    require(not misses, "未能在指定位置核对下列词语\n" + "\n".join(misses))
    source = "重读 PDF" if direct else "随包离线页索引"
    print(f"原件通过 · {source}，7 份文件指纹，2264 个物理页，654 项题名，736 条专题定位，"
          "88 条条文定位，44 个主文方法与 649 项对读的篇内定位。核词不验证推论或史料真伪。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", help="额外在指定目录用 PyMuPDF 或 pypdf 重读三份 PDF 并检查四份文字版")
    args = parser.parse_args()
    try:
        manifest = json.loads((lib.ROOT / "provenance.json").read_text(encoding="utf-8"))
        require(len(manifest["sources"]) == 3, "PDF 清单不完整")
        idx = lib.Index()
        check_tables(idx)
        check_reading(idx)
        directory = lib.ROOT / "sources"
        files = {r["filename"] for r in manifest["sources"]}
        files.update(r["文字版文件名"] for r in lib.table("ocr-sources"))
        require(manifest["source_directory"] == directory.name
                and manifest["supplementary_manifest"] == "references/ocr-sources.tsv"
                and manifest["total_bundled_files"] == len(files) == 7, "随包原件清单异常")
        require({p.name for p in directory.iterdir() if p.name != ".DS_Store"} == files
                and all(not (directory / n).is_symlink() for n in files),
                "随包原件目录缺件、含额外文件或使用软链接")
        check_sources(idx, directory)
        if args.source_dir is not None:
            require(args.source_dir.strip(), "原书目录不能为空")
            check_sources(idx, args.source_dir, direct=True)
    except (KeyError, OSError, ValueError, EOFError, IndexError) as exc:
        print(f"检查失败 · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
