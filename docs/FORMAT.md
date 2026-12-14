# 如何读取地图和布局数据

如果只想查某台洒水器的坐标，打开 [compare.html](../results/compare.html) 选择布局，再点击“导出布局”。要批量比较多份布局，可以用以下两个表格。它们的前四列相同，依次为文件名、地图或实验、方案、布局。

- [comparison.csv](../results/tables/comparison.csv) 每行记录一种布局，包含设备数量、作物格数、实际用土、成本、浪费和对齐数。
- [placements.csv](../results/tables/placements.csv) 每行记录一台洒水器或一块土壤的位置。用前四列筛选同一份布局，再按编号摆放。

例如，在两个表中都选文件名 `main-pressure-cost-soil3`、布局 A，就能对照查看这份 199 点布局的总用量和每件物品的位置。

## 从文件名找到计算条件

输入地图在 [data](../data/)，求解器输出在 [results/plans](../results/plans/)，静态图片在 [results/figures](../results/figures/)。每组计算条件对应一份 JSON 和一张同名 PNG。图片只画网页排序后的第一种布局。

[main-pressure-cost-soil3.json](../results/plans/main-pressure-cost-soil3.json) 使用主农田地图，允许加压，优先节省材料，最多用 3 块土壤。文件名中没有 `soil` 的方案默认不用土壤。`main-yield` 开头的方案允许加压和重叠，`main-plain-yield` 开头的方案允许重叠但不能加压。`main-price5` 和 `main-price16` 改变了加压铱制的单价。读取程序应以 JSON 的 `rules` 为准。

## 输入地图

地图使用 UTF-8 编码。`origin` 是左上角的游戏坐标 [x, y]，`rows` 从上往下逐行记录，每行从左往右逐格读取。下面的示例中，第一行的最右一格在 (72, 42)，可以种植，但要留出位置，不能放设备。

```json
{
  "schema": "gingergrid.map.v1",
  "name": "example",
  "origin": [70, 42],
  "rows": [".*+", "#**"]
}
```

| 符号 | 能种作物 | 能放洒水器 | 示例位置 |
|---|---|---|---|
| `*` | 能 | 能 | (71, 42) |
| `+` | 能 | 不能 | (72, 42) |
| `.` | 不能 | 能 | (70, 42) |
| `#` | 不能 | 不能 | (70, 43) |

各行必须等长。宽和高各为 1 至 512 格，至少有一格能种作物。原点坐标均为整数，绝对值不超过一百万。窗口外不能种植或放置设备。洒水器超出窗口的部分仍计入重叠和喷水浪费。

## 结果文件

上限为 0 时，求解器写出 `gingergrid.plan.v3`。上限为正时写出 `gingergrid.plan.v4`，即使最后没有用土壤也一样。校验与绘图脚本还能读取旧版 v1 和 v2 文件。旧文件未记录设备定价时，导出 CSV 使用默认单价。

| 字段 | 读取内容 |
|---|---|
| `map` | 本次实际使用的地图，可与原始输入比对。 |
| `rules` | `pressure` 允许加压，`yield_first` 允许重叠并优先增加作物，`min_cost` 启用成本目标。`costs` 给出四种设备的单价。 |
| `objective_order` | 按优先级排列的目标，最后一项为 `max_aligned_pairs`。 |
| `summary` | 第一种布局的统计结果。 |
| `placements` | 每台洒水器的坐标、型号和浇灌格数。 |
| `occupied`、`dry` | 前者记录放了设备的耕地，后者记录没有设备、也没有水源的耕地。 |
| `alternatives` | 其余并列布局，各自有统计、设备和地块坐标，共用地图与求解条件。 |
| `enumeration` | `saved` 是连同第一种在内实际写出的布局数。`complete` 表示是否保存全部最优布局。 |
| `optimality` | 线性目标的证明、对齐数分布和并列最优布局总数。 |

设备型号依次为初级 `basic`、优质 `quality`、普通铱制 `iridium` 和加压铱制 `pressure_iridium`。单价数组也按这个顺序填写。`iridium_bodies` 是两种铱制机身的总数，`pressure_nozzles` 是需要安装的喷头数。

### 核对作物、用土和成本

v4 的 `rules.max_soil` 保存命令行指定的上限。允许的最大输入是 18446744073709551615，求解时的上限取输入值和耕地格数中较小的一项。`rules.soil_cost` 是单价 10。每份布局的 `soil` 列出用土的 [x, y] 坐标，只能选择未被设备覆盖的空耕地。以下字段位于 `summary` 中。

