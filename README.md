# GingerGrid

《星露谷物语》姜岛农场的洒水器最优布局规划工具。

[在线查看农场布局](https://junimoworks.github.io/GingerGrid/) ·[方案对比](https://junimoworks.github.io/GingerGrid/results/compare.html#compare/plain) ·[中文论文](paper/build/GingerGrid-zh.pdf) ·[English Paper](paper/build/GingerGrid-en.pdf)

---

姜岛农场有 777 格连成一片的耕地。洒水器可以自动为作物浇水，但放在耕地上的洒水器也会占用原本可以种植作物的位置。

如何摆放洒水器，才能尽可能多地种植作物？如果希望少用一些加压喷头，或者手里只有几块顶级保湿土壤，又应该怎样调整布局？

GingerGrid 将这些问题建模为整数规划问题，分别计算不同条件下的最优布局，并提供可以直接用于游戏的农场示意图和设备坐标。

在允许使用加压喷头、不使用顶级保湿土壤且洒水范围互不重叠的条件下，姜岛主农田最多可以种植 **762 格作物**，最少需要 **24 台洒水器**。

![姜岛农场最优洒水器布局](results/figures/main-pressure.png)

## 在线使用

打开 [GingerGrid 在线规划页面](https://junimoworks.github.io/GingerGrid/)，根据自己的材料储备选择布局。

- 是否使用加压喷头
- 是否允许洒水范围重叠
- 是否使用顶级保湿土壤
- 优先减少洒水器数量，或优先降低材料成本

网页提供每台洒水器的型号、摆放坐标和所需材料。按照地图摆放时，可以逐项勾选已经完成的位置，也可以导出布局图和坐标表。

在线查看已有布局无需安装软件，也不会修改游戏存档。

## 主要结果

### 只使用洒水器

以下结果均以主农田的 777 格耕地为计算范围。在满足种植数量和重叠要求后，优先减少洒水器台数。

| 加压喷头 | 允许重叠 | 可种作物 | 洒水器数量 |
|---|---|---:|---:|
| 否 | 否 | 749 格 | 43 台 |
| 否 | 是 | 749 格 | 43 台 |
| 是 | 否 | 762 格 | 24 台 |
| 是 | 是 | 763 格 | 25 台 |

### 使用顶级保湿土壤

允许使用加压喷头时，少量顶级保湿土壤可以进一步增加种植面积，也可以减少所需的洒水器数量。

| 土壤用量上限 | 不允许重叠 | 允许重叠 |
|---|---|---|
| 0 块 | 762 格，24 台 | 763 格，25 台 |
| 3 块 | 763 格，25 台 | 764 格，27 台 |
| 5 块 | 763 格，24 台 | 764 格，28 台 |

在禁止重叠的条件下，种植 763 格作物至少需要 3 块顶级保湿土壤。如果还希望将洒水器数量控制在 24 台，则至少需要 5 块。

[查看使用顶级保湿土壤的布局](https://junimoworks.github.io/GingerGrid/results/compare.html#compare/soil)

## 推荐布局

如果已经获得加压喷头，又不希望额外使用顶级保湿土壤，可以采用以下布局。

| 设备或材料 | 数量 |
|---|---:|
| 铱制洒水器 | 23 台 |
| 其中需要安装加压喷头 | 21 台 |
| 优质洒水器 | 1 台 |
| 初级洒水器 | 0 台 |

24 台洒水器中有 9 台放在田外，15 台放在耕地上。其余 762 格耕地均可种植作物，所有洒水器的覆盖范围互不重叠。

[查看详细布局和摆放坐标](https://junimoworks.github.io/GingerGrid/results/compare.html#main-pressure/1)

## 优化方法

洒水器的覆盖范围与集成电路物理设计中宏模块的布局具有相似的几何约束。GingerGrid 使用集合打包和整数规划对这一问题进行建模。

程序分别记录可以种植作物的位置和可以放置洒水器的位置，并考虑洒水器自身对耕地的占用。

默认情况下，程序依次优化以下目标。

1. 最小化洒水范围的重叠次数。
2. 最大化可种植作物的地块数量。
3. 最小化洒水器数量。
4. 最小化浪费的喷水次数。
5. 最大化同型号洒水器在横向和纵向的对齐数量。

每一项目标都在此前目标已经达到最优值的条件下求解。

可以选择优先增加作物数量，也可以在减少洒水器数量之前，先降低材料成本。

对于使用加压喷头、禁止重叠且不使用保湿土壤的主农田布局，共有 189 种摆法能够同时达到 762 格作物和 24 台洒水器。其中 3 种布局的喷水浪费最少。进一步比较同型号洒水器的行列对齐数量后，得到唯一最优布局。

详细的数学模型和最优性证明见下方论文：

**Toward Optimal Placement of Sprinklers on Ginger Island**

- [中文论文](paper/build/GingerGrid-zh.pdf)
- [English Paper](paper/build/GingerGrid-en.pdf)
- [LaTeX 源码与编译说明](paper/)
- [数学模型与求解方法](docs/MODEL.md)
- [实验验证与复现](docs/TESTS.md)

## 本地编译

求解器使用 C++17 开发，通过 CMake 构建，使用 HiGHS 求解线性规划和混合整数规划。

Python 脚本用于检查结果、绘制布局图和生成网页。

### Linux 下的编译示例

```bash
git clone https://github.com/junimoworks/GingerGrid.git
cd GingerGrid

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 4
```

求解示例：

允许使用加压喷头，最多使用 3 块顶级保湿土壤。

```bash
mkdir -p work

./build/gingergrid data/main.json work/plan.json \
    --pressure \
    --max-soil 3 \
    --all-optima

python3 tools/draw.py work/plan.json work/plan --html
```

使用浏览器打开 `work/plan.html` 即可查看结果。

Windows 编译方法、完整命令行参数及自定义地图的方法，请参阅 [编译和使用说明](docs/RUN.md)。

## 项目结构

| 目录 | 内容 |
|---|---|
| `src/` | C++ 求解器 |
| `data/` | 农田地图与测试输入 |
| `results/` | 已求解的布局、坐标、图片和网页 |
| `tools/` | 绘图、数据处理和验证脚本 |
| `tests/` | 自动化测试 |
| `paper/` | 中英文论文、LaTeX 源码和编译脚本 |
| `docs/` | 技术文档与使用说明 |
| `extras/` | 可选的游戏地形导出工具 |

## 致谢

本项目的原创程序代码采用 MIT License 发布。

本项目使用 Stardew Planner 提供的部分地形数据，并使用 HiGHS 和 nlohmann/json 完成优化求解与数据处理。第三方软件、地图数据及字体的来源和许可见 [THIRD_PARTY.md](THIRD_PARTY.md)，遵循各自的许可协议。

感谢 ConcernedApe 开发《星露谷物语》。



