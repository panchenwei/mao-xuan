"""从读者看到的十二道练习重跑入口，另验题意变化和 PDF 跳转。"""

import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lookup
import verify
from conditions import book_title


class FieldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = lookup.Index()
        cls.book = cls.index.reading.conditions
        cls.doc = (lookup.REFS / "field-test.md").read_text(encoding="utf-8")
        cls.items = re.split(r"(?=^## \d{2}　)", cls.doc.partition("## 检索实测")[0], flags=re.M)[1:]
        cls.table = re.findall(r"^\| (\d\d) \| ([^| ]+) \| ([^| ]+) \| ([^| ]+) \|$", cls.doc, flags=re.M)
        cls.files = json.loads((lookup.ROOT / "provenance.json").read_text(encoding="utf-8"))["sources"]

    def first(self, question):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertTrue(self.index.problem(question, 3))
        out = buf.getvalue()
        hits = re.findall(r"^对照 (\S+) ", out, re.M)
        self.assertTrue(hits, out)
        return hits[0]

    def test_exercise_scores_are_reproducible(self):
        self.assertEqual(len(self.items), 12)
        self.assertEqual(len(self.table), 12)
        initial = current = 0
        for i, (text, row) in enumerate(zip(self.items, self.table), 1):
            n, candidates, old, now = row
            with self.subTest(item=n):
                self.assertEqual(n, f"{i:02}")
                self.assertTrue(text.startswith("## " + n + "　"))
                wanted = candidates.split("、")
                self.assertTrue(set(wanted) <= self.book.cases.keys())
                initial += old in wanted
                q, = re.findall(r"^> (.+)$", text, re.M)
                self.assertEqual(self.first(q), now)
                current += now in wanted
                # 加入补充事实后，可能换方法，也可能只改该方法中的一个判断。
                self.assertEqual(re.findall(r"^\*\*(.+?)\*\*　", text, re.M),
                                 ["先答", "补充", "改判", "对读"])
                change, = re.findall(r"^\*\*补充\*\*　(.+)$", text, re.M)
                self.assertEqual(self.first(q + change), "战3" if i == 11 else now)
        self.assertEqual((initial, current), (4, 11))
        self.assertIn(f"{initial}/12", self.doc)
        self.assertIn(f"{current}/12", self.doc)

    def test_exercise_locations_refer_to_real_passages(self):
        reading = self.index.reading
        known = {(c.paper, c.page) for c in reading.cards.values()}
        known.update((p.number, p.page) for c in self.book.cases.values() for p in c.passages)
        targets = {}
        for n, p in known:
            v = int(self.index.entries[n]["卷"])
            edition = "非官方汇编" if v > 5 else ""
            label = f"{book_title(self.index.entries, n)}卷{'一二三四五六七'[v-1]}{edition} {p} 页"
            filename = self.files[lookup.SOURCES[v]]["filename"]
            targets[label] = f"../sources/{filename}#page={p}"
        for item in self.items:
            with self.subTest(title=item.splitlines()[0]):
                links = re.findall(r"\[(.*?)\]\((\.\./sources/[^)\s]+)\)", item)
                self.assertGreaterEqual(len(links), 2)
                for label, url in links:
                    self.assertEqual(targets.get(label), url)

    def test_quantities_and_incidental_words_are_not_decisive(self):
        for word, question in [
            ("矛10", "三个人说的消息都来自同一场采访"),
            ("矛10", "每天都能做十页，但有三页还得重做，能答应月底交齐吗"),
            ("持3", "每天一回家就唱一次歌，明天还要继续吗"),
            ("战4", "昨天大家都答应明天给回复"),
            ("实6", "昨天我赶过去，他们已经吃过了"),
        ]:
            with self.subTest(question=question):
                self.assertNotIn(word, self.book.match(question))
        self.assertEqual(self.first("三个部门分别签了字，却要共用同一笔预算"), "矛10")
        self.assertEqual(self.first("定好了交班的人，可只有原来的人有权限"), "战3")

    def test_fallback_points_to_questions_and_worked_examples(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertFalse(self.index.problem("unmatched-input-2457", 1))
        for expected in ("--compare", "references/conditions.md", "references/field-test.md"):
            self.assertIn(expected, buf.getvalue())

    def test_link_checker_catches_wrong_heading_and_out_of_range_page(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            sources = root / "sources"
            sources.mkdir()
            last = self.files[-1]["filename"]
            (sources / last).touch()
            (root / "provenance.json").write_text(json.dumps({"sources": self.files}), encoding="utf-8")
            path = root / "example.md"
            with patch.object(lookup, "ROOT", root):
                for target in ("#没有这个标题", f"sources/{last}#page=482", f"sources/{last}#page=0"):
                    path.write_text(f"## 标题\n\n[例]({target})\n", encoding="utf-8")
                    with self.assertRaises(ValueError):
                        verify.check_links()
                path.write_text(f"## 矛1 举例？\n\n[例](#矛1-举例) [页](sources/{last}#page=481)",
                                encoding="utf-8")
                self.assertEqual(verify.check_links(), 2)


if __name__ == "__main__":
    unittest.main()
