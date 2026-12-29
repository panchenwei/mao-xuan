"""在离线环境中，从一句问题查到原段，再从原段反查条件。"""

import contextlib
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lookup
import verify
from conditions import Conditions, parse_comparison
from passages import Reader, excerpt


class ComparisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = lookup.Index()
        cls.r = cls.idx.reading
        cls.cond = cls.r.conditions
        cls.reader = Reader(cls.idx.entries, lambda v: lookup.offline_pages(v, lookup.ROOT / "sources"))

    def cli(self, *args, code=0):
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
            env.pop("MAO_XUAN_SOURCE_DIR", None)
            ret = subprocess.run([sys.executable, "-B", "-S", str(lookup.ROOT / "scripts/lookup.py"), *args],
                                 cwd=td, capture_output=True, text=True, encoding="utf-8", timeout=20, env=env)
        self.assertNotIn("Traceback", ret.stderr)
        self.assertEqual(ret.returncode, code, ret.stderr + ret.stdout)
        return ret.stderr if code == 2 else ret.stdout

    def test_all_questions_find_their_cards_and_originals(self):
        self.assertEqual(len(self.cli("--compare").splitlines()), 44)
        self.assertEqual(list(self.cond.cases), list(self.r.cards))
        for key, case in self.cond.cases.items():
            self.assertEqual(self.cond.match(case.question)[0], key)
            self.assertEqual(self.cond.match(self.r.cards[key].title)[0], key)
            self.assertGreaterEqual(len(set(p.number for p in case.passages)), 2)
            for p in case.passages:
                self.assertIn(key, self.cond.reverse[p.number])
                self.assertIn(key, self.cond.match(p.term))
                self.assertIn(p.term, self.reader(p.number, p.page, p.term))
            self.assertTrue(all((case.bridge, case.basis, case.action, case.change)))

    def test_every_entry_excerpt_stays_within_one_work(self):
        locations = [(c.paper, c.page, c.term) for c in self.r.cards.values()]
        for n, row in self.r.applications.items():
            self.assertTrue(row["改变判断的条件"].strip(), n)
            locations.append((n, int(row["PDF页"]), row["定位词"]))
        self.assertEqual(len(locations), 44 + 649)
        for n, page, term in locations:
            sample = self.reader(n, page, term)
            self.assertIn(term, sample, n)
            self.assertNotIn("草堂闲人整理", sample, n)
            self.assertNotIn("润之赤旗版", sample, n)

    def test_same_page_different_questions(self):
        answer = self.cli("--compare", "211", "--read")
        self.assertEqual(answer, self.cli("--compare", "《加快手工业的社会主义改造》", "--read"))
        for s in ("080 《必须学会做经济工作》", "统一领导，分散经营", "第二条", "合作社的规模",
                  "第四条", "撤点过多，群众不满意", "两处就在隔壁", "保留两处接待"):
            self.assertIn(s, answer)
        page = self.cli("--at", "5:1119")
        self.assertIn("--compare 战1", page)
        self.assertIn("合作社的规模 / 撤点过多", page)
        self.assertIn("对照 战1", self.cli("--compare", "撤点过多"))
        self.assertIn("第四条", self.cli("--trace", "211", "--read"))

    def test_which_relation_and_which_aspect_differ(self):
        main = self.cli("--compare", "主要矛盾")
        side = self.cli("--compare", "矛盾的主要方面")
        self.assertIn("对照 矛5", main)
        self.assertIn("主要”和“大量", main)
        self.assertIn("共同约束", main)
        self.assertIn("对照 矛6", side)
        self.assertIn("通常", side)
        self.assertIn("例外处理", side)
        self.assertIn("规定了当前的性质", side)
        first = self.cli("--trace", "主要方面", "--limit", "1")
        self.assertIn("419 反对折衷主义", first)
        self.assertNotIn("015 中国共产党", first)

    def test_cooperation_competition_and_three_actors(self):
        mutual = self.cli("--compare", "同一对立")
        self.assertIn("《论政策》", mutual)
        self.assertIn("统一性和独立性", mutual)
        third = self.cli("--compare", "三元对立", "--read")
        for text in ("现代检索词", "《论十大关系》", "国家拿多少", "国家和工人", "卷6（非官方汇编）",
                     "三元论", "丙只是传话", "预算", "两两"):
            self.assertIn(text, third)
        self.assertNotIn("对照 矛10", self.cli("--problem", "怎么认识 怎么分析 怎么做 三个方面"))

    def test_later_note_limits_a_claim_not_every_claim(self):
        out = self.cli("--compare", "044", "--read")
        for t in ("一九四〇年正文", "注十七", "这种观点只适合于一部分国家", "PDF 435", "PDF 452",
                  "PDF 191", "PDF 195", "拟加修改", "例证"):
            self.assertIn(t, out)
        self.assertIn("1958", self.cli("--trace", "新民主主义论"))
        same = self.cli("--compare", "305")
        self.assertIn("同日同源", same)
        self.assertIn("生产关系的所有制方面", same)
        self.assertIn("不能算两次", same)
        self.assertIn("1958", self.cli("--trace", "103"))

    def test_main_paper_only_gets_its_own_card(self):
        out = self.cli("--core", "持3", "--read")
        self.assertIn("强弱的程度悬殊太大", out)
        self.assertEqual(out.count("PDF 文字层节选"), 1)
        self.assertNotIn("每周通过验收八份", out)
        self.assertIn("--compare 持3 --read", out)

    def test_specific_vs_shared_scope(self):
        out = self.cli("--compare", "565", "--read")
        self.assertIn("未另作分段对照", out)
        self.assertIn("1921—1924", out)
        self.assertIn("不能据此擅改末年", out)
        self.assertNotIn("对照 实8", out)
        self.assertIn("同名目录项", self.cli("--compare", "党内通信"))
        out = self.cli("--trace", "295", "--read")
        self.assertIn("只给成品，不给材料", out)
        self.assertIn("吸收不了", out)
        self.assertIn("--trace 296", out)
        self.assertIn("--trace 297", out)
        self.assertIn("1/104 个子目", self.cli("--trace", "428", "--limit", "1"))

    def test_routing_everyday_questions(self):
        tests = [
            ("人们说投诉少了八成，热线却关了两条", {"实3", "调4"}),
            ("撤掉两个服务点，能省下不少人手，要照做吗", {"战1", "调2"}),
            ("同一个老师带的时候会，一回去就做不了", {"持7", "实7"}),
            ("议案都是组长点头，别人不知道也能代表大家吗", {"调5"}),
            ("以前节约时间，现在越催返工越多", {"矛7"}),
            ("三家分别签字，凑在一起共用同一笔钱", {"矛10"}),
            ("两次结果一样，上回没收到，这回收到却没时间", {"调1", "战5"}),
            ("别人能包所有工序，我们人少，只擅长复检", {"战8"}),
            ("题型见过会背，换题不会做，问题在哪", {"实2"}),
            ("同一场暴雨，两间仓库只有一间淹水", {"矛1", "矛11"}),
            ("去年取消考试之后报名人数增加了，其他学校也能照搬吗", {"调2", "矛2"}),
            ("数据与排名挂钩，能信上报的结果吗", {"调7"}),
            ("大家都说赞成，轮到夜班却没人到岗", {"持6"}),
            ("三张报表都转述同一个人的采访，算几份证据", {"实1"}),
            ("到底是先对灯还是先背词，换景后冷场就能证明是灯光的错吗", {"矛5"}),
            ("书里讲没有其他道路，注释后来改过吗", {"实8"}),
        ]
        for query, expected in tests:
            with self.subTest(question=query):
                self.assertTrue(expected.intersection(self.cond.match(query)[:2]), self.cond.match(query))

    def test_error_changes_when_condition_changes(self):
        for query, wanted in [
            ("好评率上升了，没交表的人算进去了吗", "调4"),
            ("好评率关系到绩效考核，上报时都不敢说不好", "调7"),
            ("同一周的投诉少了，撤掉了一个受理点", "实3"),
        ]:
            self.assertIn(wanted, self.cond.match(query)[:2])
        self.assertFalse(Conditions._parts((("同意",), ("不同意",)), "不同意"))
        self.assertTrue(Conditions._parts((("同意",), ("不同意",)), "之前同意今天不同意"))

    def test_example_numbers_do_not_masquerade_as_the_users_answer(self):
        ans = self.cli("--problem", "每天有80件可以发，三天后要发350件，能否按时交付")
        self.assertIn("持3", ans)
        self.assertIn("净完成量", ans)
        self.assertNotIn("十周后还欠二十份", ans)
        self.assertNotIn("五周即可清完", ans)
        case = self.cli("--compare", "持3", "--read")
        self.assertIn("以下为现代推演", case)
        self.assertIn("《愚公移山》", case)
        self.assertIn("假定它能补充", case)
        self.assertIn("十周后还欠二十份", case)
        self.assertIn("五周即可清完", case)

    def test_special_insert_and_repeated_anchor_are_rejected(self):
        page = "".join(lookup.offline_pages(3, lookup.ROOT / "sources")[598].split())
        term = "二十四年（一九二一年至一九四五年）"
        self.assertIn(term, page)
        with self.assertRaises(ValueError):
            self.reader(76, 599, term)
        with self.assertRaises(ValueError):
            self.reader(2, 23, "诉讼")
        with self.assertRaises(ValueError):
            self.reader(17, 196, "矛盾论")
        with self.assertRaises(ValueError):
            excerpt("某处与某处", "某处")

    def test_example_link_title_volume_and_question_are_checked(self):
        path = lookup.REFS / "conditions" / "013.md"
        src = re.split(r"(?=^## )", path.read_text(encoding="utf-8"), flags=re.M)[1]
        books = json.loads((lookup.ROOT / "provenance.json").read_text(encoding="utf-8"))["sources"]
        files = {v: book["filename"] for v, book in enumerate(books, 5)}
        for old, bad in (("#page=1119", "#page=1120"), ("PDF 115", "PDF 116"), ("卷5 PDF", "卷4 PDF"),
                         ("080《必须学会", "080《必须先学会"), ("**条件一变**", "**空白**"),
                         ("第一章第一节", "第一章第四节")):
            self.assertIn(old, src)
            with self.subTest(field=old), self.assertRaises(ValueError):
                parse_comparison(src.replace(old, bad, 1), self.idx.entries, files, self.r.cards)

    def test_wrong_term_fails_even_on_real_page(self):
        alt = lookup.Index()
        case = alt.reading.conditions.cases["战1"]
        bad = replace(case.passages[-1], term="合作社")
        alt.reading.conditions.cases["战1"] = replace(case, passages=(*case.passages[:-1], bad))
        with self.assertRaisesRegex(ValueError, "对照 战1 目录 211"):
            verify.check_sources(alt, lookup.ROOT / "sources")

    def test_edition_mismatch_and_bad_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "maozedong-xuanji-5-volumes.pdf"
            file.write_bytes(b"out of date")
            for flag, value in (("--compare", "战1"), ("--core", "矛5"), ("--trace", "211")):
                self.assertIn("SHA-256", self.cli(flag, value, "--read", "--source-dir", tmp, code=2))
        for args in [("--compare", "--read"), ("--core", "--read"), ("--compare", "700"),
                     ("--compare", "实99"), ("--compare", "-17"), ("--compare", " "),
                     ("--compare", "实2", "--find", "原题"), ("--compare", "矛3", "--entry", "33")]:
            self.cli(*args, code=2)
        self.assertIn("未命中", self.cli("--compare", "unmatched491329", code=1))

    def test_every_reverse_trace_names_its_source(self):
        # 跟踪应用表与新增段落的每个反向入口，包括只在补充段出现的标题。
        for k, numbers in self.r.related.items():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.r.trace(k, 654, self.idx.entry)
            actual = [int(n) for n in re.findall(r"^(\d{3}) ", buf.getvalue(), flags=re.M)]
            self.assertEqual(set(actual), numbers, k)
            self.assertEqual(len(actual), len(numbers), k)


if __name__ == "__main__":
    unittest.main()
