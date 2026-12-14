# 为什么布局 A 的对齐数最高

在主农田允许加压、不用土壤、禁止重叠并优先减少设备台数时，共有 189 种布局能用 24 台洒水器种植 762 格作物。其中 3 种布局的浪费同为 302 次。论文图 5 画出了这三种布局中位置不同的五台设备。其余 19 台的位置和型号完全相同。

打开[三种布局的对照图](https://junimoworks.github.io/GingerGrid/results/compare.html#before-main-pressure/A)，按 A、B、C 切换。图中的方形对应第 42 行的加压铱制洒水器，圆形对应第 43 行的普通铱制洒水器。

| 布局 | 第 42 行加压铱制的横坐标 | 第 43 行普通铱制的横坐标 | 横向对齐 | 纵向对齐 | 合计 |
|---|---|---|---:|---:|---:|
| A | 72、89、96 | 78、83 | 44 | 3 | 47 |
| B | 73、90、97 | 79、84 | 44 | 0 | 44 |
| C | 74、86、93 | 80、99 | 44 | 2 | 46 |

同一行有 $n$ 台同型号洒水器时，可组成 $\binom{n}{2}$ 对。三种布局每行的台数与型号都相同。第 42、43、49、56、63 行分别贡献 3、1、10、15、15 对，其余行只有一台设备。因此横向总数均为 44 对。

纵向的区别取决于北侧五台设备与田内设备的位置。布局 A 有三对加压铱制洒水器在同一列。

| 列 | 北侧设备 | 田内设备 |
|---:|---|---|
| 72 | (72, 42) | (72, 56) |
| 89 | (89, 42) | (89, 63) |
| 96 | (96, 42) | (96, 63) |

第 78 列也有两台设备，但 (78, 43) 是普通铱制，(78, 49) 是加压铱制，因此不计入。布局 B 没有同型号的纵向配对。布局 C 只有第 86 列和第 93 列各一对。布局 A 的 47 对为唯一最大值，对应论文表 III 和[网页首页](https://junimoworks.github.io/GingerGrid/results/compare.html#main-pressure/1)。

三种布局的完整坐标保存在 `results/verification/before-alignment.json` 的 `main-pressure` 项中。对照网页时，请按上表的坐标识别布局，文件中的存放顺序可能与网页不同。

独立论文包的读者可进入 `paper/supplement/`，使用完整项目的读者可进入项目根目录。运行以下命令即可重新计算三种布局的对齐数。

```bash
python3 tools/alignment.py results/plans/main-pressure.json
```

## Comparing the three minimum-waste layouts

With pressure nozzles, no soil and disjoint footprints, 189 placements grow 762 crops using the minimum of 24 sprinklers. Three placements waste only 302 sprays. They share 19 devices and differ at five northern sites.

The rows contain the same numbers of each type in all three placements. Rows 42, 43, 49, 56 and 63 contribute 3, 1, 10, 15 and 15 pairs, respectively. The horizontal score is therefore 44 throughout. In A, the pressurized sprinklers in columns 72, 89 and 96 each align with another pressurized sprinkler farther south. Column 78 contains both an ordinary and a pressurized iridium sprinkler, so it contributes no pair. B has no vertical pair. C has two, in columns 86 and 93. The totals are 47, 44 and 46. Only A attains the maximum.
