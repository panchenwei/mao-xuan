#!/usr/bin/env python3
"""维护用。从已登记的三本 PDF 生成离线逐页检索数据。原件保持原样。"""

import gzip
import json
import sys

sys.dont_write_bytecode = True
import lookup


def main():
    manifest_path = lookup.ROOT / "provenance.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = {}
    for volume in (5, 6, 7):
        path = lookup.pdf_source(volume, lookup.ROOT / "sources")
        total = lookup.VOLUMES[volume][1]
        pages = lookup.extract_pages(path, range(1, total + 1))
        edition[path.name] = {
            "sha256": lookup.digest(path),
            "pages": [pages[n] for n in range(1, total + 1)],
        }
    output = lookup.REFS / "page-text.json.gz"
    content = json.dumps(edition, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with output.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as fp:
            fp.write(content)
    manifest["offline_page_index"] = {"filename": output.name, "sha256": lookup.digest(output)}
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"已生成 {sum(len(book['pages']) for book in edition.values())} 页的离线检索数据。")


if __name__ == "__main__":
    main()
