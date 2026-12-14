# 面向姜岛农场的洒水器最优布局

*Toward Optimal Placement of Sprinklers on Ginger Island*

[中文论文](build/GingerGrid-zh.pdf) 和 [英文论文](build/GingerGrid-en.pdf) 采用 [DAC 2027 研究论文格式](https://dac.com/2027/program/research-manuscript-submissions)，使用 IEEE 双栏、10 磅字体和美国 Letter 纸。第 1 至 6 页为正文，第 7 页为参考文献。中文 PDF 已嵌入字体，可搜索和复制文字。如果阅读器显示缺字，可打开[中文兼容版](build/GingerGrid-zh-compatible.pdf)，其中每页均为整页图像。

## 阅读论文和查找数据

第二节给出地形、设备型号、约束和各项目标的优先级。第三节证明，在允许加压、禁止重叠且不使用土壤时，主农田最多能种 762 格。要种到 762 格，至少需要 24 台洒水器。表 II 列出最终布局的坐标。图 5 对比浪费最少的三种摆法，[计算示例](Alignment.md)逐行逐列解释对齐数为何分别是 47、44 和 46。

第四节将证明推广到允许重叠和限量使用顶级保湿土壤的情形。第五节比较设备成本和土壤用量。阅读表 VII、VIII 时，$n_L$ 表示浪费最少的布局数，$A$ 表示其中最大的对齐数，$n_A$ 表示达到这个对齐数的布局数。表 VIII 中 $N$ 是用量上限，$r$ 是实际用量，$W$ 是洒水器浇到的作物格数，$B=W+r$。

图 7 使用 [199 点布局](../results/compare.html#main-pressure-cost-soil3/A)。要核对它与另一种并列布局的差别，可以直接在网页中切换。各组结果和最优性证书见 [results/plans](../results/plans/)，农田边界和西岸计数见[地形说明](../docs/TERRAIN.md)。

## 编译 LaTeX

两版分别从 [GingerGrid-zh.tex](GingerGrid-zh.tex) 和 [GingerGrid-en.tex](GingerGrid-en.tex) 编译，共用 [common.tex](common.tex)、[表格](tables/)、[插图](figures/)和[参考文献](references.bib)。保留整个 `paper` 目录即可编译，不需要运行洒水器求解器。模板和字体的来源见 [NOTICE.md](NOTICE.md)。

需要 XeLaTeX、BibTeX、xeCJK 和 TeX Gyre Termes。建议安装完整的 TeX Live。Windows 也可以使用装有相同组件的 MiKTeX。以下命令从 `paper` 目录执行。每个平台任选一条，省略语言参数时会编译两版。

### Windows

在 PowerShell 中运行，或双击 `build.bat` 编译两版。

```powershell
.\build.bat
.\build.bat zh
.\build.bat en
```

### Linux

Debian 或 Ubuntu 可先安装下列组件。

```bash
sudo apt-get install texlive-xetex texlive-latex-extra texlive-fonts-recommended texlive-lang-chinese tex-gyre
```

```bash
bash build.sh
bash build.sh zh
bash build.sh en
```

两个脚本都会先运行 XeLaTeX 和 BibTeX，再运行两次 XeLaTeX 以确定引用和编号。生成的 PDF 和日志在 `build/`。若编译失败，查看同名的 `.log` 与 `.blg`。若新增汉字后日志出现 `Missing character`，需要换用包含相应字形的字体。字体设置在 `common.tex`。

中文兼容版由普通中文 PDF 生成。修改正文后先编译中文稿，再执行以下命令。Windows 下将 `python3` 换为 `py -3`。

```bash
python3 -m pip install pymupdf
python3 render_copy.py
```

## 核对表格、证明和插图

这些脚本还会读取上一级项目中的地图和结果。请保留完整项目，继续在 `paper` 目录执行。

```bash
python3 scripts/check_tables.py
python3 scripts/audit.py --reverse --out local-audit.json --archive layouts.json
python3 ../tools/alignment.py ../results/plans
```

1. 第一条将 LaTeX 中的地形、格点权重、坐标、成本、土壤用量、对齐数和并列布局数与计算结果核对。
2. 第二条改变分支的遍历顺序，重新枚举 189 种布局，并复核 [audit.json](../results/verification/audit.json) 所列的 30 组实验、101 个线性阶段。
3. 第三条核对全部 40 组农田实验中的 146 个线性阶段，并用独立搜索重算每组的对齐数分布。第二条检查的 30 组实验也包含在这 40 组内。更多命令见[验证与复现](../docs/TESTS.md)。

要重新绘制插图，安装 ReportLab，并将 `LiberationSans-Regular.ttf` 和 `LiberationSans-Bold.ttf` 放在同一目录。执行 `python3 scripts/figures.py --font-dir /path/to/liberation` 时，用该目录替换示例路径。之后重新编译论文。

如需寻找另一组格点权重，可安装 NumPy 和 SciPy，运行 `python3 scripts/find_marks.py fresh-marks --types 4`。权重可以有多种取法，须逐一核对第三节给出的不等式。

## English build instructions

Run `bash build.sh` on Linux or `.\build.bat` in Windows PowerShell from the `paper` directory. Append `en` or `zh` to build one language. Both versions require XeLaTeX, BibTeX, xeCJK and TeX Gyre Termes. The IEEE class, bibliography style, Chinese fonts and vector figures are included. PDFs appear in `build/`. To check the tables and reproduce the counts, keep the parent project and run the three verification commands above.
