"""用同一份 Markdown 供人阅读和按条件查读。只做线索匹配，不判定哪种解释为真。"""

from collections import defaultdict
import csv
from dataclasses import dataclass
import json
import re
import unicodedata


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if c.isalnum())


def book_title(entries, number):
    row = entries[number]
    title = row["题名"]
    if row["总目号"] != "—":
        title = entries[int(row["总目号"])]["题名"] + " · " + title
    return "《" + title.replace("《", "〈").replace("》", "〉") + "》"


@dataclass(frozen=True)
class Passage:
    number: int
    page: int
    term: str
    layer: str
    meaning: str


@dataclass(frozen=True)
class Comparison:
    key: str
    question: str
    bridge: str
    passages: tuple
    basis: str
    action: str
    change: str


# 标题中可能还有「 · 」或括号，不能按列数截取篇名。
SOURCE = re.compile(
    r"- \[(\d{3})(《[^\n]+》)\]\(\.\./\.\./sources/([^/#\s]+)#page=([1-9]\d*)\)"
    r" · 卷(\d)(（非官方汇编）)? PDF ([1-9]\d*) · ([^·\n]+) · ([^\n]+)\n  ([^\n]+)"
)


def parse_source(block, entries, files):
    m = SOURCE.fullmatch(block)
    if not m:
        raise ValueError("原段链接格式不符 · " + block[:55])
    number, title, filename, anchor, volume, edition, page, layer, term, meaning = m.groups()
    n, v, p = int(number), int(volume), int(page)
    if (n not in entries or entries[n]["卷"] != volume or book_title(entries, n) != title
            or bool(edition) != (v > 5) or filename != files[max(5, v)] or anchor != page
            or not int(entries[n]["起页"]) <= p <= int(entries[n]["止页"])
            or not all(s.strip() for s in (term, layer, meaning))):
        raise ValueError(f"目录 {number} 篇名、版本、页码或原段信息不符")
    return Passage(n, p, term, layer, meaning)


def parse_comparison(section, entries, files, cards):
    # 保留文档中的自然段。题下的主文说明和每一项段意，在解析时各归回自己的定位行。
    folded = re.sub(r"^(\*\*怎样对读\*\*　[^\n]+|- \[\d{3}《[^\n]+)\n\n", r"\1\n",
                    section.strip(), flags=re.M)
    header, *blocks = folded.split("\n\n")
    head = re.fullmatch(r"## ([实矛持调战]\d+) ([^\n]+？)", header)
    if not head or not 6 <= len(blocks) <= 9:
        raise ValueError(f"条件对照标题或段数异常 · {header}")
    key, question = head.groups()
    main, sep, bridge = blocks.pop(0).partition("\n")
    if key not in cards or not sep or not bridge.strip() or "\n" in bridge:
        raise ValueError(f"{key} 缺主文对读说明")
    card = cards[key]
    expected = (f"**怎样对读**　[{book_title(entries, card.paper)}{card.section} · PDF {card.page}]"
                f"(../../sources/{files[5]}#page={card.page}) · {card.term}")
    if main != expected:
        raise ValueError(f"{key} 与主文篇名、节次或定位词不符")
    sources = tuple(parse_source(b, entries, files) for b in blocks[:-3])
    if (len({s.number for s in sources}) < 2
            or len({(s.number, s.page, s.term) for s in sources}) != len(sources)):
        raise ValueError(f"{key} 须有两项不同的目录材料，不能重复同一处定位")
    explanations = []
    for title, body in zip(("判断依据", "先做什么", "条件一变"), blocks[-3:]):
        label = f"**{title}**　"
        if not body.startswith(label) or not body[len(label):].strip() or "\n" in body:
            raise ValueError(f"{key} 缺少或错排 {title}")
        explanations.append(body[len(label):])
    return Comparison(key, question, bridge, sources, *explanations)


