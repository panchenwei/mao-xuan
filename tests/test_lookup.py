"""从独立工作目录运行，覆盖无书查询、出处提示、边界和错误版本。"""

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

    def test_offline_topics(self):
        self.assertEqual(len(self.cli("--list").splitlines()), 64)
        self.assertIn("018 矛盾论", self.cli("--chapter", "08"))
        self.assertIn("017 实践论", self.cli("《实践论》", "--limit", "1"))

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


if __name__ == "__main__":
    unittest.main()
