# 发布资料检查结果

检查日期：2026-12-02；方式：GitHub API 读取；主分支提交：`f0417ed15af808c52c6922a40917d84efb2b334b`。

| 检查项 | 实际结果 |
| --- | --- |
| `v0.1.0-alpha.7` 标签 | 存在，为附注标签，指向提交 `a777c2c22392333698b3666443a8df6f63d3f6ce`。 |
| 主分支 PPT | 存在：`AlphaSprint/PPT/报时鸟-Alpha冲刺答辩-v0.1.0-alpha.7.pptx`；文件名版本与标签一致，未检查幻灯片内容。 |
| 文档目录 | 主分支树中没有 `AlphaSprint/docs/`；另有 `DeskBird/docs/`。 |
| 发布说明目录 | `AlphaSprint/releases/` 存在，包含 alpha.1 至 alpha.7 的发布说明。 |
| 版本和测试数 | 根 README 写当前版本 `v0.1.0-alpha.7`，并写验收脚本执行 71 项；alpha.7 发布说明写 58 项自动测试通过。两处数字不同，可能对应不同时间，尚未运行测试或核实差异原因。 |
| README | 根目录 `README.md` 可通过 API 读取。 |
| Vlog | 主分支树中存在 `AlphaSprint/vlog/报时鸟-Alpha冲刺Vlog.mp4`；未播放核验。 |
| 发布说明 | `AlphaSprint/releases/release-notes-v0.1.0-alpha.7.md` 可通过 API 读取；GitHub Release 按该标签查询返回 404，仓库文件形式的发布说明仍存在。 |
| 个人交付目录 | 此次读取的主分支树没有 `AlphaSprint/contributions/`，本地有个人模板；提交时需新建对应路径。 |

上述文件存在性依据 Git 树或 API；标签与路径截图见 evidence/。本人表示检查结果均已确认；本记录没有补充 PPT 内容、Vlog 播放或测试执行的独立证据，也未说明测试数量差异的原因。


