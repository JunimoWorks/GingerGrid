# 验证和复现实验

逐格检查可以确认设备能否按坐标摆下、作物格数和材料用量是否正确。要进一步证明没有更好的布局，还需要核对每个线性目标的上界，并独立枚举达到这些目标的布局，比较同型号洒水器的对齐数。

在 GingerGrid 根目录运行下列命令。检查已有结果只需要 Python 3.9 或更新版本和标准库。Windows 下可将 `python3` 换为 `py -3`。

## 检查一份布局

以下命令检查主农田允许加压、不用土壤、禁止重叠、优先节省材料的方案。指定地图与价格，是为了确认程序验证的就是想比较的那组条件。

```bash
python3 tools/check.py results/plans/main-pressure-cost.json --map data/main.json --strict --expect-pressure on --expect-costs 1,2,4,8
python3 tools/alignment.py results/plans/main-pressure-cost.json
```

第一条检查所有已保存的坐标和统计数据。`--strict` 还会从地图重建约束，用整数运算检查每个线性阶段的证明。预期看到 2 份布局、4 个阶段全部通过。两种布局都能种 762 格，成本 171 点，用 28 台设备，浪费 242 次。

第二条从地图和已验证的线性目标出发，独立枚举布局，检查每个对齐数对应的布局数量。预期有 4 种布局达到最少浪费，其中 2 种的对齐数达到最高的 26 对。这一步可以发现结果文件漏存了某个最优布局的情况。

## 检查限量用土和重叠

```bash
python3 tools/check.py results/plans/main-cost-soil5.json --strict --map data/main.json --expect-pressure off --expect-max-soil 5 --expect-cost on
python3 tools/check.py results/plans/main-yield-soil5.json --strict --map data/main.json --expect-pressure on --expect-max-soil 5 --expect-cost off
python3 tools/alignment.py results/plans/main-yield-soil5.json
```

第一组禁止加压和重叠，最多能用 5 块土壤，实际用了 4 块。最低成本为 208 点。成本和浪费的证明分别包含 10 个和 2 个叶节点。每个叶节点都对应一种需要单独排除的情况。

第二组允许加压和重叠，优先减少台数。结果为 764 格作物、28 台设备、5 块土壤、重复覆盖 38 次。校验输出中的 768 是仅检查标记格得到的上界。第一阶段的证明将它收紧到 764。最后一条命令应找到 4 种浪费最少的布局，最高 27 对，最终有 2 种并列。

## 复核全部农田实验和论文

```bash
python3 tools/alignment.py results/plans
python3 paper/scripts/check_tables.py
python3 paper/scripts/audit.py --reverse --out audit-local.json --archive layouts-local.json
```

| 检查 | 范围和预期结果 |
|---|---|
| `alignment.py` | 检查 40 组农田实验的 146 个线性阶段，重新枚举每组达到这些目标的布局，核对对齐数分布和最终并列数。两张只保存一种布局的扩展地图也会检查。 |
| `check_tables.py` | 从 LaTeX 表格读取地形、坐标、权重、成本、土壤用量及对齐数等，与对应的 JSON 核对。 |
| `audit.py --reverse` | 反转搜索顺序，重新检查格点权重、枚举 189 种布局，并核对 [audit.json](../results/verification/audit.json) 中 30 组实验的 101 个线性阶段。输出应与该文件和[枚举记录](../results/verification/main-pressure-189.json)一致。 |

以上检查有重合。`audit.py` 保留了比较对齐数之前的计算结果，主要用来复现第三节的证明。最终并列数由 `alignment.py` 验证。若只想对禁止重叠且已保存全部并列布局的结果再做一次精确覆盖搜索，还可以运行以下命令。

```bash
python3 tools/ties.py results/plans/main-pressure-soil3.json results/plans/main-pressure-soil5.json
```

在允许加压、优先减少台数的条件下，土壤上限为 3 和 5 时，分别有 100 和 150 种布局达到最少浪费。再比较对齐数，分别保留 2 和 3 种。

## 用小地图检查求解器

完成[编译](RUN.md)后，运行以下命令。

```bash
ctest --test-dir build -C Release --output-on-failure
python3 tools/alignment.py --fixed-prefix results/plans/gap.json
```

CTest 包含三组测试。回归测试将 132 个小实例与穷举结果比较。对齐测试通过 144 次对照逐对统计同型号设备，检查完整的最优布局集合。土壤测试另做 144 次小图对照，并检查空布局、非法参数和修改过的结果文件。

没有设备位置、只有 32 格耕地时，任选 16 格施用土壤共有 601,080,390 种最优布局。程序核对这个数量。改为选 30 格时，只有 496 种，可以逐一检查坐标。

[7 × 7 测试图](../data/tests/gap.json)说明为什么有时不能只看线性松弛的结果。在线性松弛中，允许设备选择变量取 0 到 1 之间的分数，此时，最低浪费为 32 次。整台摆放至少浪费 36 次。这个实例的严格上界校验会在浪费阶段失败。CTest 用穷举验证整数最优值，第二条命令只在前面目标已经确定的条件下检查最后的对齐数。该图单独验证，不计入 40 组农田实验。

## 修改网页和图表后怎样检查

请修改 [tools/web](../tools/web/) 下的模板、样式和脚本。网页的布局数据由 [catalog.py](../tools/catalog.py) 读取。每次生成都会覆盖 `results/compare.html`，直接修改这个文件的内容将丢失。

```bash
python3 tools/report.py
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/web.py
```

第一条从 JSON 重新生成离线网页和两份 CSV。要同时生成 PNG，先运行 `python3 -m pip install -r requirements.txt`，再执行 `python3 tools/report.py --png`。后三条用于自动测试网页。已有 Chromium 时，可以给 `tests/web.py` 加 `--chromium` 并指定可执行文件路径。

项目中的网页直接打开 `paper/build/` 下的两份论文。若要单独分享网页，在项目根目录执行 `python3 tools/report.py --standalone work/compare.html`。生成的 `work/compare.html` 包含两版 PDF，可以离线阅读。重新编译论文后，再运行一次这条命令即可更新单文件版。

浏览器测试检查 24 种主农田设置和 531 条展示记录，包括比较对齐数之前的布局。还会检查农舍门前标记、材料清单、勾选进度、下载和五种窗口宽度。相同摆法可能出现在多种设置中，记录总数不能用来表示不同布局的总数。

## 从头求解

```bash
python3 tools/reproduce.py ./build/gingergrid work/recomputed
python3 paper/scripts/benchmark.py ./build/gingergrid work/local-times.json
```

第一条要求输出目录为空或尚不存在。它重新求解 41 组地图和参数组合，与发布结果核对，再生成验证记录、两份表格和网页。`--png` 同时生成图片，`--plans-only` 跳过网页、表格和图片。

第二条对四组设置各计时三次。计时包含对齐搜索，不含独立验证和绘图。Windows 上使用 Visual Studio 默认构建时，把可执行文件换成 `build\Release\gingergrid.exe`。
