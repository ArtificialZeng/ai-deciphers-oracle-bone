# 2026-12-17　历组“爯眾”和两项花东复核

[主考释](../../kaoshi/codex-3xbmgmm4j0-review.md)　[离线拓片查看页](../../exports/cheng-2026-12-17.html)　[花东附记](../../kaoshi/codex-huadong-review.md)

本目录仅含可复算的计数、字位和核查说明。拟读、标点和词义的责任在本文作者。不要把百分数当成模型输出，也不要将 `held_out` 理解为盲测。这几项检索都是见过材料后的回查。

## 数据与版本

[KLOBIP / OBIMD 固定版本](https://huggingface.co/datasets/KLOBIP/OBIMD/tree/4820d2f11a8f45f3347591fdcd5f6466706b0dce) 提供释文标注、拓片和摹本，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本项目选取局部、转成灰度、调整显示尺寸、增添框线和说明。图像方向保留，数据库原文件未改写。原始文件共约 774 MiB，不入 Git。在本次本地工作区中，四个输入都已置于仓库同级的 `research/`。在其他机器上可从仓库根目录执行以下命令取得同一版本。

```sh
mkdir -p ../research
base='https://huggingface.co/datasets/KLOBIP/OBIMD/resolve/4820d2f11a8f45f3347591fdcd5f6466706b0dce'
for name in data.json facsimile.zip rubbing.zip
do
    curl --fail --location --retry 3 "$base/$name" --output "../research/$name"
done
curl --fail --location --retry 3 "$base/Hierarchical%20Character%20Metadata%20Supplement/Main-character.json" --output ../research/Main-character.json
```

所有读取都先流式核验 [SHA-256 固定值](../../tools/audit_cheng.py)。ZIP 无需展开。运行环境为 macOS，Python 3.13.5、Pillow 11.0.0、NumPy 2.4.2、SciPy 1.15.3。代码使用 Python 3.10 以上语法。

```sh
python3 -B tools/audit_cheng.py ../research --out ../research/recheck
python3 -B tools/audit_huadong.py ../research --out ../research/recheck
for result_file in reports/2026-12-17/*.tsv reports/2026-12-17/*.json
do
    cmp "$result_file" "../research/recheck/$(basename "$result_file")" || exit 1
done
```

生成图版会写入 `kaoshi/images/codex-*.png`，加上 `--viewer` 还会写入单文件 HTML。默认字体取自 macOS 华文黑体。其他环境设置 `CJK_FONT` 为能显示爯、弜、龝、騩等字的本机字体文件路径。查看现成 HTML 无需安装 Python 或联网，文献链接在联网时可打开。

```sh
python3 -B tools/plates_cheng.py ../research --viewer
# 可选的界面测试需要 Python Playwright 与本机 Chrome
python3 -B tools/check_cheng_viewer.py
```

## 如何查表

|文件|内容|
|---|---|
|[targets.tsv](targets.tsv)|每个 X、Y、J、Z 的片号、辞号、字位、主形和子形编号、坐标及整句。X、Y、J、Z 各 5、1、14、6 处|
|[contexts.tsv](contexts.tsv)|504 个匹配窗口，包括相互重叠的检索条件。`retained=0` 表示所属整片在第二轮被排除|
|[paired-chu.tsv](paired-chu.tsv)|22 个“其出／不出”窗口，标明前面有无“方”、是否在辞末。按片取交集，包含库内所有组别|
|[shape.tsv](shape.tsv)|486 个字位的封闭区域测量，含 5 种阈值的最大面积和阈值 128 的局部外接框|
|[summary.json](summary.json)|样本数、参数、各条件全部频次与交集、8 种转写组合、断句对比片号和 15 组形态阈值结果|
|[hd191.tsv](hd191.tsv)|六处 Z 的左右位置、手工判断的支笔方向、兆序和英译辞号|
|[hd-bu.tsv](hd-bu.tsv)|花东 526 个独立卜字的测量值，`selected=1` 表示进入 5% 和 0.07 一组|
|[hd-summary.json](hd-summary.json)|12 组方向检验、Z 朝内计数、J 前字分布|

## 复算细节

1. 从 `data.json` 只取 `InscriptionSentence` 开头的组，保留平台分组，每组按 `OrderNumber` 排序。共 10,077 条记录、17,150 组。H 代表《合集》，HD 代表《花东》。`index0` 是排序后的零起算下标。`xywh` 为原图左上角起算的 x、y、宽、高，单位为像素。字形文件名取原记录字段。
2. 原排字序采用主字元数据的 `codepoint`。无编码记 □，U+40000 及以上在 TSV 转成尖括号十六进制。主检索窗口要求每个位置的 `Label` 非空、`SeatFont=0` 且 `Mark=-1`。窗口之外的残字不影响入选。绝不删掉中间的缺字来制造相邻。v 是中心字位，下划线代表任一合格的中间字位，美元号代表平台辞尾。X 为 3xbmgmm4j0，Y 为 reqn09rgft（备选转写有“巂”，不据此定音），J 为 4a6130bz6w，Z 为 gjgujysmue。
3. 排除 H31994、H31995、H33232 后，分别改变三项选择，每项两种取值。可选用每个字头首个多字符转写展开疑似合文，可将秋并入龝，可收带标记字位。展开仅是敏感性检验，未逐项判定合文。H31996、HD55、HD247 不在原数据中，《屯南》材料也只用于文献对照。不同检索条件的命中可能重叠。
4. 字形检验采用摹本原字框，不加边距。灰度高于阈值的像素组成白区，取上下左右四连通，剔除触及字框外边的区域。保留外接框中心在字框下半部的白区，取最大像素数，无则记 0。阈值 65、96、128、160、190 各试面积下限 3、5、8。局部框为左闭右开的 `x0,y0,x1,y1`。X 与爯、集、木、雉的各组命中数在 15 种设置下不变。红圈只标出区域，三角形与否靠目视。
5. 花东方向检验在独写“卜”的原摹本字框里取灰度小于 128 的最大八连通墨区。用墨区外接框横向中点减去全体墨像素的平均 x，再除以墨区宽度，正值表示分枝偏右。字框中心相对整图中线的有符号偏移除以图宽即 `offset`，向右为正。两值异号暂计为朝内。图中线只是甲缝的近似。复合字 Z 的方向、兆序及译本编号是人工输入，代码只复算其与图中线的关系。
6. 界面测试在离线状态以 1290、390、320 像素宽度逐一打开 15 个位置，切换两种底图，检查图片解码、标框范围、横向溢出和键盘循环。图中字形与文献的对应仍需目读。

本地 Git 分支为 `codex/oracle-2026-12-17`，基线 `a0ca546`。论文和字书引用见两篇附记。原作者 45 篇完整笔记、48 个目标及裁决未改，以上复核不增加已破译总数。
