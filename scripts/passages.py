"""按目录划分原书文字层。核验与读段使用同一套篇界。"""

import re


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
    if not matches:
        raise ValueError(f"目录 {n:03} 未定位到标题 {name}")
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
            # 合订本在《学习和时局》注 22 后插入另一份集体决议的残段。
            # 目录 090 的正式收录在第 688 页起，不能把这段借给 076。
            if i == 76 and p == 599 and base[i] == 5:
                boundary = "附录：关于若干历史问题的决议"
                if s.count(boundary) != 1:
                    raise ValueError("第 599 页决议残段的篇界不明")
                right = s.index(boundary)
            if left > right:
                raise ValueError(f"相邻篇目 {i:03}、{j:03} 标题次序异常")
            yield (i, p), s[left:right]


def check_location(bounded, pages, entries, number, page, term):
    """要求短语落在本篇且整张物理页中只有这一处，避免题名和转引抢先命中。"""
    word = "".join(term.split())
    volume = max(5, int(entries[number]["卷"]))
    return (bool(word) and word in bounded.get((number, page), "")
            and pages[volume][page].count(word) == 1)


def excerpt(body, term, margin=90):
    """出示实际文字，保留截断标志，不把同页相邻材料或页眉拼进引文。"""
    term = "".join(term.split())
    if not term or body.count(term) != 1:
        raise ValueError(f"定位词缺失或在本篇此页重复 · {term}")
    body = re.sub(r"^毛泽东选集（1-5卷）草堂闲人整理.{0,68}?1258页", "", body)
    body = re.sub(r"^毛泽东选集第[六七]卷润之赤旗版[0-9]{1,3}", "", body)
    start = body.index(term)
    end = start + len(term)
    # 优先取完整句。切掉上下文时用省略号标出，尽量不切掉紧靠原句的限定语。
    lo, hi = max(0, start - margin), min(len(body), end + margin)
    stops = "。！？"
    left = next((n + 1 for n in range(lo, max(lo, start - 18)) if body[n] in stops), lo)
    right = next((n + 1 for n in range(hi - 1, end + 18, -1) if body[n] in stops), hi)
    if right < len(body) and body[right] in "”’" and body[right - 1] in stops:
        right += 1
    return ("…" if left else "") + body[left:right] + ("…" if right < len(body) else "")


class Reader:
    """按需核对应文件，仅解析目标所在的 PDF。"""

    def __init__(self, entries, get_pages):
        self.entries = entries
        self.get_pages = get_pages
        self.books = {}

    def __call__(self, number, page, term):
        vol = max(5, int(self.entries[number]["卷"]))
        if vol not in self.books:
            pages = {vol: {p: "".join(s.split())
                           for p, s in enumerate(self.get_pages(vol), 1)}}
            entries = {n: r for n, r in self.entries.items() if max(5, int(r["卷"])) == vol}
            self.books[vol] = (pages, dict(entry_pages(entries, pages)))
        pages, bounded = self.books[vol]
        if not check_location(bounded, pages, self.entries, number, page, term):
            raise ValueError(f"目录 {number:03} PDF {page} 没有唯一的篇内定位 · {term}")
        return excerpt(bounded[number, page], term)
