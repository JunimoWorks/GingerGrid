# 从存档导出姜岛农场的可用位置

如果只是个别位置被占用，按[运行说明](../../docs/RUN.md)修改地图即可。当农舍、道路、作物或设备占用了多处位置时，可以用 IslandSurvey 一次检查岛屿西部的地块。这个可选的 SMAPI 模组读取当前位置并导出 JSON，不会放置物品或写入存档。

## 导出当前地图

1. 在装有游戏和 SMAPI 的电脑上安装能编译 .NET 6 项目的 SDK。按 [SMAPI 开发指南](https://stardewvalleywiki.com/Modding:Modder_Guide/Get_Started) 设置游戏路径。在本目录运行 `dotnet build -c Release`。如果找不到游戏，可以在命令后加 `-p:GamePath="游戏所在目录"`。
2. 把构建生成的模组压缩包解压到游戏的 `Mods` 目录。项目已关闭自动部署。通过 SMAPI 启动游戏并前往岛屿西部室外。
3. 模组按当前占用情况检查。想为下次种植重新规划时，先在游戏内收获作物，移走准备重新摆放的设备。要保留的建筑和物品可以留在原位。
4. 在 SMAPI 控制台输入 `gingergrid_survey`。控制台会显示导出路径。将模组目录下新生成的 `survey-日期-时间-毫秒.json` 复制到 GingerGrid 根目录，并把副本命名为 `survey.json`。

## 将存档和主农田地图对照

完成[求解器编译](../../docs/RUN.md)后，在 GingerGrid 根目录运行下列命令。这个例子允许加压，不用保湿土壤，优先降低材料成本。

```bash
python3 tools/adapt.py data/main.json checked.json --survey survey.json
./build/gingergrid checked.json checked-plan.json --pressure --min-cost --all-optima
python3 tools/check.py checked-plan.json --map checked.json
python3 tools/draw.py checked-plan.json checked-plan --html
```

第一条命令列出少了哪些耕地、哪些位置不能再放设备，以及存档中额外找到的耕地。默认只保留参考地图和存档都允许的格子。最后打开 `checked-plan.html` 查看布局。

若要采用窗口内所有实测可放设备的位置，在第一条命令中加入 `--all-survey-sites`。作物仍限于参考农田。留给通道的格子可以用 `--reserve X Y` 单独排除。

## 如何理解导出结果

模组用防风草种子检查播种条件，用铱制洒水器检查设备能否放置，并把结果用于全部四种型号。检查时跳过玩家和角色的临时占位，也不会替玩家寻找走到设备旁的路线。改变种植或放置规则的其他模组可能影响结果，摆放前请核对田边和门口。

本次发布没有使用游戏程序集编译该模组，也未用实际存档测试。主项目的求解与绘图可以直接使用随附的地图。
