"""五篇主文、方法与条件应用的双向索引。只解析随技能提供的表和主文。"""

from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

PAPERS = {"实": 17, "矛": 18, "持": 27, "调": 7, "战": 13}
ASPECTS = ("分析", "认识", "行动")
TYPES = {"先例", "应用", "对读", "反例", "限度", "编校", "集体", "辨析"}
CARD = re.compile(
    r"## (?P<key>[实矛持调战][1-9][0-9]*) (?P<title>[^\n]+)\n\n"
    r"(?P<aspect>分析|认识|行动) · 步骤 (?P<steps>[1-7](?:、[1-7])*) · "
    r"(?P<section>[^\n·]+) · PDF (?P<page>[1-9][0-9]*) · (?P<term>[^\n]+)\n\n"
    r"(?P<argument>[^\n]+)\n\n(?P<use>[^\n]+)"
)


@dataclass(frozen=True)
class Card:
    key: str
    title: str
    aspect: str
    steps: str
    section: str
    page: int
    term: str
    argument: str
    use: str

    @property
    def paper(self):
        return PAPERS[self.key[0]]


def load_cards(directory: Path):
    cards = {}
    for prefix, number in PAPERS.items():
        path = directory / f"{number:03}.md"
        parts = re.split(r"(?=^## )", path.read_text(encoding="utf-8"), flags=re.M)
        if len(parts) < 2 or not parts[0].startswith("# 《"):
            raise ValueError(f"主文缺标题或方法 {path.name}")
        for ix, part in enumerate(parts[1:], 1):
            match = CARD.fullmatch(part.strip())
            key = f"{prefix}{ix}"
            if not match or match["key"] != key:
                raise ValueError(f"方法编号、次序或字段错误 {path.name} {key}")
            data = match.groupdict()
            data["page"] = int(data["page"])
            cards[key] = Card(**data)
    return cards


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if c.isalnum())


