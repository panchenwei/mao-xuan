#!/usr/bin/env python3
"""检查离线索引，可选用匹配版本的本地文件核对篇名和定位词。"""

import argparse
import json
import re
import sys
from collections import defaultdict

sys.dont_write_bytecode = True
import lookup as lib


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def check_links():
    checked = 0
    for p in lib.ROOT.rglob("*.md"):
        if ".git" in p.parts:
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


def check_sources(idx, directory):
    for row in lib.table("ocr-sources"):
        md = lib.local_source(row["文字版文件名"], row["字节SHA256"], directory)
        marks = re.findall(r"<!-- PDF page (\d+) -->", md.read_text(encoding="utf-8"))
        require(
            list(map(int, marks)) == list(range(1, int(row["页标数"]) + 1)),
            f"卷{row['卷']} 页标不连续",
        )
    terms = defaultdict(list)
    for r in idx.entries.values():
        name = r["题名"].removesuffix("（五·七指示）")
        terms[max(5, int(r["卷"]))].append(
            (int(r["起页"]), int(r["起页"]), name, "目录" + r["目录号"])
        )
    for r in idx.evidence:
        terms[max(5, int(r["卷"]))].append(
            (int(r["PDF页"]), int(r["PDF页"]), r["核对词"], "专题" + r["专题号"])
        )
    for r in idx.methods.values():
        terms[max(5, int(r["卷"]))].append(
            (int(r["起页"]), int(r["止页"]), r["核对词"], r["组"] + ":" + r["条"])
        )
    misses = []
    for vol, items in terms.items():
        path = lib.pdf_source(vol, directory)
        pages = lib.extract_pages(
            path, sorted({p for a, b, _, _ in items for p in range(a, b + 1)})
        )
        for a, b, key, kind in items:
            text = "".join(pages[p] for p in range(a, b + 1))
            if kind.startswith("目录"):
                # 目录用规范字形。两处印本原形见校读提示。
                if kind == "目录133":
                    text = "".join(text.split()).replace("战役的的作战", "战役的作战")
                if kind == "目录215":
                    text = "".join(text.split()).replace("党的—些", "党的一些")
                clean = re.sub(r"\[\s*\d+\s*\]|⑴", "", text)
                ok = lib.norm(key) in lib.norm(clean) or lib.norm(key) in lib.norm(text)
            else:
                ok = "".join(key.split()) in "".join(text.split())
            if not ok:
                misses.append(f"{kind} PDF {a}–{b} · {key}")
    require(not misses, "未能核对下列词语或题名\n" + "\n".join(misses))
    print(
        "原件通过 · 7 份文件指纹，654 项题名，736 条专题定位，88 条条文定位。核词不验证推论或史料真伪。"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", help="可选，同时核对指定目录的三份 PDF 和四份文字版")
    args = parser.parse_args()
    try:
        manifest = json.loads((lib.ROOT / "provenance.json").read_text(encoding="utf-8"))
        require(len(manifest["sources"]) == 3, "PDF 清单不完整")
        idx = lib.Index()
        check_tables(idx)
        if args.source_dir is not None:
            check_sources(idx, args.source_dir)
    except (KeyError, OSError, ValueError) as exc:
        print(f"检查失败 · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
