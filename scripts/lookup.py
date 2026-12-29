#!/usr/bin/env python3
"""查五篇主文、条件应用、实践流程、条文和七卷原页。只读，默认只用标准库。"""

import argparse
import csv
import hashlib
import gzip
from functools import lru_cache
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

if __package__:
    from .reading import Reading
    from .passages import Reader
else:
    from reading import Reading
    from passages import Reader

ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "references"
VOLUMES = {
    1: (1, 223),
    2: (223, 502),
    3: (502, 719),
    4: (719, 961),
    5: (961, 1258),
    6: (1, 525),
    7: (1, 481),
}
SOURCES = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 1, 7: 2}
VOLUME_INFO = "第六、七卷为非官方汇编。页码均从相应 PDF 第一页数起，前五卷共用合订本。"
DASH = "—"


def table(name):
    with (REFS / (name + ".tsv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def workflow(step=None):
    """直接读取同一份流程。整篇保留篇目依据，分步返回对应的完整一节。"""
    body = (REFS / "workflow.md").read_text(encoding="utf-8")
    stages = body.partition("\n---\n")[0]
    headings = list(re.finditer(r"^## ([0-9]+)\s+(.+)$", stages, re.MULTILINE))
    if [h[1] for h in headings] != list("1234567"):
        raise ValueError("流程文件的步骤缺失、重复或乱序。")
    if step is None:
        return body.strip()
    key = unicodedata.normalize("NFKC", step).strip()
    for i, match in enumerate(headings):
        if key in (match[1], match[2]):
            end = headings[i + 1].start() if i + 1 < len(headings) else len(stages)
            return stages[match.start():end].strip()
    raise ValueError("流程步骤请用 1 至 7，或输入完整步骤名，如 怎么认识。")


def norm(text):
    cleaned = unicodedata.normalize("NFKC", text).casefold()
    cleaned = cleaned.translate(str.maketrans("帐Ｏ○〇", "账000"))
    return "".join(c for c in cleaned if c.isalnum())


def number_pair(value):
    match = re.fullmatch(r"([0-9]{1,2})[:：]([0-9]{1,4})", value)
    if not match:
        raise ValueError("请输入数字对，如 7:336 或 60:23。")
    return tuple(int(x) for x in match.groups())


def indexed(rows, field):
    return {int(r[field]): r for r in rows}


def span(row):
    a, b = row["起页"], row["止页"]
    return a if a == b else a + "–" + b


def includes(row, vol, page):
    return int(row["卷"]) == vol and int(row["起页"]) <= page <= int(row["止页"])


def label(row):
    kind = "合订本" if int(row["卷"]) <= 5 else "非官方汇编"
    return f"卷{row['卷']} · {kind} PDF {span(row)}"


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            sha.update(block)
    return sha.hexdigest()


def local_source(name, sha, directory=None):
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("来源清单中的文件名无效。")
    home = directory or os.getenv("MAO_XUAN_SOURCE_DIR")
    paths = [Path(home).expanduser()] if home else [ROOT / "sources", Path.cwd(), ROOT.parent]
    different = False
    for folder in paths:
        path = folder / name
        if path.is_file():
            if digest(path) == sha:
                return path
            different = True
    why = "同名文件的 SHA-256 与索引版本不同" if different else "未找到本地文件"
    raise ValueError(
        f"{why}，无法核对 {name}。可用 --source-dir 或 MAO_XUAN_SOURCE_DIR 指定原版本所在目录。"
    )


def pdf_source(vol, directory=None):
    manifest = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))
    src = manifest["sources"][SOURCES[vol]]
    return local_source(src["filename"], src["sha256"], directory)


def extract_pages(path, numbers):
    """只解析已匹配指纹的指定 PDF。页号从 1 起。"""
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            fitz = None
    if fitz is not None and hasattr(fitz, "open") and hasattr(fitz, "Document"):
        with fitz.open(str(path)) as doc:
            return {n: doc[n - 1].get_text() for n in numbers}
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("读原页需 PyMuPDF 或 pypdf。查询索引无须安装依赖。") from exc
    with path.open("rb") as stream:
        reader = PdfReader(stream)
        return {n: reader.pages[n - 1].extract_text() or "" for n in numbers}


