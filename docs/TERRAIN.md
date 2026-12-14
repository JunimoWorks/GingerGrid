# 主农田的边界和设备位置

[主农田地图](../data/main.json)取自《星露谷物语》1.6 系列的岛屿西部。它只计算农舍前、河流东侧连成一片的 777 格耕地。允许放置洒水器的位置共有 1080 个，其中 303 个在田外。这些位置按已经清理过的农场计算。存档里的作物、道路和建筑可能占用其中一些格子。

## 在游戏里找到对应位置

游戏地图的左上角是 (0, 0)，横坐标向右增加，纵坐标向下增加。主农田文件保留从 (53, 39) 到 (102, 75) 的矩形范围。最上方两格耕地是 (98, 42) 和 (99, 42)，最下方一格是 (56, 72)。可以先找到这三格，再对照[网页](../results/compare.html)上的田界。

蓝框标出农舍门前的 (77, 41)、(77, 42) 和 (77, 43)。只有洒水器的中心在框内，网页才会提示门前放有设备。洒水范围经过门口不影响这个提示。默认地图保留了这三个位置。想留出通道时，可以用下面的方法选图。

- 允许加压、不用土壤且禁止重叠时，24 台的推荐布局已经避开了门口。另两种同样只浪费 302 次的布局有不同的北侧摆法，可在[三种布局](../results/compare.html#before-main-pressure/A)之间切换。
- 不允许加压、其他条件相同时，43 台的布局占用门前一格。改用 [44 台的备选布局](../results/compare.html#main/extra)可以腾出这格，仍能种 749 格作物。

## 有些田边位置放不下洒水器怎么办

用 24 台洒水器种 762 格且浪费最少的三种摆法，共用四个田外位置，分别是 (59, 70)、(95, 68)、(99, 49)、(100, 56)。请先核对这四格，再看北侧的五个田外位置。若只有北侧的位置受限，换一种摆法可能就能解决。

在同一张地图上改为优先节省材料后，有 13 台设备在田外。两种最终布局只在东北角有差别，优质洒水器分别位于 (98, 41) 和 (99, 41)。需要调整西南角时，可以先看[比较对齐数前的四种布局](../results/compare.html#before-main-pressure-cost/A)。也可以在[坐标表](../results/tables/placements.csv)中筛选文件名 `main-pressure-cost`，再筛选“田外”。

如果现有布局都不合适，按[运行说明](RUN.md)用 `--reserve` 保留种植位置，或用 `--block` 删除被物品占用的格子。需要核对大批位置时，可以用 [IslandSurvey](../extras/IslandSurvey/README.md) 从当前存档导出地图。

## 地形数据从哪里来

[英文 Wiki](https://stardewvalleywiki.com/Ginger_Island#Island_West) 和 [中文 Wiki](https://zh.stardewvalleywiki.com/姜岛) 将通常可达的主农田记为 777 格，整个岛屿西部为 879 格。英文 [讨论页](https://stardewvalleywiki.com/Talk:Ginger_Island) 曾有玩家数出 776 格。下面的计算从地形数据中提取相连的耕地，再用另一张地图核对田界。

1. 从 [Stardew Planner 的地形数据目录](https://github.com/hpeinar/stardewplanner/tree/f6c8dd5fba513d78b95d491a8aa77d6532c55ee6/public/planner/js/data/layer-information) 读取旧版可耕地数据。旧数据有 1714 格，也把部分海滩算在内。从 (81,56) 出发，只沿上下左右相连的可耕格搜索，得到 777 格。最左和最右的 X 分别为 56 和 99，最上和最下的 Y 分别为 42 和 72。
2. 用 [Stardew Valley Database 的 Island_W](https://stardew.gs/maps/island-w/) 页面的 1.6.15.24356 地图核对。原图为 1760×1760 像素，每一格占 16×16 像素。通过两座桥和农舍对齐坐标，再核对田界。图片只能看出地表外观，不能确认一格是否允许种植或放置物品。
3. 从每格耕地向四周延伸三格，包括对角线。共有 1298 个格子有可能放设备并浇到这片田。将这些位置与旧版可用空地取交集，再排除水面。比如 (56,65) 在旧数据中属于空地，实际上落在水面。若保留这个位置，不加压时可算出能种 750 格的布局，但其中一台洒水器需要放在水里。
4. 排除桥面、农舍墙面和东侧林缘存疑的位置。最后留下 1080 个位置，含田外 303 个。其中 998 个位置距耕地最多两格，另外 82 个距耕地三格，只有加压铱制可以从这里浇到作物。

为便于复查，筛选水面时使用同一张图和同一条规则。对每个 16×16 像素块，统计红色分量小于 100、绿色大于 60、蓝色大于 95 的像素。超过 100 个就排除该格。这组阈值只针对上面的固定图片。另排除 (100,66)、(100,68)，以及 X 在 74 至 80 且 Y 不大于 40 的墙面范围、X 不小于 101 且 Y 不小于 43 的林缘范围。全部条件见 [rebuild_maps.py](../tools/rebuild_maps.py)。

## 为什么种植和摆放要分开判断

能走过去的地方可能禁止放物品，能锄地的地方也可能不允许种普通作物。下表列出我们查阅的 [1.6 系列公开反编译代码](https://github.com/Dannode36/StardewValleyDecompiled/tree/5225ef409e42a6159a82cf81200bf6eb315c9961) 及对应规则。

|操作|游戏如何判断|
|---|---|
|锄地|[Hoe.DoFunction](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley.Tools/Hoe.cs) 检查 Back 层的 Diggable、通行性和占用情况。|
|播种|[IslandWest.CanPlantSeedsHere](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley.Locations/IslandWest.cs#L60-L68) 对底图图块集有额外限制，随后才检查一般播种规则。仅可锄地并不能保证可以种普通作物。|
|设备放置|[Object.canBePlacedHere](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/Object.cs#L5583-L5773) 对普通设备调用 [GameLocation.CanItemBePlacedHere](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/GameLocation.cs#L7103-L7147)。还要检查 [isTilePlaceable](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/GameLocation.cs#L7328-L7354)、水面、NoFurniture、障碍物、已有作物和地点限制。能走过的地方也可能不能摆放。|
|喷水限制|[Object.placementAction](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/Object.cs#L5990-L6025) 对中心检查 NoSprinklers。[ApplySprinkler 与 GetSprinklerTiles](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/Object.cs#L1575-L1694) 还在目标处检查地块。初级洒水器只浇上下左右四格。优质和铱制按方形枚举，中心有设备，不能计作作物。|
|加压喷头|[Pressure Nozzle](https://stardewvalleywiki.com/Pressure_Nozzle) 与 [Iridium Sprinkler](https://stardewvalleywiki.com/Iridium_Sprinkler) 给出装备后的范围。[GetModifiedRadiusForSprinkler](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley/Object.cs#L5976-L6000) 对喷头物品 915 将半径加一。对铱制而言，半径从 2 增至 3，完整范围 7×7，扣除中心为 48。这里仅加入带喷头的铱制设备。|
|固定设施|[IslandWest.ApplyFarmHouseRestore](https://github.com/Dannode36/StardewValleyDecompiled/blob/5225ef409e42a6159a82cf81200bf6eb315c9961/Stardew%20Valley/StardewValley.Locations/IslandWest.cs#L416-L442) 描述修复农舍、信箱、出货箱等地图覆盖。农舍修复后，门前和相邻位置要按更新后的地图判断。|

## 其他地图分别检查什么

| 地图 | 与主图的差别 |
|---|---|
| inside-only | 所有设备都要摆在耕地里。 |
| door-clear | 预留 X 为 77、Y 从 41 到 43 的三格。 |
| bound-land | 允许在田边更多陆地上摆放，检验能否多种作物。 |
| bound-bridges | 在上一张图上再开放八格桥面。这两张地图都用来检验边界条件，部分位置可能无法摆放设备或妨碍通行。 |
| extended | 增加西岸 93 格与北部 7 格，共 877 格。所有区域同时求解，避免边界附近的设备互相重叠。 |

[1.6 版论坛的截图与讨论](https://forums.stardewvalley.net/threads/no-big-deal-but.32330/) 记录了西岸地块的变化。我们逐格比较西岸与主田的地表图像，留下 93 格，排除了四个坡边位置 (53,64)、(56,61)、(58,56)、(61,53)。北部包括鹦鹉特快前的五格，以及 (39,24) 和 (88,14) 两处金核桃位置。百科所列全岛西部总数为 879 格。吊桥附近另两格的位置还没有确认，扩展图未计入这两格。扩展图的结果只针对已列出的 877 格。

[姜岛地形资料](https://stardewvalleywiki.com/Ginger_Island#Island_West)分别列出河西连片的 51 格、池塘周围的 42 格和老虎史莱姆树林的一格隐藏地块。扩展地图的西岸共 93 格，取前两项之和。隐藏格 (39, 24) 已计入北部等零散区域的 7 格中。

## 论文引用的玩家布局

[eveonemoon 的方案](https://www.xiaohongshu.com/discovery/item/6a6f0290000000002701cc98)使用 44 台洒水器，种植 741 格。[箱子 -u- 的方案](https://www.xiaohongshu.com/discovery/item/69fe8142000000001e00c642)使用 12 台加压铱制洒水器、7 台铱制洒水器和 85 块顶级保湿土壤，种植 762 格。

## 从原始资料重新生成地图

通常可以直接使用 [data](../data/) 中的输入文件。要核对源数据和筛选规则，可在项目根目录执行以下命令。第三条会比较重建的地图与结果文件中保存的地图。

```bash
python3 -m pip install -r requirements.txt
python3 tools/rebuild_maps.py --cache sources --out reconstructed
python3 tools/check.py results/plans/main-pressure.json --map reconstructed/main.json --strict --expect-pressure on
```

首次运行需要下载原始资料。也可以预先把 old_tillable.json、old_accessible.json 与 ginger.webp 放入 sources。脚本会检查三份资料的 SHA-256，内容发生变化时会停止并报告。
