# mao-xuan

一个用于研读《毛泽东选集》和分析实际问题的中文 Codex 技能。它把原文中的判断、形成判断的条件、后来出现的反例和今天能做的检验放在一起。

解决具体问题可先读[完整流程](references/workflow.md)和[两轮示范](references/practice-case.md)。查书可从[专题目录](references/index.md)开始，另有[一页速查](cheatsheet.md)、[跨卷案例](references/cases.md)、[反复争议的复盘示例](references/review.md)和[技能入口](SKILL.md)。不需要网页服务，也不需要把原书上传到任何地方。

## 怎样走完整流程

可以直接问 `$mao-xuan 用完整流程分析这件事，告诉我现在做什么、具体怎么做、什么结果会改变判断。` 补充已有事实、期限和能决定的范围即可。要接着复盘，可以说 `继续。上次预期是……实际发生了……`，或直接给新事实。

先定题、调查，再分开回答四个问题。**怎么分析**要找出条件怎样一步步影响结果。**怎么认识**要把这些联系合起来，作出有范围、能检验的判断。**做什么**要从目的倒推条件，比较办法并作取舍。**怎么做**要说清第一步、接续、检查和退路。最后对照真实结果，改正判断或做法。暂时没有反馈就给复查办法，保留待验事项。

这七步是根据多篇著作整理的当代使用方法。短答也可以保留关键证据、动作与改判条件。纯查篇、辨引不必走决策流程。

## 能用来做什么

| 想做的事 | 可以这样问 |
|---|---|
| 研究具体问题 | `$mao-xuan 项目按期交付，使用者却说用不了。先查什么？哪些事实会改变你的判断？` |
| 区分概念 | `$mao-xuan 用同一件事说明主要矛盾、矛盾的主要方面、当前任务和责任有什么不同。` |
| 跨卷对读 | `$mao-xuan 对读六十条草案的第九条和十六条的第二条。为什么计划加码可能使数字失真？` |
| 核实引语 | `$mao-xuan 第七卷“只有天知道”一句能直接署名吗？请分清题解、正文和后记。` |

例如，有人报告完成率 100%，两处服务点却办不成业务。先请经办人按实际流程试一次，找出第一次失败的环节。若两个点都缺同一项权限，先由有权的人核准处理，再分别走完整流程。权限解释了这次卡在哪里。为什么未能使用也能报完成，还要回查验收要求。增加汇报次数是否有用，取决于问题有没有出在反馈太迟。

## 安装

已在使用 Codex 的本地个人技能目录时，可以在终端执行以下命令。目标目录已存在时，先确认它是不是已有安装。

```sh
git clone https://github.com/panchenwei/mao-xuan.git "$HOME/.codex/skills/mao-xuan"
```

重新打开 Codex 会话后用 `$mao-xuan` 加问题调用。也可以只克隆到任意文件夹，在仓库根目录运行下面的命令。日常检索只需要 Python 3.9 或以上的标准库，不依赖转换工具或原书。

```sh
python3 scripts/lookup.py --workflow
python3 scripts/lookup.py --workflow 4
python3 scripts/lookup.py --list
python3 scripts/lookup.py --problem '两次改期，投诉少了，谁负责'
python3 scripts/lookup.py '矛盾的主要方面'
python3 scripts/lookup.py --chapter 08
python3 scripts/lookup.py --entry 653
python3 scripts/lookup.py --method 60:23
python3 scripts/lookup.py --at 7:475
python3 scripts/lookup.py --ocr 3:172
```

`--workflow` 离线显示完整方法和篇目依据。加步骤号 1 至 7 或步骤全名，如 `--workflow 怎么认识`，可只看相应一节。命令行负责查资料，实际分析在调用技能的对话里完成。

`--problem` 从日常说法中匹配[问题表](references/questions.tsv)。上例会提示分别查两次改期的差别、上报数量和实际影响、决定权和责任。它按短语找阅读方向，不能据关键词断定谁有过错。建议只输入匿名的简短描述。没有对应短语时会退回普通检索。

`--chapter` 选研读专题，`--entry` 选目录项，`--method` 用组别和原条号定位。`--at` 用卷号和 PDF 物理页，前五卷共用合订本的页序。`--ocr` 用分卷文字版标记的页号。关键词检索覆盖篇名、专题、方法、案例和校读提示，单次用一个短语，默认显示八条。未命中不能证明原书没有。

## 随书资料

- [64 个专题](references/index.md)按问题组织，每个专题包含原书实例、适用范围、实践检验和逐篇札记。部分专题另有改变条件的练习。
- [654 个目录项](references/catalog.tsv)包括总目、子目、附录和编者材料。它们并非 654 篇独立著作。
- [三篇共 88 条](references/methods.tsv)分别来自《党委会的工作方法》《工作方法六十条（草案）》《工作方法十六条》。逐条区分方法、任务、设想和限制。
- [736 条专题定位记录](references/evidence.tsv)与[校读提示](references/cautions.tsv)用于查证。另有[术语表](glossary.md)、[方法索引](patterns.md)及[前四卷文字版页标对照](references/ocr-pages.tsv)。

**第六、七卷为润之赤旗编的非官方汇编。** 研读时区分署名文章、集体文件、整理稿、编者题解、后来的订正与当代应用。书中的政治分类、组织权限和历史措施各有特定条件。日常案例是方法演示，不能反过来归为原书主张。

## 可选的原页核对

仓库不含原书、OCR 正文或整页摘录。需要读原页时，在本地准备与[版本说明](references/editions.md)对应的文件，并在当前 Python 环境安装 `pypdf` 或 `PyMuPDF` 之一。把示例中的 `/path/to/books` 换成自己的原书目录。

```sh
python3 scripts/lookup.py --at 2:452 --find 中立 --source-dir "/path/to/books"
python3 scripts/lookup.py --at 7:479 --read --source-dir "/path/to/books"
```

指定的目录优先于 `MAO_XUAN_SOURCE_DIR` 环境变量。两者均未设置时，程序只在当前工作目录和技能目录的父目录查找同名文件。读取前校验 SHA-256，版本不同时停止读取，普通索引仍可用。文字层可能有错字，逐字引用还应检查页图。

## 核验

```sh
python3 scripts/verify.py
python3 -B -m unittest discover -s tests -v
```

另可运行 `python3 scripts/verify.py --source-dir "/path/to/books"`，同时核对三份 PDF、四份文字版的文件指纹与分卷页标，在 PDF 中检查目录题名和两组定位词。题名校验兼容[校读提示](references/cautions.tsv)所列的两处排印差异。定位词命中只能证实词语所在的页段，不能自动判定归属、推论或史实。

本项目使用 [Book to Skill 2.2.0](https://github.com/virgiliojr94/book-to-skill/tree/1a73cfb3a62c045bb8a1cb025688056d7a764786) 提取文本、检查定位和生成[来源清单](provenance.json)。专题划分、目录校订、案例和检索脚本在此基础上另行编写。