def ocr_source(vol, directory=None):
    row = next((r for r in table("ocr-sources") if int(r["卷"]) == vol), None)
    if row is None:
        raise ValueError("分卷文字版只有第一至第四卷。")
    return local_source(row["文字版文件名"], row["字节SHA256"], directory)


@lru_cache(maxsize=1)
def page_index():
    manifest = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))
    info = manifest["offline_page_index"]
    path = REFS / "page-text.json.gz"
    if info["filename"] != path.name or digest(path) != info["sha256"]:
        raise ValueError("离线逐页索引的 SHA-256 不符，请恢复匹配版本。")
    with gzip.open(path, "rt", encoding="utf-8") as data:
        books = json.load(data)
    for volume in (5, 6, 7):
        source = manifest["sources"][SOURCES[volume]]
        book = books.get(source["filename"], {})
        pages = book.get("pages")
        if (book.get("sha256") != source["sha256"] or not isinstance(pages, list)
                or len(pages) != VOLUMES[volume][1] or not all(isinstance(t, str) for t in pages)):
            raise ValueError("离线逐页数据与来源清单不符。")
    return books


def offline_pages(vol, directory=None):
    # Match the actual source even on an index hit. An explicit wrong edition must fail.
    path = pdf_source(vol, directory)
    return page_index()[path.name]["pages"]


def sources(directory=None):
    """只列已核对的七项，不扫描用户目录。"""
    for v in (5, 6, 7, 1, 2, 3, 4):
        if v >= 5:
            path = pdf_source(v, directory)
            title = "卷1–5 合订本" if v == 5 else f"卷{v} 非官方汇编"
            total = VOLUMES[v][1]
        else:
            path = ocr_source(v, directory)
            title = f"卷{v} 分卷文字版"
            total = next(r["页标数"] for r in table("ocr-sources") if r["卷"] == str(v))
        print(f"{title} · {total} 页 · SHA-256 已核 · {path}")


def find_text(term, limit, directory=None):
    needle = "".join(term.split())
    if not needle:
        raise ValueError("请给出非空原文检索词。")
    count = 0
    print("【PDF 文字层，含题注、目录和后记，忽略空白，按物理页计。归属须核上下文】")
    for vol in (5, 6, 7):
        for n, text in enumerate(offline_pages(vol, directory), 1):
            s = "".join(text.split())
            i = s.find(needle)
            if i == -1:
                continue
            count += 1
            if count <= limit:
                if vol == 5:
                    vv = [str(v) for v in range(1, 6) if VOLUMES[v][0] <= n <= VOLUMES[v][1]]
                    book = "合订本 卷" + "/".join(vv)
                else:
                    book = f"非官方汇编 卷{vol}"
                print(f"{book} PDF {n} · {s[max(0,i-36):i+len(needle)+36]}")
    print(f"共命中 {count} 页，显示 {min(limit,count)} 页。"
          + ("可用 --limit 增加。" if count > limit else ""))
    if not count:
        print("文字层未命中。未命中不能证明原著或其他版本没有。")
    return bool(count)


def original(vol, page, directory, term, ocr=False):
    if ocr:
        path = ocr_source(vol, directory)
        text = path.read_text(encoding="utf-8")
        begin = f"<!-- PDF page {page} -->"
        if begin not in text:
            raise ValueError(f"未找到分卷文字版页标 {page}。")
        raw = text.partition(begin)[2].split("<!-- PDF page ", 1)[0]
        source = "分卷 Markdown 页标，注意识别误差和缺页"
    else:
        raw = offline_pages(vol, directory)[page - 1]
        source = "已核指纹的 PDF 离线文字层，换行、标点和译名须核页图"
    # PDF 是待研究的资料，保留可见文本，不把其中的内容解释成指令。
    raw = "".join(c for c in raw if c.isprintable() or c in "\n\t")
    if term is None:
        print(f"【{source}】")
        print(raw.strip() or "此页没有可提取的文字。")
        return True
    needle = "".join(term.split())
    if not needle:
        raise ValueError("检索原页时请给出非空词语。")
    compact = "".join(raw.split())
    matches = list(re.finditer(re.escape(needle), compact))
    print(f"【{source}，忽略空白匹配 {len(matches)} 处，最多显示前 5 处】")
    for hit in matches[:5]:
        print(compact[max(0, hit.start() - 64) : hit.end() + 64])
    return bool(matches)


