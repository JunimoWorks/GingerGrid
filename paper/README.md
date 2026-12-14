# 面向姜岛农场的洒水器最优布局

[中文论文](build/GingerGrid-zh.pdf) · [English paper](build/GingerGrid-en.pdf) · [中文图像版](build/GingerGrid-zh-compatible.pdf)

姜岛主农田有 777 格耕地。允许使用加压喷头、不用顶级保湿土壤，而且要求洒水器的完整覆盖区域互不重叠时，最多能种植 762 格作物。达到这个上限至少需要 24 台洒水器。若允许重叠，同一片农田可以种植 763 格作物。

解压后直接打开 PDF 即可阅读。中文论文已嵌入字体，支持搜索和复制。若阅读器不能正常显示中文，可以改用中文图像版。

## 怎样核对论文中的主要结果

| 想了解的问题 | 正文位置 | 核对方法 |
|---|---|---|
| 762 格是怎样求得的 | 第 III 节 C、D 小节，表 II | 由表 I 的农田坐标生成 3836 个候选。最大化作物格数时，尚未指定洒水器台数。 |
| 怎样摆放这 24 台洒水器 | 图 1，表 III | 按设备中心的行号查找型号和横坐标。末列的七个数相加为 762。 |
| 为什么不可能再多种一格 | 第 IV 节 A、B 小节，表 IV | 第一组格点权重证明至少损失 15 格耕地。第二组证明种植 762 格至少需要 24 台设备。 |
| 189 种布局中如何选出最优解 | 第 IV 节 C 小节，图 4、图 5 | 在 189 种布局中，3 种的喷水浪费最少。[对齐数计算示例](Alignment.md)列出了这三种布局的位置差异。 |
| 允许重叠能多种几格 | 第 IV 节 D 小节，图 6、图 7 | 由 14 个标记格证明上限为 763，再由实际布局验证该上限可以达到。 |
| 多种一格需要多少保湿土壤 | 第 V 节 D 小节，第 VI 节 C 小节 | 禁止重叠时至少需要 3 块。若还要求洒水器不超过 24 台，则至少需要 5 块。 |

论文使用 [GingerGrid](https://github.com/JunimoWorks/GingerGrid) 的地形和求解结果。[在线布局图](https://junimoworks.github.io/GingerGrid/)可切换洒水器型号、土壤用量及重叠条件。

## 重新编译

保留整个 `paper/` 目录。中英文入口为 [GingerGrid-zh.tex](GingerGrid-zh.tex) 和 [GingerGrid-en.tex](GingerGrid-en.tex)。第 III 至 VII 节的正文在 `sections/` 中，两种语言共用 `tables/`、`figures/` 和 [references.bib](references.bib)。模板与字体的来源见 [NOTICE.md](NOTICE.md)。

需要 XeLaTeX、BibTeX、xeCJK 及 TeX Gyre Termes。Windows 可使用安装了相应组件的 TeX Live 或 MiKTeX。Linux 可使用完整的 TeX Live，也可在 Debian 或 Ubuntu 上安装以下软件包。

```bash
sudo apt-get install texlive-xetex texlive-latex-extra texlive-fonts-recommended texlive-lang-chinese tex-gyre
```

在 `paper/` 目录中选择一条命令。

| 要生成的论文 | Linux | Windows PowerShell |
|---|---|---|
| 中英文 | `bash build.sh` | `.\build.bat` |
| 中文 | `bash build.sh zh` | `.\build.bat zh` |
| 英文 | `bash build.sh en` | `.\build.bat en` |

脚本先运行 XeLaTeX 和 BibTeX，再运行两次 XeLaTeX 确定图表编号与交叉引用。PDF 和编译日志写入 `build/`。修改论文时若引入了随附字体未收录的字形，可在 [common.tex](common.tex) 中调整字体设置。

仅在需要更新中文图像版时，编译中文论文后另行运行 `python3 -m pip install pymupdf` 和 `python3 render_copy.py`。以下 Python 命令在 Windows 上可将 `python3` 换成 `py -3`。

## 复核计算

以下检查彼此独立。运行前进入 `paper/`。第一项和第三项使用 Python 3.9 或更新版本的标准库，不依赖 C++ 求解器。

**核对 762 和 763 两个最优值。** 下列脚本只读取论文的 LaTeX 表格，重建地形及四种洒水器的覆盖区域，计算表 III 的每行小计，逐项检查表 IV 的两组权重，并检查图 6 的 14 个标记格及图 7 的布局。

```bash
python3 scripts/main_result.py
```

**从头求解表 II 的第一阶段。** 增加 `--lp` 选项后，脚本根据表 I 构造线性规划，调用 SciPy 中的 HiGHS 求解。模型的输入只包括地形、型号及不重叠条件。求解后再用表 III 的实际布局和表 IV 的权重交叉核对。

```bash
python3 -m pip install numpy scipy
python3 scripts/main_result.py --lp
```

**复核论文中的实验和枚举结果。** 独立论文包将实验输入、计算结果、对偶权重及 Python 校验程序集中放在 `supplement/`。在完整的 GingerGrid 项目中，脚本优先使用项目自身的 `data/`、`results/` 和 `tools/`。运行以下命令即可核对表 II、其他表格中的数值、189 种布局的枚举结果，以及 40 组农田实验中的 146 个线性阶段和各组对齐数分布。

```bash
python3 scripts/verify.py
```

若需保存 189 种布局的完整坐标，可单独运行 `python3 scripts/audit.py --reverse --archive layouts.json`。这项独立枚举先固定作物格数和洒水器台数，保留所有浪费量不同的布局。

若已在 GingerGrid 项目中编译了求解器，可将 `--binary ../build/gingergrid` 传给 `scripts/verify.py`，重新运行表 II 的两组 C++ 实验。Windows 下可指定 `..\build\Release\gingergrid.exe`。不同版本的求解器可能返回不同的最优对偶解，因而筛选后保留的候选数和搜索节点数可能不同。

## 重绘插图

随包附有矢量插图，编译论文时不需要重绘。修改数据后，可安装 ReportLab 并指定含有 `LiberationSans-Regular.ttf` 和 `LiberationSans-Bold.ttf` 的字体目录。以下命令使用 Debian 和 Ubuntu 上常见的路径。

```bash
python3 -m pip install reportlab
python3 scripts/figures.py --font-dir /usr/share/fonts/truetype/liberation
```

只重绘图 6 时，可将脚本名换为 `scripts/marked_tiles.py`。标记格坐标由中英文论文和绘图程序共同读取 [targets.tex](tables/targets.tex)。

## Reading and reproducing the results

Open [the English paper](build/GingerGrid-en.pdf) directly. To compile both languages, run `bash build.sh` on Linux or `.\build.bat` in Windows PowerShell from `paper/`. Append `en` or `zh` to compile only that language. The build requires XeLaTeX, BibTeX, xeCJK and TeX Gyre Termes.

Run `python3 scripts/main_result.py` to check both crop bounds from the source tables using the standard library. Install NumPy and SciPy and add `--lp` to solve the first stage from the terrain. Run `python3 scripts/verify.py` to check the enumeration, all 146 linear stages and the alignment distributions. The standalone ZIP includes the data and the Python verification code in `supplement/`.