class Conditions:
    def __init__(self, refs, entries, cards):
        manifest = json.loads((refs.parent / "provenance.json").read_text(encoding="utf-8"))
        files = {v: info["filename"] for v, info in enumerate(manifest["sources"], 5)}
        self.cases = {}
        self.reverse = defaultdict(list)
        for n in dict.fromkeys(c.paper for c in cards.values()):
            path = refs / "conditions" / f"{n:03}.md"
            title, *parts = re.split(r"(?=^## )", path.read_text(encoding="utf-8"), flags=re.M)
            if not title.startswith(f"# 从《{entries[n]['题名']}》回到具体条件\n"):
                raise ValueError(f"对照文件题名不符 {n:03}")
            for part in parts:
                case = parse_comparison(part, entries, files, cards)
                key = case.key
                if key in self.cases or key not in cards or cards[key].paper != n:
                    raise ValueError(f"条件对照重复或主文错位 {key}")
                self.cases[key] = case
                for number in dict.fromkeys(p.number for p in case.passages):
                    self.reverse[number].append(key)
        # 同一定位可能进入多组对照。完整题句、方法名和书内定位均可反查。
        self.exact = defaultdict(list)
        for key, case in self.cases.items():
            card = cards[key]
            for word in (key, case.question, card.title, card.term, *(p.term for p in case.passages)):
                token = normalize(word)
                if key not in self.exact[token]:
                    self.exact[token].append(key)
        self.cues = {}
        with (refs / "cues.tsv").open(encoding="utf-8", newline="") as f:
            rows = csv.DictReader(f, delimiter="\t")
            for row in rows:
                key = row["方法"]
                if None in row or not row["检索线索"] or key in self.cues:
                    raise ValueError(f"检索线索错误或重复 {key}")
                # “每周+新增”要求两个词都在问题中出现，不能仅凭“每周”认定进度问题。
                words = [tuple(map(normalize, x.split("+"))) for x in row["检索线索"].split("、")]
                if len(set(words)) != len(words) or not all(all(w) for w in words):
                    raise ValueError(f"检索线索为空或重复 {key}")
                self.cues[key] = words
        if list(self.cases) != list(cards) or list(self.cues) != list(cards):
            raise ValueError("主文、对照和检索线索的编号必须齐全且顺序一致")

        self.signals = defaultdict(list)
        with (refs / "signals.tsv").open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                key = row["方法"]
                if (None in row or not row["同时出现的线索组"] or not row["要分清的条件"]
                        or key not in self.cases):
                    raise ValueError(f"条件检索配置错误 {key}")
                groups = tuple(tuple(map(normalize, g.split("、")))
                               for g in row["同时出现的线索组"].split("+"))
                if (len(groups) < 2 or any(not all(g) or len(g) != len(set(g)) for g in groups)
                        or any(groups == prior for prior, _ in self.signals[key])):
                    raise ValueError(f"{key} 条件组为空或重复")
                self.signals[key].append((groups, row["要分清的条件"]))
        if self.cases.keys() != self.signals.keys():
            raise ValueError("有方法缺少条件检索配置")

    @staticmethod
    def _parts(groups, value):
        # 每一组至少有一处独立证据。「代表」自己不能同时满足代表人和代表权限。
        hits = []
        for group in groups:
            options = []
            for term in group:
                if term in value:
                    options.extend((m.start(), m.end()) for m in re.finditer(re.escape(term), value))
            if not options:
                return False
            hits.append(sorted(options, key=lambda span: span[0]-span[1]))

        def select(i, used):
            if i == len(hits):
                return True
            for lo, hi in hits[i]:
                if all(hi <= a or lo >= b for a, b in used) and select(i+1, used+[(lo, hi)]):
                    return True
            return False

        return select(0, [])

    def signals_for(self, query):
        value = normalize(query)
        detected = {}
        for key, families in self.signals.items():
            for groups, question in families:
                if self._parts(groups, value):
                    detected[key] = max(detected.get(key, (0, "")), (len(groups), question))
        # 比较两件事的先后，先照顾时限，同时核对哪项能改变其他问题。
        if re.search(r"先[^，。！？、,!?\n]{1,22}(?:还是|或是|或者)先", query):
            detected["矛5"] = (2, "哪件事错过时段就做不了？要证明哪一项制约其他问题，还差什么对照？")
        # 同一问题给出了处理速度、可用时间和总量。这里只选择读段，不猜单位或代算。
        # “每天一到饭点就去一次”不含工期。数量要带单位，还要有余量或期限等线索。
        number = r"(?:[0-9]+|[零一二两三四五六七八九十百千万]+)"
        amounts = re.findall(number + r"(?:余|多|来)?(?:个|件|页|人|份|台|次|项|单|封|条|组|本|箱|张|节|个?小时|分钟|天|日|晚|周|月|年|班|批|套|家|例|道|题|吨|米|行|段|块|笔|分|字|篇|万|袋|包)", value)
        if (re.search(r"每(?:个)?(?:天|日|周|星期|月|小时|分钟|晚|班|工作日)|一天能|一周能", value)
                and len(amounts) >= 2
                and re.search(r"按时|完工|交齐|交完|交付|交差|交货|准时|做完|清完|清空|清零|赶|来得及|来不及|够不够|还剩|剩下|还有|只剩|期限|多久|限时|到期|截止", value)):
            detected["持3"] = (3, "拿净完成量对照剩余时间。中途还会新增、退回或需要交接吗？")
        return detected

    def match(self, query, signals=None):
        value = normalize(query)
        if not value:
            return []
        if signals is None:
            signals = self.signals_for(query)
        ranked = []
        for key, words in self.cues.items():
            hits = [w for w in words if all(part in value for part in w)]
            groups = signals.get(key, (0, ""))[0]
            if not hits and not groups:
                continue
            # 精确短语优先。比较多组线索时保留其他方向，不把命中当作事实判断。
            terms = {part for hit in hits for part in hit}
            width = sum(len(x) for x in terms if not any(x != y and x in y for y in terms))
            detail = max((sum(map(len, h)) for h in hits), default=0)
            score = ((value,) in hits, 3 * groups + min(width, 12), groups, detail)
            ranked.append((score, key))
        others = [key for _, key in sorted(ranked, key=lambda item: item[0], reverse=True)]
        return list(dict.fromkeys([*self.exact.get(value, []), *others]))
