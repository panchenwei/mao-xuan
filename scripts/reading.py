"""五篇主文、方法与条件应用的双向索引。只解析随技能提供的表和主文。"""

from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

if __package__:
    from .conditions import Conditions, book_title, normalize
else:
    from conditions import Conditions, book_title, normalize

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


class Reading:
    def __init__(self, refs, entries, applications, pathways):
        self.entries = entries
        self.children = {}
        for i, entry in entries.items():
            if entry["总目号"] != "—":
                self.children.setdefault(int(entry["总目号"]), []).append(i)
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

        self.conditions = Conditions(refs, entries, self.cards)
        self.related = {
            key: set(items) | {p.number for p in self.conditions.cases[key].passages
                               if p.number in self.applications}
            for key, items in self.uses.items()
        }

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

    def show_text(self, reader, number, page, term):
        if reader:
            print("  PDF 文字层节选 · " + reader(number, page, term))

    def passage(self, p, reader=None, short=False):
        vol = int(self.entries[p.number]["卷"])
        edition = "（非官方汇编）" if vol > 5 else ""
        print(f"  --trace {p.number:03} {book_title(self.entries, p.number)} · "
              f"卷{vol}{edition} PDF {p.page} · {p.layer} · 定位词“{p.term}”")
        self.show_text(reader, p.number, p.page, p.term)
        if not short:
            print("  段意 · " + p.meaning)

    def comparison(self, key, reader=None, short=False):
        case = self.conditions.cases[key]
        card = self.cards[key]
        print(f"对照 {key} {case.question} · --compare {key} --read")
        print("  主文 · " + self.describe(key))
        self.show_text(reader, card.paper, card.page, card.term)
        if not short:
            print("  主文脉络 · " + card.argument)
        print("  怎样对读 · " + case.bridge)
        if key == "矛10":
            print("  三元对立是现代检索词。须分清复杂过程中的多对矛盾、三方利益和原文所谈的三元论。")
        for passage in case.passages:
            self.passage(passage, reader, short)
        if not short:
            print("  以下为现代推演。请用本案事实替换示例中的条件和数字。")
            print("  判断依据 · " + case.basis)
            print("  先做什么 · " + case.action)
            print("  条件一变 · " + case.change)

    def suggestions(self, keys):
        for key in keys:
            print(f"  另查 · --compare {key} · {self.conditions.cases[key].question}")

    def titles(self, value):
        return [n for n, row in self.entries.items()
                if value == unicodedata.normalize("NFKC", row["题名"])]

    def compare(self, query, limit, entry, reader=None):
        if query is None:
            for key, case in self.conditions.cases.items():
                print(f"{key} {case.question} · --compare {key} --read")
            return True
        value = self.clean_query(query)
        if not normalize(value):
            raise ValueError("请给出方法编号、目录号、篇名或一句问题。")
        exact = self.titles(value)
        if not exact and re.fullmatch(r"(?:[+-]?\d+|[实矛调持战][+-]?\d+)", value) and not (
                value in self.cards or value.isdecimal()):
            raise ValueError("目录号或方法编号无效。用 --compare 查看全部问题。")
        if len(exact) > 1:
            self.trace(query, limit, entry)
            return True
        if value in self.cards:
            keys = [value]
        elif value.isdecimal() or exact or value in PAPERS:
            if value.isdecimal() and (len(value) > 3 or int(value) not in self.entries):
                raise ValueError("目录号范围为 1 至 654。")
            if exact:
                n = exact[0]
            elif value in PAPERS:
                n = PAPERS[value]
            else:
                n = int(value)
            if n in self.applications:
                keys = self.conditions.reverse.get(n)
                if not keys:
                    print("本项有篇内定位，未另作分段对照。以下列出本项和相关方法，不能当作对照例的直接出处。")
                    self.trace(str(n), limit, entry, reader)
                    return True
            else:
                keys = self.by_paper(n)
        else:
            signals = self.conditions.signals_for(value)
            keys = self.conditions.match(value, signals)
            if not keys:
                keys = list(dict.fromkeys(k for p in self.matches(value)
                                          for k in p["主文方法"].split("+")))
            if not keys:
                print("未命中条件对照。可用 --compare 浏览问题，或用 --text 查原书词句。")
                return False
            print("按词语选择读段。请核对题意和条件，例中的事实和数字仅供演示。")
            if keys[0] in signals:
                print("先核 · " + signals[keys[0]][1])
            self.comparison(keys[0], reader)
            self.suggestions(keys[1:limit])
            return True
        for key in keys[:limit]:
            self.comparison(key, reader)
        if len(keys) > limit:
            print(f"已显示 {limit}/{len(keys)} 组。查全部可加 --limit {len(keys)}。")
        return True

    def extra_passages(self, n, reader=None, keys=None):
        """同篇可有多段、不同时间或不同论证。基本索引只给第一条线索。"""
        row = self.applications[n]
        first = (int(row["PDF页"]), row["定位词"])
        for key in self.conditions.reverse.get(n, []):
            if keys is not None and key not in keys:
                continue
            case = self.conditions.cases[key]
            print(f"  本篇对照 · --compare {key} --read · {case.question}")
            for p in case.passages:
                if p.number == n and (p.page, p.term) != first:
                    self.passage(p, reader)

    def core(self, query, reader=None):
        if query is None:
            for prefix, number in PAPERS.items():
                book = self.entries[number]
                print(f"{number:03} 《{book['题名']}》 · 卷{book['卷']} PDF "
                      f"{book['起页']}–{book['止页']} · references/core/{number:03}.md")
                for key in self.by_paper(number):
                    c = self.cards[key]
                    print(f"  {key} {c.title} · {c.aspect} · PDF {c.page} · {len(self.related[key])} 项对读")
            return
        keys = self.select(query)
        for key in keys:
            c = self.cards[key]
            print(self.describe(key))
            print(f"  {c.aspect} · 步骤 {c.steps} · references/core/{c.paper:03}.md")
            self.show_text(reader, c.paper, c.page, c.term)
            print("  原文脉络 · " + c.argument)
            print("  现代用法 · " + c.use)
            print(f"  条件对读 · {len(self.related[key])} 项 · --trace {key} · --compare {key} --read")
        if "矛10" in keys:
            print("三元对立是现代检索词。对读 212、052 与 413，详见 references/relations.md。")

    def application(self, n, reader=None):
        row = self.applications[n]
        entry = self.entries[n]
        edition = "（非官方汇编）" if int(entry["卷"]) > 5 else ""
        print(f"  {row['类型']} · 卷{entry['卷']}{edition} PDF {row['PDF页']} · "
              f"定位词“{row['定位词']}” · {row['主文方法']}")
        self.show_text(reader, n, int(row["PDF页"]), row["定位词"])
        print(f"  原文情境 · {row['原文情境']}\n  今日核查 · {row['条件与用法']}")
        print("  改判条件（今用举例） · " + row["改变判断的条件"])
        print(f"  查原页 · --at {entry['卷']}:{row['PDF页']} --find {row['定位词']}")

    def subentries(self, n, limit, reader):
        children = self.children.get(n)
        if not children:
            return
        print(f"  本总目含 {len(children)} 个子目。总目与子目有重叠，不能重复计算证据。")
        for i in children[:limit]:
            row = self.applications[i]
            print(f"  --trace {i:03} {self.entries[i]['题名']} · PDF {row['PDF页']} · "
                  f"{row['原文情境']} · 定位词“{row['定位词']}”")
            self.show_text(reader, i, int(row["PDF页"]), row["定位词"])
        if len(children) > limit:
            print(f"  已显示 {limit}/{len(children)} 个子目。查全部用 --trace {n:03} --limit {len(children)}。")

    def trace(self, query, limit, entry, reader=None):
        value = self.clean_query(query)
        exact = self.titles(value)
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
                self.application(n, reader)
                self.extra_passages(n, reader)
                self.subentries(n, limit, reader)
                print("由此对读主文。对应关系为现代编排，不能证明写作时的引用关系。")
                for key in self.applications[n]["主文方法"].split("+"):
                    print("  " + self.describe(key) + f" · --core {key} · --compare {key}")
                if "矛10" in self.applications[n]["主文方法"].split("+"):
                    print("三元对立是现代检索词，参看 references/relations.md。")
                return
        keys = self.select(query)
        for key in keys:
            print(self.describe(key) + f" · --compare {key} --read")
            c = self.cards[key]
            self.show_text(reader, c.paper, c.page, c.term)
        if "矛10" in keys:
            print("三元对立是现代检索词，三方原例见 212。第六卷非官方汇编目录 413 所说的三元论另有所指。")
        # 用问题短语查询时先给最贴题的原例和辨析，随后补充其余对读。
        selected = next((p for p in self.paths if value == p["入口"]
                         or value in p["检索短语"].split("、")), None)
        lead = list(map(int, selected["条件对读"].split("+"))) if selected and not exact else []
        related = set().union(*(self.related[key] for key in keys))
        # 保留应用表独立索引。分段对照另有直接引到的篇目，也能沿原段反查。
        extra = [p.number for k in keys for p in self.conditions.cases[k].passages
                 if p.number in self.applications]
        numbers = list(dict.fromkeys([n for n in lead if n in related] + extra + sorted(related)))
        print(f"条件对读 · 命中 {len(numbers)} 项。目录含总目、子目和编者材料，按目录号去重。")
        for n in numbers[:limit]:
            entry(self.entries[n])
            self.application(n, reader)
            self.extra_passages(n, reader, keys)
        if len(numbers) > limit:
            print(f"已显示 {limit}/{len(numbers)} 项。查全部可加 --limit {len(numbers)}。")
