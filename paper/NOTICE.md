# 论文模板、字体和数据来源

## 论文格式

中英文稿按 [DAC 2027 研究论文要求](https://dac.com/2027/program/research-manuscript-submissions)排版。项目随附 Michael Shell 编写的 IEEEtran.cls 1.8b 和 IEEEtran.bst 1.14，两个文件均未修改。[CTAN 发行包](https://mirrors.ctan.org/macros/latex/contrib/IEEEtran.zip)保存在 [vendor/IEEEtran.zip](vendor/IEEEtran.zip)，内含使用说明、示例和 [LaTeX Project Public License](https://www.latex-project.org/lppl/) 许可信息。

## 正文和插图字体

中文正文使用 Ginger Song。它由 Google 的 [Noto Serif SC](https://github.com/google/fonts/tree/main/ofl/notoserifsc) 可变 TrueType 字体通过 FontTools 生成。项目保留常用汉字、论文用字和标点，分别将常规体与粗体的字重固定为 400 和 700，并修改字体名称。原字体版权归 Google 所有，两份字体均遵循 [SIL Open Font License 1.1](fonts/OFL.txt)。

西文正文由 TeX 环境提供 TeX Gyre Termes。矢量插图嵌入所需的 Liberation Sans 字形。重绘插图需要本机安装相应字体，具体步骤见[论文编译说明](README.md)。

## 数据和引用

表 I 与项目的[主农田地图](../data/main.json)使用相同的地形。输入根据 Stardew Planner 数据生成，适用 [Apache 2.0 许可](../third_party/planner-LICENSE.txt)。[地形说明](../docs/TERRAIN.md)列出了地图版本和农田边界的确定方法。

[参考文献](references.bib)收录了游戏资料、两份玩家布局、优化方法和求解器文献。两篇小红书笔记的引文保留作者与原文链接，方括号中的英文为内容说明。论文表格和插图使用项目自身计算的结果。

实验使用 [HiGHS 1.12.0](../third_party/HiGHS-LICENSE.txt) 和 [nlohmann/json 3.12.0](../third_party/nlohmann/LICENSE.MIT)。项目所用其他资料与软件的授权见[来源与许可](../THIRD_PARTY.md)。
