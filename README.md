# mao-xuan · 毛选研读与实践

**[下载完整技能和七卷原始资料](https://github.com/panchenwei/mao-xuan/archive/refs/heads/main.zip)**　·　[五篇主文](references/main-texts.md)　·　[条件对照](references/conditions.md)　·　[完整流程](references/workflow.md)　·　[按卷打开原书](references/editions.md)

一次下载即可离线查读。`sources/` 内有第一至五卷合订本、第六卷和第七卷三份 PDF，另有前四卷的四份 Markdown 文字版。**第六、七卷为润之赤旗编的非官方汇编。** 解压后可以直接看书，也可以用 Codex 从一个问题查到原段，比较在不同条件下该怎么做。

## 安装与使用

下载 ZIP 后，把解压出的 `mao-xuan-main` 改名为 `mao-xuan`。把包含 `SKILL.md`、`references/` 和 `sources/` 的整层文件夹放进 `~/.codex/skills/`。若用 Git 安装到空目录，执行下面一条命令即可。

```sh
git clone https://github.com/panchenwei/mao-xuan.git "$HOME/.codex/skills/mao-xuan"
```

新开一次 Codex 会话，输入 `$mao-xuan` 加问题。例如下面三种问法。

- `$mao-xuan 先按五篇主文分析这件事。告诉我怎么认识、现在做什么、第一步怎么做，出现什么情况需要改判。`
- `$mao-xuan 甲乙丙各有承诺，两两都能谈成，放在一起却冲突。用对立统一、三元对立和内因外因分析，给出原文页码。`
- `$mao-xuan 上次的办法执行了，结果和预期不同。请找最先出错的一步，保留仍成立的判断，改下一步。`

## 先试一道题

**两个领取点合并后，领到书的人平均等候从 20 分钟降到 8 分钟，别的校区也该合并吗？** 还缺两件事。原来 100 人都领到了，现在只记录到 60 人，其余 40 人去了哪里？假如真正节省时间的是两个窗口统一排班，两处是否仍可分别接待？

[看完整推演](references/conditions.md#一份数字能证明什么)会回到《湖南农民运动考察报告》的湘乡收件记录、《必须学会做经济工作》的统一领导和分散经营、《加快手工业的社会主义改造》同一页里谈规模和撤点的两条。再把一个条件换掉，看看哪些建议跟着改。[另一个例子](references/conditions.md#两种办法看似相反时)用 6 个工时说明集中力量和保留配合的关系。再看[十次冷场有八次在换景后，灯光就一定是主因吗](references/conditions.md#出现得最多就该归因于它吗)。

**不知道这件事该读哪一篇，可以先看[怎样从反差选原段](references/conditions.md#从日常说法找到要比较的条件)。** [十二道练习](references/field-test.md)每题先答，再补一个事实，逐项改判。比如排好班却只有一个人能进小区，重排一次能不能让饭送到？文末保留检索误判和复测结果。

## 从哪里读

| 遇到的困难 | 主文 | 用原文追问 |
|---|---|---|
| 想得多做得少，主观臆断 | [《实践论》](references/core/017.md) | 两种解释对下一次行动分别预期什么？ |
| 一团乱麻，抓不住重点 | [《矛盾论》](references/core/018.md) | 这个阶段，哪一对关系改变会带动其他关系？ |
| 急于求成，看不到希望 | [《论持久战》](references/core/027.md) | 行动能否缩小差距，条件改善前撑得住吗？ |
| 照搬经验，忽略实际 | [《反对本本主义》](references/core/007.md) | 原来有效的办法靠什么，今天还具备吗？ |
| 竞争处于弱势 | [《中国革命战争的战略问题》](references/core/013.md) | 哪个局部能做好又能改变整体，成败各有何后路？ |

[用同一件事走完五篇](references/five-in-use.md)演示一支两人团队是否该接一笔订单。把授权、工时或验收条件换掉，结论会分别变成试做、缩小范围或退出。[两次实践示范](references/practice-case.md)演示收到新结果以后怎样改判断。

**怎么分析**要解释哪项差异通过哪一步产生。**怎么认识**要把通常情况和例外放进同一判断，说明条件和反证。**怎么做**先比较选项决定做什么，再写出由谁、何时、怎样开始和验收。最后检查预期、实际变化和谁付出了代价。

[三种关系](references/relations.md)分别讲同一性与斗争性、三方关系、内因与外因。“三元对立”是这里便于查找的现代说法。原例取自《论十大关系》第四节。第六卷非官方汇编谈的“三元论”另有所指。

## 离线查原文

在解压后的根目录运行，Python 3.9 或以上即可。普通检索、读页和校验只用标准库。没有 Python 也可从[版本与原件](references/editions.md)、[专题目录](references/index.md)、[方法对照表](references/applications.tsv)按篇名、卷号、物理页翻书。

```sh
python3 scripts/lookup.py --sources
python3 scripts/lookup.py --problem '三元对立 内因外因'
python3 scripts/lookup.py --core 矛10
python3 scripts/lookup.py --trace 矛10
python3 scripts/lookup.py --trace 212
python3 scripts/lookup.py --at 5:1126 --find 国家和工人
python3 scripts/lookup.py --text 两个以上矛盾的复杂过程
```

这组命令先核七份原件，再从问题找到主文的方法，查它在其他篇目下的用法。从目录号 212 又能回到《矛盾论》。也可用完整篇名查，如 `--trace 论十大关系`。同名篇目按题署和目录号区分。最后两条分别在第五卷合订本物理页 1126 和全部七卷的 PDF 文字层查词。看到短语后仍要读上下文、题注和后记。原句及排版请核 PDF 页图。

| 想查什么 | 在 `python3 scripts/lookup.py` 后面加 |
|---|---|
| 完整流程、其中一环 | `--workflow`、`--workflow 怎么认识` |
| [44 个判断问题](references/conditions.md#按问题找原段)及具体篇目的原段 | `--compare`、`--compare 战1 --read`、`--compare 主要方面 --read` |
| 同篇的不同条件、不同时间的正文和注释 | `--trace 211 --read`、`--compare 044 --read` |
| 44 个方法、某篇的全部方法 | `--core`、`--core 实践论` |
| 某一方法的全部应用、某个目录项 | `--trace 实4 --limit 649`、`--entry 653` |
| 专题、篇名、原条号 | `--chapter 08`、`'主要矛盾'`、`--method 60:23` |
| 整页原文、前四卷分卷页标 | `--at 7:475 --read`、`--ocr 3:172 --read` |

`--problem` 把问题中的线索组合起来，提示该区分哪些事实。它只做本地检索，未命中时按[问题表](references/conditions.md#按问题找原段)手动选读。对照中的问题与数字是例子。先核本案和原例缺了什么条件，再下判断。`--compare` 中直接对读的段落单列在[条件对照](references/conditions.md)。其余篇目用 `--trace` 查应用表，若没有专门分段对照，会注明关系。`--text` 忽略空白按物理页找短语，未命中不能据此断言所有版本都没有。前五卷共用一份合订本的页序，第六、七卷各自从第一页起算。分卷文字版的页标须另查[页码对应表](references/ocr-pages.tsv)。

## 包内资料

| 材料 | 随包内容 |
|---|---|
| [第一至五卷合订本](sources/maozedong-xuanji-5-volumes.pdf) | PDF，1,258 页 |
| [第六卷非官方汇编](sources/maozedong-xuanji-vol-6-unofficial.pdf) | PDF，525 页 |
| [第七卷非官方汇编](sources/maozedong-xuanji-vol-7-unofficial.pdf) | PDF，481 页 |
| 分卷 Markdown 文字版 | [第一卷](sources/毛泽东选集_第一卷.md) · [第二卷](sources/毛泽东选集_第二卷.md) · [第三卷](sources/毛泽东选集_第三卷.md) · [第四卷](sources/毛泽东选集_第四卷.md)，共 1,568 个页标 |

[654 项目录](references/catalog.tsv)中，五篇作为主文。[其余 649 项](references/applications.tsv)逐项列出原文情境、定位词、今天查什么、什么条件会改变判断。最后两列属于现代推演。总目、子目、集体文件和同源材料都保留身份，不能按条数累加独立证据。查总目时也会列子目，如 `--trace 295 --read` 可对读两天的讲话。

[64 个专题](references/index.md)另有 [736 条定位记录](references/evidence.tsv)、[88 条工作条目](references/methods.tsv)、[校读提示](references/cautions.tsv)、[术语](glossary.md)、[速查](cheatsheet.md)和[跨卷案例](references/cases.md)。

## 核验与维护

```sh
python3 -S scripts/verify.py
python3 -B -m unittest discover -s tests -v
```

第一条核原件、索引指纹和目录覆盖，并检查 44 个主文方法、649 个应用条目和分段对照的定位短语能在指定物理页唯一命中且落在本篇内。它不评价历史判断的真伪，也不替代对段意的人工核对。第二条测试检索、错误版本和边界。要从 PDF 重新提取核对，可在装有 PyMuPDF 或 pypdf 的环境运行 `python3 scripts/verify.py --source-dir sources`。

[PDF 及离线索引指纹](provenance.json)和[分卷文字版指纹](references/ocr-sources.tsv)按原始字节计算。检索脚本优先使用显式指定的 `--source-dir`，其次采用 `MAO_XUAN_SOURCE_DIR`，否则先查随包 `sources/`，再查当前目录与技能上级目录。版本不符会拒绝读页。维护者可用 [build_pages.py](scripts/build_pages.py) 从三份已核 PDF 重建离线页索引。提取器版本会影响文字层，重建后请复验。

本项目使用 [Book to Skill 2.2.0](https://github.com/virgiliojr94/book-to-skill/tree/1a73cfb3a62c045bb8a1cb025688056d7a764786) 提取并核对资料。专题、五篇研读、现代应用及检索工具在此基础上另行编写。
