"""从独立工作目录运行，覆盖随包查读、出处提示、边界和错误版本。"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "lookup.py"


class LookupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.here = Path(self.tmp.name)

    def cli(self, *args, code=0, use_env=False):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        env.pop("MAO_XUAN_SOURCE_DIR", None)
        if use_env:
            env["MAO_XUAN_SOURCE_DIR"] = str(self.here)
        res = subprocess.run(
            [sys.executable, "-S", str(TOOL), *args],
            cwd=self.here,
            capture_output=True,
            encoding="utf-8",
            env=env,
            timeout=15,
            check=False,
        )
        self.assertEqual(res.returncode, code, res.stderr + res.stdout)
        self.assertNotIn("Traceback", res.stderr)
        return res.stdout if code in (0, 1) else res.stderr

    def test_workflow_offline_and_sections(self):
        source = (ROOT / "references" / "workflow.md").read_text(encoding="utf-8").strip()
        self.assertEqual(self.cli("--workflow").strip(), source)
        body = source.partition("\n---\n")[0]
        sections = [self.cli("--workflow", str(i)).strip() for i in range(1, 8)]
        self.assertEqual(" ".join(sections).split(), body[body.index("## 1") :].split())
        for i, name in enumerate(("怎么分析", "怎么认识", "做什么", "怎么做"), 2):
            with self.subTest(step=name):
                self.assertEqual(self.cli("--workflow", name).strip(), sections[i])
        self.assertEqual(self.cli("--workflow", "４").strip(), sections[3])

    def test_workflow_problem_routes(self):
        result = self.cli("--problem", "怎么分析 怎么认识 做什么 怎么做")
        for key in ("08", "07", "06", "04"):
            self.assertEqual(result.count("专题" + key + " "), 1)
        self.assertIn("专题03 ", self.cli("--problem", "先查什么"))
        self.assertIn("专题51 ", self.cli("--problem", "反馈回来，结果不符"))
        self.assertIn("专题28 ", self.cli("--problem", "什么时候停"))
        self.assertIn("references/workflow.md", self.cli("怎么认识"))
        self.assertIn("references/practice-case.md", self.cli("独立选法"))

    def test_workflow_invalid_and_conflicting(self):
        for args in [("0",), ("8",), ("",), ("../",), ("--read",),
                     ("--chapter", "7"), ("4", "--problem", "怎么认识")]:
            with self.subTest(args=args):
                self.cli("--workflow", *args, code=2)

    def test_offline_topics(self):
        self.assertEqual(len(self.cli("--list").splitlines()), 64)
        self.assertIn("018 矛盾论", self.cli("--chapter", "08"))
        self.assertIn("017 实践论", self.cli("《实践论》", "--limit", "1"))

    def test_responsibility_and_outcome(self):
        result = self.cli("--problem", "两次都是他先签通知，后来上报的投诉少了，谁负责")
        for topic in ("05", "30", "44"):
            self.assertEqual(result.count("专题" + topic + " "), 1)
        self.assertIn("专题30", self.cli("负责", "--limit", "1"))
        self.assertIn("专题44", self.cli("投诉", "--limit", "1"))

    def test_new_permission_and_old_dispute(self):
        result = self.cli("--problem", "每次都要善后，上次签名了，今天却不同意，明天就要开场")
        for topic in ("05", "06", "21", "45"):
            self.assertIn("专题" + topic, result)
        self.assertIn("签名、不同意", result)
        self.assertNotIn("签名、同意", result)
        self.assertIn("未同意", self.cli("--problem", "表示未同意"))
        self.assertIn("专题21", self.cli("消气"))

    def test_problem_limits_and_fallback(self):
        short = self.cli("--problem", "签名 退出 负责 投诉", "--limit", "2")
        self.assertEqual(sum(x.startswith("专题") for x in short.splitlines()), 2)
        self.assertIn("044 新民主主义论", self.cli("--problem", "《新民主主义论》"))
        self.assertIn("未命中", self.cli("--problem", "unmatched-input-2457", code=1))
        self.cli("--problem", " 。", code=2)
        self.cli("--problem", "谁负责", "--chapter", "05", code=2)

    def test_lookup_keeps_multiple_guide_sections(self):
        result = self.cli("争执", "--limit", "30")
        self.assertIn("专题40", result)
        # “争执”在同一节出现两次，按节归并。“损失”在不同节出现，分别保留。
        self.assertEqual(result.count("references/review.md"), 1)
        multiple = self.cli("损失", "--limit", "100")
        self.assertIn("先校正证据 · references/review.md", multiple)
        self.assertIn("对照两次经过 · references/review.md", multiple)

    def test_ability_to_disprove(self):
        result = self.cli("--problem", "听说读完了，也背过，但换题不会用，怎么验证")
        for topic in ("07", "49", "52", "60"):
            self.assertIn("专题" + topic, result)

    def test_shared_titles_have_dates(self):
        result = self.cli("党内通信", "--limit", "4")
        for number in ("358", "359", "360", "362"):
            self.assertIn(number + " 党内通信（一九五九年", result)

    def test_search_crosses_guides(self):
        result = self.cli("完成率")
        self.assertIn("专题44", result)
        self.assertIn("patterns.md", result)
        self.assertIn("专题08", self.cli("矛盾的主要方面"))

    def test_method_sets(self):
        for pair, title, term in (
            ("12:5", "党委会的工作方法", "弹钢琴"),
            ("60:23", "工作方法六十条", "规章制度"),
            ("16：2", "工作方法十六条", "留有余地"),
        ):
            with self.subTest(pair=pair):
                result = self.cli("--method", pair)
                self.assertIn(title, result)
                self.assertIn(term, result)
        self.assertIn("第9条", self.cli("三本账"))
        self.assertIn("第9条", self.cli("三本帐"))

    def test_edition_caution(self):
        for args in (("--entry", "653"), ("--at", "7:475"), ("你们怎么办，只有天知道",)):
            with self.subTest(args=args):
                result = self.cli(*args)
                for word in ("非官方汇编", "第二部分", "479", "480", "叶剑英"):
                    self.assertIn(word, result)

    def test_collective_fragment(self):
        result = self.cli("--at", "3:600")
        self.assertIn("090 附录", result)
        self.assertNotIn("076 学习和时局", result)
        for page, adjacent in (("3:599", "076 学习和时局"), ("3:618", "077 为人民服务")):
            boundary = self.cli("--at", page)
            self.assertIn(adjacent, boundary)
            self.assertIn("090 附录", boundary)

    def test_page_edges(self):
        for arg, old, new in (
            ("1:57", "004 ", "005 "),
            ("5:1019", "193 ", "194 "),
            ("6:203", "325 ", "326 "),
            ("7:208", "589 ", "590 "),
        ):
            with self.subTest(page=arg):
                result = self.cli("--at", arg)
                self.assertNotIn(old, result)
                self.assertIn(new, result)
        self.assertIn("分期扉页", self.cli("--at", "7:35"))
        self.assertIn("卷首", self.cli("--at", "1:1"))
        self.assertIn("卷首", self.cli("--at", "6:8"))

    def test_subitem_and_parent(self):
        self.assertIn("所属总目 428", self.cli("--entry", "504"))
        result = self.cli("--at", "7:68")
        self.assertIn("428 关于", result)
        self.assertIn("504 要认真总结经验", result)

    def test_ocr_correspondence(self):
        self.assertIn("缺页", self.cli("--ocr", "4:29"))
        self.assertIn("图中文字", self.cli("--ocr", "4:244"))
        self.assertIn("候选页 688", self.cli("--ocr", "3:172"))
        self.assertIn("951/952", self.cli("--ocr", "4:389"))
        self.assertIn("949/950", self.cli("--ocr", "4:395"))

    def test_missing_and_wrong_edition(self):
        result = self.cli("--at", "7:475", "--read", "--source-dir", str(self.here), code=2)
        self.assertIn("未找到本地文件", result)
        (self.here / "maozedong-xuanji-vol-7-unofficial.pdf").write_bytes(b"wrong edition")
        result = self.cli("--at", "7:475", "--find", "天知道", use_env=True, code=2)
        self.assertIn("SHA-256", result)
        other = self.here / "empty"
        other.mkdir()
        result = self.cli(
            "--at", "7:475", "--read", "--source-dir", str(other), use_env=True, code=2
        )
        self.assertIn("未找到本地文件", result)

    def test_bad_inputs(self):
        for args in (
            ("--entry", "655"),
            ("--at", "2:1"),
            ("--chapter", "0"),
            ("--ocr", "5:1"),
            ("--at", "6:526"),
            ("--method", "12:13"),
            ("--method", "16:x"),
            ("--at", "7:1", "--find", ""),
            ("--entry", "15", "--read"),
            ("实践论", "--limit", "0"),
            ("--entry", "3", "--chapter", "8"),
        ):
            with self.subTest(args=args):
                self.cli(*args, code=2)
        self.assertIn("未命中", self.cli("unlisted-query-9481", code=1))

    def test_five_problems_and_reading_choices(self):
        for query, key, paper, n in (
            ("想得多做的少，主观臆断", "实4", "实践论", "393"),
            ("一团乱麻抓不住重点", "矛5", "矛盾论", "015"),
            ("急于求成，看不到希望想放弃", "持4", "论持久战", "100"),
            ("急于求成", "持3", "论持久战", "510"),
            ("照搬经验不看实际情况", "调2", "反对本本主义", "060"),
            ("竞争中处于弱势，以弱胜强", "战8", "中国革命战争的战略问题", "104"),
        ):
            with self.subTest(query=query):
                route = self.cli("--problem", query)
                self.assertIn(key, route)
                self.assertIn("《" + paper + "》", route)
                self.assertIn("--trace " + n, route)
                self.assertIn("--core " + key, self.cli("--trace", n))

    def test_core_by_name_number_and_key(self):
        text = self.cli("--core", "《矛盾论》")
        self.assertEqual(text, self.cli("--core", "018"))
        self.assertEqual(text.count("原文脉络"), 11)
        self.assertEqual(text.count("现代用法"), 11)
        self.assertIn("--trace 矛10", self.cli("--core", "矛１０"))
        self.assertIn("PDF 193", self.cli("--core", "实4"))
        self.assertEqual(self.cli("--core").count("项对读"), 44)

    def test_three_relationships_and_false_attribution(self):
        out = self.cli("--problem", "同一对立、三元对立、内因外因")
        for k in ("矛9 ", "矛10 ", "矛1 ", "矛11 ", "references/relations.md", "非官方汇编"):
            self.assertIn(k, out)
        self.assertIn("现代检索词", self.cli("--core", "三元对立"))
        self.assertIn("三元论", self.cli("--trace", "413"))
        self.assertIn("卷6 PDF 491", self.cli("--text", "三元论"))
        self.assertIn("未命中", self.cli("--text", "三元对立", code=1))
        self.assertIn("212 论十大关系", self.cli("--trace", "三元对立", "--limit", "1"))

    def test_trace_back_to_book_and_other_conditions(self):
        result = self.cli("--trace", "212")
        self.assertEqual(result, self.cli("--trace", "《论十大关系》"))
        self.assertIn("--core 矛10", result)
        self.assertIn("--at 5:1126 --find 国家和工人", result)
        page = self.cli("--at", "5:1126", "--find", "国家和工人")
        self.assertIn("--trace 212", page)
        self.assertIn("国家和工人", page)
        related = self.cli("--trace", "矛10")
        for number in ("052", "212", "219", "413"):
            self.assertEqual(sum(l.startswith(number + " ") for l in related.splitlines()), 1)
        self.assertIn("所属总目 428", self.cli("--trace", "504"))
        self.assertIn("校读", self.cli("--trace", "653"))
        same = self.cli("--trace", "党内通信")
        self.assertNotIn("今日核查", same)
        for num in ("358", "359", "360", "362"):
            self.assertIn(num + " 党内通信", same)

    def test_bundled_sources_outside_working_directory(self):
        (self.here / "maozedong-xuanji-5-volumes.pdf").write_bytes(b"unrelated")
        source_list = self.cli("--sources")
        self.assertEqual(source_list.count("SHA-256 已核"), 7)
        for file in (ROOT / "sources").iterdir():
            if file.suffix in (".md", ".pdf"):
                self.assertIn(str(file), source_list)
        self.assertIn("原书缺页", self.cli("--ocr", "4:29", "--read"))
        self.assertIn("出版委员会", self.cli("--ocr", "1:8", "--find", "出版委员会"))
        self.assertIn("复杂过程", self.cli("--text", "两个以上矛盾 的复杂过程"))
        self.assertIn("天知道", self.cli("--at", "7:475", "--read"))
        self.assertIn("0 处", self.cli("--at", "7:475", "--find", "absent_0_24", code=1))

    def test_remapping_when_measure_changes(self):
        hit = self.cli("--problem", "评分表 好评率 匿名反馈 排名")
        self.assertIn("专题44 ", hit)
        self.assertIn("分母", hit)
        self.assertIn("矛11", self.cli("--trace", "354"))

    def test_wrong_supplementary_copy_and_override(self):
        (self.here / "毛泽东选集_第一卷.md").write_text("wrong", encoding="utf-8")
        self.assertIn("SHA-256", self.cli("--ocr", "1:8", "--read", use_env=True, code=2))
        correct = self.cli("--ocr", "1:8", "--read", "--source-dir", str(ROOT / "sources"),
                           use_env=True)
        self.assertIn("出版委员会", correct)
        self.assertIn("未找到本地文件", self.cli("--sources", "--source-dir", str(self.here), code=2))

    def test_reject_invalid_anchors(self):
        for args in (("--trace", "0"), ("--trace", "655"), ("--trace", "-17"),
                     ("--core", "矛-1"), ("--core", "../018"), ("--core", "矛12"),
                     ("--core", "-17"), ("--core", "212"), ("--core", ""),
                     ("--sources", "--read"), ("--text", "　"), ("--text", "实", "--limit", "0"),
                     ("--sources", "--source-dir", "   "), ("--trace", "212", "--at", "5:1126")):
            with self.subTest(args=args):
                self.cli(*args, code=2)


if __name__ == "__main__":
    unittest.main()
