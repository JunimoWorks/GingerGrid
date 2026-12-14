# 按自己的农场重新计算布局

[对比网页](../results/compare.html)可以切换已经算好的布局。若要给小屋留出位置、改变材料价格，或把顶级保湿土壤的上限改为其他数量，就需要运行求解器。程序读取一张地图，输出一份包含坐标和统计数据的 JSON 文件。再运行绘图脚本，就能在浏览器里对照新图摆放。

## 第一次运行

下面用同一个例子介绍 Linux 和 Windows 的操作。假设可以使用加压喷头，洒水范围不能重叠，手里有 3 块顶级保湿土壤。希望在能种最多作物的前提下尽量节省材料，并保存所有并列最优的摆法。

在解压后的 GingerGrid 目录打开终端。需要 CMake 3.18 或更新版本、C 编译器、支持 C++17 的 C++ 编译器和 Python 3.9 或更新版本。项目已附 HiGHS 和 JSON 库。以下命令把编译产物写到 `build/`，把自己的结果写到 `work/`。重复使用同一个输出文件名会覆盖上一次的结果。

### Linux

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 4
ctest --test-dir build --output-on-failure
mkdir -p work
./build/gingergrid data/main.json work/plan.json --pressure --max-soil 3 --min-cost --all-optima
python3 tools/draw.py work/plan.json work/plan --html
```

### Windows

在 Visual Studio 安装程序中选择“使用 C++ 的桌面开发”。安装 CMake 和 Python 后，在 PowerShell 里执行以下命令。

```powershell
cmake -S . -B build -A x64
cmake --build build --config Release --parallel 4
ctest --test-dir build -C Release --output-on-failure
New-Item -ItemType Directory -Force work | Out-Null
.\build\Release\gingergrid.exe data\main.json work\plan.json --pressure --max-soil 3 --min-cost --all-optima
py -3 tools\draw.py work\plan.json work\plan --html
```

### 查看结果

打开 `work/plan.html`。应有两种并列布局，每种用 28 台洒水器浇灌 760 格作物，再用 3 块土壤种 3 格，共 763 格。材料成本为 199 点，两种布局各有 26 对同型号洒水器在行或列上对齐。

`work/plan.json` 保存两种布局，`plan.svg` 和 `plan.csv` 分别是第一种布局的矢量图和坐标表。要单独保存第二种，把绘图命令的输出名改成 `work/plan-B`，并加上 `--variant B`。如需 PNG，先用 `python3 -m pip install -r requirements.txt` 安装绘图依赖，再给绘图命令加上 `--png`。

## 更换条件

编译一次后，可以反复运行求解器。第一个路径指定输入地图，第二个路径指定输出文件。下文使用 Linux 写法。在 Windows 下，把 `./build/gingergrid` 换成 `.\build\Release\gingergrid.exe`，把 `python3` 换成 `py -3`。

**命令行默认不使用加压喷头，网页首页默认允许使用。** 要重现首页的 762 格、24 台布局，请用第一条命令。第二条允许最多使用 4 块土壤。第三条把加压铱制洒水器的单价提高到 16 点，并让求解器优先节省材料。

```bash
./build/gingergrid data/main.json work/plain.json --pressure --all-optima
./build/gingergrid data/main.json work/four.json --pressure --max-soil 4
./build/gingergrid data/main.json work/prices.json --pressure --costs 1,2,4,16
```

| 选项 | 对结果的影响 |
|---|---|
| `--pressure` | 在初级、优质、普通铱制之外，允许使用带加压喷头的铱制洒水器。 |
| `--no-pressure` | 只用前三种型号，与省略喷头选项相同。 |
| `--max-soil N` | 最多使用 N 块顶级保湿土壤。N 为非负整数，默认 0。也可以写成 `--max-soil=5`。每块计 10 点。 |
| `--yield-first` | 允许重叠。先最大化作物格数，再最小化重复覆盖次数。省略时要求覆盖范围互不重叠。 |
| `--min-cost` | 作物格数和重叠次数确定后，先降低总成本，再减少设备台数。省略时直接比较台数。 |
| `--costs 1,2,4,16` | 自定四种设备的单价，同时启用成本优化。按初级、优质、普通铱制、加压铱制的顺序输入四个严格递增的整数，范围为 1 至 1000。默认值为 `1,2,4,8`。加压价包含机身和喷头。 |
| `--all-optima` | 保存所有最终并列布局的坐标。省略时只保存一种，仍会计算并列布局总数。 |
| `--verbose` | 在终端显示求解过程。 |

所有模式都在上述目标确定后先减少喷水浪费，再比较同型号洒水器的对齐数。终端中的 `horizontal_pairs` 和 `vertical_pairs` 分别是横向和纵向的对数，合计为 `aligned_pairs`。如果地图上有很多等价的摆法，计算对齐数会花费较长时间。保存所有坐标还会增加内存和文件大小。可以先省略 `--all-optima`，查看 [JSON 中的并列数](FORMAT.md)后再决定是否全部导出。

## 给建筑或通道留出位置

假设 (71, 47) 已被建筑占用，(72, 46) 希望留给作物。前一格既不能种也不能放设备，用 `--block` 去掉。后一格仍能种作物，只需用 `--reserve` 禁止放置洒水器。每个选项可以重复使用。请为修改后的地图指定新文件名，以便保留原图。

```bash
python3 tools/adapt.py data/main.json work/custom.json --block 71 47 --reserve 72 46
./build/gingergrid work/custom.json work/custom-plan.json --pressure --min-cost
python3 tools/check.py work/custom-plan.json --map work/custom.json --expect-pressure on --expect-cost on
python3 tools/draw.py work/custom-plan.json work/custom-plan --html
```

新地图有 776 格耕地和 1078 个设备位置。以上条件下最多能种 761 格。第三条命令会按新地图核对每台洒水器的位置和统计数据。最后打开 `work/custom-plan.html` 即可查看。

如果有多处地形变化，可以用 [IslandSurvey](../extras/IslandSurvey/README.md) 导出当前存档里的可用位置，再按[地形说明](TERRAIN.md)与主农田地图比对。