class Reading:
    def __init__(self, refs, entries, applications, pathways):
        self.entries = entries
        self.cards = load_cards(refs / "core")
        self.applications = {int(x["目录号"]): x for x in applications}
        self.paths = pathways
        self.uses = {key: [] for key in self.cards}
        if len(self.applications) != len(applications):
            raise ValueError("应用表目录号重复")
        for n, row in self.applications.items():
            for key in row["主文方法"].split("+"):
                if key not in self.uses:
                    raise ValueError(f"目录{n:03}的主文方法不存在 · {key}")
                self.uses[key].append(n)

    def matches(self, query):
        needle = normalize(query)
        hits = []
        for row in self.paths:
            words = [normalize(w) for w in row["检索短语"].split("、")]
            size = max((len(w) for w in words if w and w in needle), default=0)
            if size:
                hits.append((size, row))
        return [r for _, r in sorted(hits, key=lambda pair: -pair[0])]

    def describe(self, key):
        card = self.cards[key]
        book = self.entries[card.paper]
        return (f"{key} {card.title} · 《{book['题名']}》{card.section} · "
                f"卷{book['卷']} PDF {card.page} · 定位词“{card.term}”")

    def by_paper(self, number):
        return [k for k, c in self.cards.items() if c.paper == number]

    def route(self, row):
        print("方法入口 · " + row["入口"])
        print("  " + row["先核哪件事"])
        for key in row["主文方法"].split("+"):
            print("  " + self.describe(key))
        for n in row["条件对读"].split("+"):
            article = self.entries[int(n)]
            example = self.applications[int(n)]
            edition = " 非官方汇编" if int(article["卷"]) > 5 else ""
            print(f"  条件对读 · --trace {n} {article['题名']} · 卷{article['卷']}{edition} "
                  f"PDF {example['PDF页']} · {example['条件与用法']}")
        if row["主文方法"].startswith(("矛9+", "矛10+", "矛1+")):
            print("  详见 references/relations.md。")
        if row["主文方法"].startswith("矛10+"):
            print("  三元对立是三方分析的现代检索词。第六卷非官方汇编 491 页的“三元论”另有所指。")

    @staticmethod
    def clean_query(query):
        value = unicodedata.normalize("NFKC", query).strip()
        if value.startswith("《") and value.endswith("》"):
            value = value[1:-1].strip()
        return value

    def select(self, query):
        value = self.clean_query(query)
        if not value:
            raise ValueError("请给出主文篇名或方法编号。")
        if value in self.cards:
            return [value]
        for prefix, n in PAPERS.items():
            if value in (prefix, self.entries[n]["题名"]) or (
                value.isdecimal() and len(value) <= 3 and int(value) == n
            ):
                return self.by_paper(n)
        for row in self.paths:
            if value in [normalize(w) for w in row["检索短语"].split("、")] + [row["入口"]]:
                return row["主文方法"].split("+")
        raise ValueError("没有这一主文或方法。用 --core 查看五篇和编号，应用篇目用 --trace 目录号。")

    def core(self, query):
        if query is None:
            for prefix, number in PAPERS.items():
                book = self.entries[number]
                print(f"{number:03} 《{book['题名']}》 · 卷{book['卷']} PDF "
                      f"{book['起页']}–{book['止页']} · references/core/{number:03}.md")
                for key in self.by_paper(number):
                    c = self.cards[key]
                    print(f"  {key} {c.title} · {c.aspect} · PDF {c.page} · {len(self.uses[key])} 项对读")
            return
        keys = self.select(query)
        for key in keys:
            c = self.cards[key]
            print(self.describe(key))
            print(f"  {c.aspect} · 步骤 {c.steps} · references/core/{c.paper:03}.md")
            print("  原文脉络 · " + c.argument)
            print("  现代用法 · " + c.use)
            print(f"  条件对读 · {len(self.uses[key])} 项 · --trace {key}")
        if "矛10" in keys:
            print("三元对立是现代检索词。对读 212、052 与 413，详见 references/relations.md。")

    def application(self, n):
        row = self.applications[n]
        entry = self.entries[n]
        edition = "（非官方汇编）" if int(entry["卷"]) > 5 else ""
        print(f"  {row['类型']} · 卷{entry['卷']}{edition} PDF {row['PDF页']} · "
              f"定位词“{row['定位词']}” · {row['主文方法']}")
        print(f"  原文情境 · {row['原文情境']}\n  今日核查 · {row['条件与用法']}")
        print(f"  查原页 · --at {entry['卷']}:{row['PDF页']} --find {row['定位词']}")

    def trace(self, query, limit, entry):
        value = self.clean_query(query)
        exact = [n for n, row in self.entries.items()
                 if value == unicodedata.normalize("NFKC", row["题名"])]
        if len(exact) > 1:
            print(f"同名目录项有 {len(exact)} 个，请按题署和目录号用 --trace 区分。")
            for n in exact:
                entry(self.entries[n])
            return
        if exact:
            value = str(exact[0])
        if value.isdecimal():
            if len(value) > 3 or int(value) not in self.entries:
                raise ValueError("目录号范围为 1 至 654。")
            n = int(value)
            if n in self.applications:
                entry(self.entries[n])
                self.application(n)
                print("由此对读主文。对应关系为现代编排，不能证明写作时的引用关系。")
                for key in self.applications[n]["主文方法"].split("+"):
                    print("  " + self.describe(key) + f" · --core {key}")
                if "矛10" in self.applications[n]["主文方法"].split("+"):
                    print("三元对立是现代检索词，参看 references/relations.md。")
                return
        keys = self.select(query)
        for key in keys:
            print(self.describe(key))
        if "矛10" in keys:
            print("三元对立是现代检索词，三方原例见 212。第六卷非官方汇编目录 413 所说的三元论另有所指。")
        # 用问题短语查询时先给最贴题的原例和辨析，随后补充其余对读。
        selected = next((p for p in self.paths if value == p["入口"]
                         or value in p["检索短语"].split("、")), None)
        lead = list(map(int, selected["条件对读"].split("+"))) if selected and not exact else []
        related = set(n for key in keys for n in self.uses[key])
        numbers = [n for n in lead if n in related] + sorted(related - set(lead))
        print(f"条件对读 · 命中 {len(numbers)} 项。目录含总目、子目和编者材料，按目录号去重。")
        for n in numbers[:limit]:
            entry(self.entries[n])
            self.application(n)
        if len(numbers) > limit:
            print(f"已显示 {limit}/{len(numbers)} 项。查全部可加 --limit {len(numbers)}。")
