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
from passages import entry_pages, check_location


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def headings(text):
    """本项目的链接指向纯文字标题。保留中文和编号，去掉标题里的标点。"""
    result = set()
    for title in re.findall(r"^#{1,6} (.+)$", text, re.M):
        slug = "".join(c for c in title.lower().strip() if c.isalnum() or c in "-_ ")
        result.add(slug.replace(" ", "-"))
    return result


def check_links():
    manifest = json.loads((lib.ROOT / "provenance.json").read_text(encoding="utf-8"))
    limits = {lib.ROOT / "sources" / row["filename"]: lib.VOLUMES[volume][1]
              for volume, row in enumerate(manifest["sources"], 5)}
    docs = {}
    checked = 0
    for p in lib.ROOT.rglob("*.md"):
        if ".git" in p.parts or lib.ROOT / "sources" in p.parents:
            continue
        for target in re.findall(r"\]\(([^()\s]+)\)", p.read_text(encoding="utf-8")):
            if target.startswith("https://"):
                continue
            path, sep, fragment = target.partition("#")
            file = (p.parent / path).resolve() if path else p
            require(lib.ROOT in file.parents and file.is_file(), f"无效链接 {p.name} → {target}")
            if sep and file in limits:
                page = re.fullmatch(r"page=([1-9]\d*)", fragment)
                require(page and int(page[1]) <= limits[file], f"PDF 跳页异常 {p.name} → {target}")
            elif sep:
                if file not in docs:
                    require(file.suffix == ".md", f"无法校对标题 {p.name} → {target}")
                    docs[file] = headings(file.read_text(encoding="utf-8"))
                require(fragment in docs[file], f"找不到标题 {p.name} → {target}")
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
        ("pathways", 9),
        ("cues", 44),
        ("signals", 52),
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
    require(len({x["改变判断的条件"] for x in r.applications.values()}) == len(r.applications),
            "改判说明重复，应按本篇条件分别写明")
    for n, row in r.applications.items():
        book = idx.entries[n]
        methods = row["主文方法"].split("+")
        require(row["类型"] in TYPES and row["目录号"] == book["目录号"]
                and all(t.strip() for t in row.values())
                and len(row["改变判断的条件"].strip()) >= 15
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
    guide = (lib.REFS / "conditions.md").read_text(encoding="utf-8")
    for key, case in r.conditions.cases.items():
        card = r.cards[key]
        link = f"conditions/{card.paper:03}.md#{key}-{lib.norm(case.question)}"
        numbers = "、".join(dict.fromkeys(f"{p.number:03}" for p in case.passages))
        row = f"| [{case.question}]({link}) | {key} {card.title} | {numbers} |"
        require(guide.count(row) == 1, f"条件索引未同步 {key}")
        require(r.conditions.match(case.question)[:1] == [key], f"{key} 题目反查异常")
        for p in case.passages:
            require(key in r.conditions.reverse[p.number], f"{key} 缺反向索引 {p.number:03}")
            require(key in r.conditions.match(p.term), f"{key} 无法从短语反查 {p.term}")
        for words in r.conditions.cues[key]:
            require(key in r.conditions.match("，".join(words), {}), f"{key} 检索线索失效 {words}")
    print(f"映射通过 · {len(main)} 篇主文，{len(r.cards)} 个方法，{len(r.applications)} 项条件对读，"
          f"{len(r.paths)} 组问题入口")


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
        if not check_location(bounded, pages, idx.entries, c.paper, c.page, c.term):
            misses.append(f"主文 {c.key} PDF {c.page} · {c.term}")
    for n, row in idx.reading.applications.items():
        p = int(row["PDF页"])
        if not check_location(bounded, pages, idx.entries, n, p, row["定位词"]):
            misses.append(f"目录 {n:03} PDF {p} · {row['定位词']}")
    count = 0
    for key, case in idx.reading.conditions.cases.items():
        for x in case.passages:
            count += 1
            if not check_location(bounded, pages, idx.entries, x.number, x.page, x.term):
                misses.append(f"对照 {key} 目录 {x.number:03} PDF {x.page} · {x.term}")
    require(not misses, "未能在指定位置核对下列词语\n" + "\n".join(misses))
    source = "重读 PDF" if direct else "随包离线页索引"
    print(f"原件通过 · {source}，7 份文件指纹，2264 个物理页，654 项题名，736 条专题定位，"
          f"88 条条文定位，44 个主文方法、649 项对读与 {count} 条条件对照的篇内定位。"
          "核词不验证推论或史料真伪。")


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
