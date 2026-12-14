# 项目使用的资料和第三方软件

GingerGrid 是用于分析《星露谷物语》农场布局的非官方工具。下表列出项目随附的第三方文件、用途和许可。

| 组件 | 用途与版本 | 随附文件与许可 |
|---|---|---|
| [HiGHS 1.12.0](https://github.com/ERGO-Code/HiGHS/releases/tag/v1.12.0) | 求解线性规划和混合整数规划。CMake 在构建前核对源码包的 SHA-256。 | [源码包](third_party/HiGHS-1.12.0.tar.gz)、[MIT 许可](third_party/HiGHS-LICENSE.txt)。[上游归档](https://codeload.github.com/ERGO-Code/HiGHS/tar.gz/refs/tags/v1.12.0)中保留了各项依赖的版权与许可。 |
| [nlohmann/json 3.12.0](https://github.com/nlohmann/json/releases/tag/v3.12.0) | 读写输入地图和布局结果。 | [头文件目录](third_party/nlohmann/)、[MIT 许可](third_party/nlohmann/LICENSE.MIT)。 |
| [Stardew Planner](https://github.com/hpeinar/stardewplanner) | 根据 Henrik Peinar 等人发布的 accessible 和 tillable 数据提取主农田、排除水面并生成不同边界条件的地图。 | [输入地图](data/)、[Apache 2.0 许可](third_party/planner-LICENSE.txt)。 |
| 论文模板与字体 | IEEEtran 文档类和参考文献样式、中文字体、插图字体。 | 版本、字体改动及许可见[论文来源说明](paper/NOTICE.md)。 |

[Stardew Valley Database 的岛屿西部地图](https://stardew.gs/maps/island-w/)用于识别水面和核对田界，处理方法见[地形说明](docs/TERRAIN.md)。游戏名称和地图美术归相应权利人所有。发布包未包含原始地图图片、游戏代码或游戏程序集。

生成 PNG 和重建地图时使用 [resvg-py](https://pypi.org/project/resvg-py/) 与 [Pillow](https://pypi.org/project/Pillow/)。[存档导出模组](extras/IslandSurvey/README.md)使用 [Pathoschild.Stardew.ModBuildConfig 4.4.0](https://www.nuget.org/packages/Pathoschild.Stardew.ModBuildConfig/4.4.0)。这些可选依赖由相应的包管理器安装。