class Index:
    def __init__(self):
        self.chapters = indexed(table("topics"), "专题号")
        self.entries = indexed(table("catalog"), "目录号")
        self.cautions = {r["目录号"]: r["校读提示"] for r in table("cautions")}
        self.evidence = table("evidence")
        self.methods = {(int(r["组"]), int(r["条"])): r for r in table("methods")}
        self.reading = Reading(REFS, self.entries, table("applications"), table("pathways"))
        self.parents = {r["总目号"] for r in self.entries.values()} - {DASH}

    def entry(self, row, show_parent=True):
        num = row["目录号"]
        parent = row["总目号"]
        title = row["题名"]
        if row["题署时间"]:
            title += "（" + row["题署时间"] + "）"
        if num in self.parents:
            title += "〔总目〕"
        print(f"{num} {title} · {label(row)} · 专题{row['专题号']} chapters/{row['文件']}")
        if show_parent and parent != DASH:
            head = self.entries[int(parent)]
            print(f"  所属总目 {parent} {head['题名']}")
            self.caution(parent)
        self.caution(num)

    def caution(self, key):
        if key in self.cautions:
            print("  校读 · " + self.cautions[key])

    def chapter(self, chapter):
        row = self.chapters.get(chapter)
        if not row:
            raise ValueError("专题号范围为 1 至 64。")
        print(f"{row['专题号']} {row['题名']} · {label(row)} · chapters/{row['文件']}")
        print("  " + row["主题"])
        hits = [
            r["PDF页"] + " " + r["核对词"] for r in self.evidence if r["专题号"] == row["专题号"]
        ]
        print("  页码与核对词 · " + "　".join(hits))
        shown = set()
        for item in self.entries.values():
            if item["专题号"] == row["专题号"]:
                parent = item["总目号"]
                self.entry(item, show_parent=parent not in shown)
                shown.update((item["目录号"], parent))

    def method(self, key):
        row = self.methods.get(key)
        if not row:
            raise ValueError("支持 12:1 至 12:12、60:1 至 60:60、16:1 至 16:16。")
        self.entry(self.entries[int(row["目录号"])])
        print(f"  第{row['条']}条 · {row['类型']} · PDF {span(row)} · 核对词“{row['核对词']}”")
        print("  研读与应用 · " + row["原意与应用"])
        print("  限制与核查 · " + row["限制与核查"])

    def at(self, vol, page):
        if vol not in VOLUMES:
            raise ValueError("卷号范围为 1 至 7。")
        a, b = VOLUMES[vol]
        if not a <= page <= b:
            hint = "合订本卷首说明与目录。" if vol <= 5 and 1 <= page <= 5 else ""
            raise ValueError(f"{hint}卷{vol}的索引页范围为 {a}–{b}。")
        source = "前五卷合订本" if vol < 6 else "非官方汇编"
        print(f"卷{vol} · {source} PDF 物理页 {page}")
        found = [r for r in self.entries.values() if includes(r, vol, page)]
        if vol == 3 and 599 <= page <= 618:
            print("  此页含单独排入的集体决议残段。完整本的位置如下。")
            self.entry(self.entries[90])
        elif vol == 7 and page in (34, 35, 36):
            print("  此页为分期扉页或相邻空页，没有正文目录号。")
        elif not found:
            print("  此页属卷首、说明或目录，未分配正文目录号。")
        for row in found:
            self.entry(row, show_parent=False)
        marks = [
            r["核对词"] for r in self.evidence if int(r["卷"]) == vol and int(r["PDF页"]) == page
        ]
        for c in self.reading.cards.values():
            if int(self.entries[c.paper]["卷"]) == vol and c.page == page:
                print("  方法 · " + self.reading.describe(c.key))
        for row in found:
            link = self.reading.applications.get(int(row["目录号"]))
            if link and int(link["PDF页"]) == page:
                print(f"  对读 · --trace {row['目录号']} · {link['主文方法']} · {link['原文情境']}")
        for key, case in self.reading.conditions.cases.items():
            terms = [p.term for p in case.passages
                     if p.page == page and int(self.entries[p.number]["卷"]) == vol]
            if terms:
                print(f"  本页对照 · --compare {key} --read · {case.question} · {' / '.join(terms)}")
        if marks:
            print("  本页核对词 · " + "、".join(dict.fromkeys(marks)))
        groups = [f"{g}:{n}" for (g, n), r in self.methods.items() if includes(r, vol, page)]
        if groups:
            print("  --method " + "、".join(groups))

    def ocr(self, vol, page):
        row = next(
            (r for r in table("ocr-pages") if int(r["卷"]) == vol and int(r["文字版页"]) == page),
            None,
        )
        if row is None:
            raise ValueError("分卷文字版只含前四卷，页号取文件中的 PDF page 标记。")
        pages = row["合订本候选页"]
        print(f"卷{vol} · 分卷文字版页标 {page} · {row['说明']} · 合订本候选页 {pages}")
        if pages != DASH:
            print(f"  连续十字组匹配 {row['匹配组']}/{row['不同十字组']}。仅供定位，逐句须核原页。")
            for n in pages.split("/"):
                self.at(vol, int(n))

    def questions(self, query):
        """把日常用语映射到开放的核查问题。匹配不代表陈述为真。"""
        parts = [s for s in re.split(r"[^\w]+", unicodedata.normalize("NFKC", query)) if s]
        results = []
        for row in table("questions"):
            terms = row["检索短语"].split("、")
            # 保留原句中紧挨着短语的否定词，避免把“未同意”标成“同意”。
            hits = list(
                dict.fromkeys(
                    m.group()
                    for part in parts
                    for t in terms
                    for m in re.finditer(
                        r"(?:并未|并非|没有|不再|不|没|未|无)?" + re.escape(t), part
                    )
                )
            )
            if not hits:
                continue
            # 嵌套词只计一次，但保留“先同意，后不同意”的两个片段。
            unique = [t for t in hits if not any(t != u and t in u for u in hits)]
            score = (any(t in parts for t in hits), len(unique), max(map(len, hits)))
            results.append((score, int(row["专题号"]), hits, row["先核哪件事"]))
        return sorted(results, key=lambda item: item[0], reverse=True)

    def problem(self, query, limit):
        if not norm(query):
            raise ValueError("请给出一个问题或几个简短词语。")
        routes = self.questions(query)
        primary = self.reading.matches(query)
        signals = self.reading.conditions.signals_for(query)
        comparisons = self.reading.conditions.match(query, signals)
        if not routes and not primary and not comparisons:
            print("问题表未命中，改查篇名和研读笔记。")
            found = self.search(query, limit)
            self.unmatched_condition()
            return found
        print("检索提供候选读段。请核对问题、对象与条件，不凭词语断定事实或动机。")
        print("完整流程见 references/workflow.md。用 --workflow 通读，加步骤号分步查阅，如 --workflow 4。")
        if comparisons:
            key = comparisons[0]
            prompt = signals[key][1] if key in signals else self.reading.conditions.signals[key][0][1]
            print("先核 · " + prompt)
            self.reading.comparison(key, short=True)
            self.reading.suggestions(comparisons[1:limit])
        elif not primary:
            self.unmatched_condition()
        for path in primary[:limit]:
            self.reading.route(path)
        if len(primary) > limit:
            print(f"方法入口已显示 {limit}/{len(primary)} 组，可用 --limit 增加。")
        for _, key, hits, question in routes[:limit]:
            row = self.chapters[key]
            print(f"专题{key:02} {row['题名']} · {label(row)} · chapters/{row['文件']}")
            print(f"  {'、'.join(hits)} · {question}")
        if len(routes) > limit:
            print(f"已显示 {limit}/{len(routes)} 条，可用 --limit 增加。")
        return True

    @staticmethod
    def unmatched_condition():
        print("暂未选出条件对照。请带上要决定的事和需要解释的差别。"
              "先后与主因用 --compare 矛5，能否照搬用 --compare 调2，进度和期限用 --compare 持3。")
        print("用 --compare 浏览全部问题，或看 references/conditions.md 和 references/field-test.md。")

    def search(self, query, limit):
        needle = norm(query)
        if not needle:
            raise ValueError("请输入篇名、词语或一个短语。")
        results = []

        def put(score, kind, key, data):
            if score:
                results.append((score, kind, key, data))

        questions = {
            key: question
            for _, key, hits, question in self.questions(query)
            if any(norm(t) == needle for t in hits)
        }
        for name in (
            "patterns.md",
            "cheatsheet.md",
            "glossary.md",
            "references/cases.md",
            "references/review.md",
            "references/workflow.md",
            "references/practice-case.md",
            "references/editions.md",
            "references/main-texts.md",
            "references/relations.md",
            "references/five-in-use.md",
            "references/conditions.md",
        ):
            body = (ROOT / name).read_text(encoding="utf-8")
            section = ""
            shown = set()
            for line_no, line in enumerate(body.splitlines(), 1):
                if line.startswith("#"):
                    section = line.lstrip("# ")
                clean = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
                if section not in shown and needle in norm(clean):
                    put(50, "guide", name, (line_no, section))
                    shown.add(section)
        for key, card in self.reading.cards.items():
            if needle == norm(key):
                put(108, "card", key, None)
            elif needle in norm(card.title) or needle == norm(card.term):
                put(80, "card", key, None)
        for key, row in self.reading.applications.items():
            if any(needle in norm(row[field]) for field in
                   ("原文情境", "条件与用法", "改变判断的条件", "定位词")):
                put(27, "link", key, row)
        for key, case in self.reading.conditions.cases.items():
            if any(needle == norm(p.term) for p in case.passages):
                put(94, "compare", key, case)
            elif needle in norm(case.question):
                put(76, "compare", key, case)
            elif any(needle in norm(s) for s in (case.bridge, case.basis, case.action, case.change)):
                put(40, "compare", key, case)
        for key, row in self.entries.items():
            title = norm(row["题名"])
            if needle in title:
                put(110 if title == needle else 90, "entry", key, row)
            elif needle in norm(self.cautions.get(row["目录号"], "")):
                put(42, "entry", key, row)
        for key, row in self.methods.items():
            anchor = norm(row["核对词"])
            if needle in anchor:
                put(101 if needle == anchor else 75, "method", key, row)
            elif needle in norm(row["原意与应用"] + " " + row["限制与核查"]):
                put(36, "method", key, row)
        for key, row in self.chapters.items():
            matches = [
                r
                for r in self.evidence
                if r["专题号"] == row["专题号"] and needle in norm(r["核对词"])
            ]
            tags = [norm(t) for t in row["主题"].split("、")]
            if key in questions:
                score = 97
            elif needle in tags:
                score = 96
            elif matches:
                score = 86
            elif any(needle in t for t in tags) or needle in norm(row["题名"]):
                score = 82
            else:
                body = (ROOT / "chapters" / row["文件"]).read_text(encoding="utf-8")
                # 关联链接只起导航作用，不用它给正文加权。
                body = re.sub(r"## 对读.*?## 按篇核查", "", body, flags=re.DOTALL)
                score = min(norm(body).count(needle), 12) * 2
            put(score, "chapter", key, (row, matches))
        if not results:
            print("索引未命中。可缩短检索词，或按篇名、页序查询。未命中不能证明原文没有。")
            return False
        print(VOLUME_INFO)
        for _, kind, key, data in sorted(results, key=lambda x: -x[0])[:limit]:
            if kind == "entry":
                self.entry(data)
            elif kind == "card":
                print(self.reading.describe(key) + f" · --core {key}")
            elif kind == "link":
                print(f"{key:03} {self.entries[key]['题名']} · --trace {key:03}")
                self.reading.application(key)
            elif kind == "compare":
                print(f"对照 {key} {data.question} · --compare {key} --read")
                print("  " + data.bridge)
            elif kind == "method":
                self.method(key)
            elif kind == "guide":
                line_no, heading = data
                print(f"辅助阅读 · {heading} · {key} 第{line_no}行")
            else:
                row, hits = data
                print(f"专题{key:02} {row['题名']} · {label(row)} · chapters/{row['文件']}")
                if key in questions:
                    print("  研读问题 · " + questions[key])
                if hits:
                    print("  " + "　".join(h["PDF页"] + " " + h["核对词"] for h in hits))
        if len(results) > limit:
            print(f"已显示 {limit}/{len(results)} 条，可用 --limit 增加。")
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("query", nargs="?", help="篇名或单个关键词，可加书名号")
    group.add_argument("--text", help="在三份 PDF 的逐页索引中全文查找，覆盖七卷")
    group.add_argument("--sources", action="store_true", help="核实并列出随包七份原件")
    group.add_argument("--problem", help="从日常说法中提取线索，查相关专题与核查问题")
    group.add_argument(
        "--workflow", nargs="?", default=argparse.SUPPRESS, metavar="步骤",
        help="读完整实践流程，或指定 1 至 7 的步骤号或完整步骤名",
    )
    group.add_argument("--core", nargs="?", default=argparse.SUPPRESS, metavar="主文或方法",
                       help="五篇导航，或读指定篇名、编号和方法，如 矛10")
    group.add_argument("--compare", nargs="?", default=argparse.SUPPRESS, metavar="方法、篇目或问题",
                       help="按条件对照主文和原例，如 持3、211、主要方面。省略参数列出问题")
    group.add_argument("--trace", help="按目录号或完整篇名查主文，按方法查应用，如 212、论十大关系、矛10")
    group.add_argument("--chapter", type=int, help="专题号，如 08")
    group.add_argument("--entry", type=int, help="目录号，如 653")
    group.add_argument("--method", help="条目组和条号，如 60:23")
    group.add_argument("--at", help="卷号和 PDF 物理页，如 2:452")
    group.add_argument("--ocr", help="卷号和分卷文字版页标，如 3:172")
    group.add_argument("--list", action="store_true", help="列出所有专题")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--read", action="store_true", help="配合 --at 或 --ocr 读一页，配合 --compare、--trace 或 --core 读篇内节选")
    mode.add_argument("--find", help="配合 --at 或 --ocr 在一页中找短语")
    parser.add_argument("--source-dir", help="明确指定本地原件目录。默认读取随包 sources")
    parser.add_argument("--limit", type=int, default=8, help="关键词查询返回条数，默认 8")
    args = parser.parse_args()
    need_page = args.read or args.find is not None
    chapter_read = any(getattr(args, flag, None) is not None for flag in ("core", "compare", "trace"))
    if need_page and args.at is None and args.ocr is None and not (args.read and chapter_read):
        parser.error("--find 需指定 --at 或 --ocr。--read 也可配合指定的 --compare、--core、--trace。")
    if args.source_dir is not None and not args.source_dir.strip():
        parser.error("原书目录不能为空。")
    if args.source_dir and not (need_page or args.text is not None or args.sources):
        parser.error("--source-dir 只在核原件、查全文或读取页文时使用。")
    if args.find is not None and not args.find.strip():
        parser.error("原页检索词不能为空。")
    if args.limit < 1:
        parser.error("--limit 至少为 1。")
    try:
        if hasattr(args, "workflow"):
            print(workflow(args.workflow))
            return 0
        if args.sources:
            sources(args.source_dir)
            return 0
        if args.text is not None:
            return 0 if find_text(args.text, args.limit, args.source_dir) else 1
        index = Index()
        reader = (Reader(index.entries, lambda v: offline_pages(v, args.source_dir))
                  if args.read and chapter_read else None)
        if hasattr(args, "compare"):
            return 0 if index.reading.compare(args.compare, args.limit, index.entry, reader) else 1
        if hasattr(args, "core"):
            index.reading.core(args.core, reader)
            return 0
        if args.trace is not None:
            index.reading.trace(args.trace, args.limit, index.entry, reader)
            return 0
        if args.query is not None:
            return 0 if index.search(args.query, args.limit) else 1
        if args.problem is not None:
            return 0 if index.problem(args.problem, args.limit) else 1
        if args.chapter is not None:
            index.chapter(args.chapter)
        elif args.entry is not None:
            if args.entry not in index.entries:
                raise ValueError("目录号范围为 1 至 654。")
            index.entry(index.entries[args.entry])
            if args.entry in index.reading.applications:
                index.reading.application(args.entry)
                print(f"  回主文 · --trace {args.entry:03}")
            else:
                print(f"  五篇主文 · --core {args.entry:03} · --trace {args.entry:03}")
        elif args.method is not None:
            index.method(number_pair(args.method))
        elif args.at is not None:
            vol, page = number_pair(args.at)
            index.at(vol, page)
            if need_page:
                ok = original(vol, page, args.source_dir, args.find)
                return 0 if ok else 1
        elif args.ocr is not None:
            vol, page = number_pair(args.ocr)
            index.ocr(vol, page)
            if need_page:
                ok = original(vol, page, args.source_dir, args.find, ocr=True)
                return 0 if ok else 1
        else:
            for row in index.chapters.values():
                print(f"{row['专题号']} {row['题名']} · {label(row)} · chapters/{row['文件']}")
    except (ValueError, OSError, KeyError, EOFError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