| 字段 | 计算方法 |
|---|---|
| `soil_used` | `soil` 数组的长度。 |
| `effective_crops` | `watered_crops` 加 `soil_used`，即作物总格数。 |
| `sprinkler_cost`、`soil_cost` | 设备合计成本和土壤合计成本。后者等于实际用量乘 10。 |
| `cost` | 总成本。未开启成本优化也会计算。 |
| `on_crop`、`off_crop` | 放在耕地上的台数和放在田外的台数。 |

读取两种版本时，可以用 `s = doc["summary"]` 和 `s.get("effective_crops", s["watered_crops"])` 得到作物总格数。该数加上 `on_crop` 和 `unwatered` 应等于耕地总数 `plantable`。

### 分辨重复覆盖和浪费

同一格落在三台设备的覆盖范围内，`overlap_tiles` 增加 1 格，`overlap` 增加 2 次。覆盖范围包括设备中心和田外位置。

一株作物被两台洒水器浇到时，两台的 `reaches` 都计入这一格，只有排在前面那台的 `waters` 计入这一格。所有 `waters` 之和就是 `watered_crops`。总喷水次数 `capacity` 减去 `watered_crops`，得到浪费次数 `waste`。

### 区分候选布局和最终并列布局

`horizontal_pairs` 和 `vertical_pairs` 分别记录同行和同列的同型号设备对数，两者相加得到 `aligned_pairs`。`optimality.alignment` 记录最后一次比较的结果。

以 [main-pressure.json](../results/plans/main-pressure.json) 为例。在其他目标都已达到最优值时，还剩 `before = 3` 种布局。`histogram` 的值是 `[[44,1],[46,1],[47,1]]`，每项依次是对齐数和布局数。最大值 `value = 47`，`optimal = 1` 表示只有一种布局达到这个值。各项布局数之和应等于 `before`。没有对齐目标的旧文件不含这些统计。

项目提供 40 组农田实验和 1 张测试图。除两组扩展地图实验外，每份 JSON 都保存了全部最终最优布局。两组扩展地图实验各保存一种代表布局。不加压时有 15,360 种最终最优布局，加压时有 3,584 种。它们都保存了完整的对齐数分布。若要写出每种布局的坐标，重新求解时加 `--all-optima`。

网页和表格按坐标、型号排序后分配字母。JSON 顶层的第一份布局不一定是网页里的 A。以下代码从项目根目录运行，按网页顺序列出两种 171 点布局中位置不同的设备。

```python
import sys
sys.path.insert(0, "tools")
from check import load
from catalog import variants

doc = load("results/plans/main-pressure-cost.json")
for v in variants(doc):
    print(v["variant"], v["summary"]["cost"])
    for a in v["placements"]:
        key = a["x"], a["y"], a["kind"]
        if key not in v["common"]:
            print(key)
```

## 复核最优性

`optimality.stages` 按计算顺序记录线性目标。默认模式可以直接要求零重叠，所以不单列重叠阶段。求解器统一求最大值，最小化的目标会取相反数。允许重叠时，固定作物总数后，最小化浪费等价于最小化总喷水次数与实际用土格数之和。

`dual.upper_numerator` 除以 `dual.scale` 得到上界。校验器会按地图、权重和已固定的目标重算分子。向下取整后与当前得分一致，便证明该阶段最优。`dual.soil_price` 是用量约束的整数权重，与每块土壤的单价无关。

如果需要分支证明，`split_proof` 按设备类型的总数或特定位置的选择变量分支。`le` 表示不超过 `threshold`，`gt` 表示至少为 `threshold + 1`。叶节点的 `dual.branch_prices` 与沿途条件一一对应。运行[严格校验](TESTS.md)时会重算所有叶节点的上界。

[验证资料](../results/verification/)另存两份便于比较的数据。`before-alignment.json` 保存比较对齐数之前的布局。`main-pressure-189.json` 列出种植 762 格且只使用 24 台设备的全部零重叠布局，按浪费次数排列。后一个文件使用 `gingergrid.archive.v1`，其中 `optimal` 仅指浪费最少。用 `paper/scripts/audit.py` 核对这份枚举记录，最终最优布局数仍以方案文件的 `optimality.alignment.optimal` 为准。
