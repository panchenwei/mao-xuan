"""更换一个条件，验证跨度、索引、原件和双向引用能否发现错误。"""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lookup
import verify
from reading import Reading


class IntegrityTest(unittest.TestCase):
    def setUp(self):
        self.idx = lookup.Index()
        self.assertEqual(len(self.idx.reading.cards), 44)

    def test_application_map_covers_every_non_core_entry(self):
        r = self.idx.reading
        main = {c.paper for c in r.cards.values()}
        self.assertEqual(main, {7, 13, 17, 18, 27})
        self.assertEqual(set(r.applications), set(self.idx.entries) - main)
        for k, used in r.uses.items():
            self.assertTrue(used)
            self.assertEqual(used, [i for i, row in r.applications.items()
                                    if k in row["主文方法"].split("+")])

    def test_detect_duplicate_unknown_and_mislinked_entries(self):
        rows = lookup.table("applications")
        for change in (rows + [rows[0]], [dict(rows[0], 主文方法="战99")] + rows[1:]):
            with self.assertRaises(ValueError):
                Reading(lookup.REFS, self.idx.entries, change, self.idx.reading.paths)
        self.idx.reading.paths[0]["条件对读"] = "212"
        with self.assertRaisesRegex(ValueError, "212"):
            verify.check_reading(self.idx)

    def test_wrong_shared_page_must_fail_even_if_term_is_present(self):
        # 第 196 页含《实践论》尾部与《矛盾论》标题。相邻两篇不可借用正文。
        entries = {
            1: dict(目录号="001", 题名="第一题", 总目号="—", 起页="1", 止页="1", 卷="1"),
            2: dict(目录号="002", 题名="第二题", 总目号="—", 起页="1", 止页="1", 卷="1"),
        }
        page = {5: {1: "上篇注第一题甲文第二题乙文"}}
        self.assertEqual(dict(verify.entry_pages(entries, page)), {(1, 1): "甲文", (2, 1): "乙文"})
        starts = {int(r["起页"]): i for i, r in self.idx.entries.items() if int(r["卷"]) == 1}
        i = next(i for i, r in self.idx.reading.applications.items()
                 if i < 17 and int(self.idx.entries[i]["止页"]) in starts
                 and i < starts[int(self.idx.entries[i]["止页"])])
        p = int(self.idx.entries[i]["止页"])
        title = self.idx.entries[starts[p]]["题名"]
        self.assertIn(title, "".join(lookup.offline_pages(1)[p-1].split()))
        self.idx.reading.applications[i].update(PDF页=str(p), 定位词=title)
        with self.assertRaisesRegex(ValueError, "目录 " + f"{i:03}"):
            verify.check_sources(self.idx, lookup.ROOT / "sources")

    def test_changed_offline_index_fails_before_reading(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "page-text.json.gz").write_bytes(b"corrupt")
            lookup.page_index.cache_clear()
            with patch.object(lookup, "REFS", Path(td)):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    lookup.page_index()
            lookup.page_index.cache_clear()
        self.assertEqual(sum(len(b["pages"]) for b in lookup.page_index().values()), 2264)

    def test_package_verifies_without_external_data(self):
        with contextlib.redirect_stdout(io.StringIO()):
            verify.check_reading(self.idx)
            verify.check_sources(self.idx, lookup.ROOT / "sources")


if __name__ == "__main__":
    unittest.main()
