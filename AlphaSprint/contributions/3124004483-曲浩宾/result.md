# Alpha Sprint 文档检查结果

- 姓名：曲浩宾
- 学号：3124004483
- 检查日期：2026-12-02
- 检查时间：17:09—17:19（Asia/Shanghai）
- 检查基线：GitHub `main` 提交 `d78c4dc9d03c29e232663d81b7892c34b526eaf9`
- 检查方式：GitHub 网页、公开仓库 API 和 Raw 文件只读核对

## 检查结论

本次对 README、需求文档、Alpha 发布说明、PPT、Vlog、相对链接和四个主入口进行了检查。当前 `main` 的版本与测试口径已经推进到 `v0.1.0-alpha.9` 和 94 个自动化测试；群任务中写的 `v0.1.0-alpha.7` 和 58 个测试属于较早的检查基线，不能据此把当前文档改回旧值。

关键文档和当前交付文件的路径均可访问，11 份关键 Markdown 文档中的相对链接未发现失效项。需要关注的问题是：alpha.8 发布说明仍声明一份当前主分支已不存在的 alpha.8 PPT；此外，AlphaSprint 目录没有自己的 `README.md` 或 `docs/`，相关需求文档实际位于 `DeskBird/docs/`。

## 逐项结果

| 检查项 | 实际结果 | 结论 |
| --- | --- | --- |
| 根 README | `README.md` 存在，包含仓库目录说明、当前版本、系统运行流程和快速入口。 | 通过 |
| docs 路径 | `DeskBird/docs/` 存在，包含团队展示、选题报告、需求分析和图片资源；没有 `AlphaSprint/docs/`。 | 路径有效；目录约定需说明 |
| releases 路径 | `AlphaSprint/releases/` 存在，alpha.1 至 alpha.9 共 9 份发布说明均可访问。 | 通过 |
| PPT 路径 | `AlphaSprint/PPT/报时鸟-Alpha冲刺答辩-v0.1.0-alpha.9.pptx` 存在，根 README 引用路径一致。 | 通过 |
| Vlog 路径 | `AlphaSprint/vlog/报时鸟-Alpha冲刺Vlog.mp4` 存在，根 README 引用路径一致。 | 通过 |
| 当前版本号 | 根 README 写 `v0.1.0-alpha.9`，当前 PPT 文件名和 alpha.9 发布说明也使用同一版本。 | 通过 |
| 测试数 | 根 README、应用 README、alpha.8 和 alpha.9 发布说明均写 94 个自动化测试。 | 当前基线一致 |
| 历史版本 | alpha.1—alpha.9 的发布说明均以对应版本号命名；alpha.7 记录 58 个测试，是已发布历史快照。 | 通过 |
| 相对链接 | 检查根 README、DeskBird 文档、应用 README、个人前台说明及 9 份发布说明，未发现 Markdown 相对链接失效。 | 通过 |
| 历史 PPT 引用 | alpha.8 发布说明写有 `AlphaSprint/PPT/报时鸟-Alpha冲刺答辩-v0.1.0-alpha.8.pptx`，当前主分支不存在该文件。 | 需修订 |
| 四个主入口 | 网页入口为“对话、时间、知识、阅读”：对话负责统一发起和跨域读写，时间负责提醒、课表、任务、专注和考试，知识负责笔记、复习卡、错题和薄弱点，阅读负责论文 PDF 与阅读卡。 | 未发现职责重复 |

## 发现的问题

1. **群任务检查基线已过期。** 任务要求核对 alpha.7/58，但本次检查时 `main` 已到 alpha.9/94。建议群公告和成员检查说明先确认检查 commit，再使用对应版本号和测试数。
2. **alpha.8 发布说明存在失效交付路径。** 当前 `AlphaSprint/PPT/` 只保留 alpha.9 PPT。建议补回 alpha.8 PPT，或在 alpha.8 发布说明中注明该历史文件未保留并删除当前主分支可访问性暗示。
3. **AlphaSprint 文档目录结构与字面描述不同。** 当前没有 `AlphaSprint/docs/`，需求文档在 `DeskBird/docs/`。建议在 AlphaSprint 目录新增简短 README，集中列出 README、docs、releases、PPT、Vlog 和 contributions 的实际入口。
4. **四个主入口未见结构性职责重复。** 知识域可导入 PDF 课件，阅读域负责论文 PDF，两者都接触 PDF，但目的和数据对象不同；对话可通过 `study_hub` 写入时间域，属于明确的跨域协作，不是重复入口。该边界已有根 README 和 alpha.9 发布说明描述。

## 交叉核对

刘俊宁此前基于 `f0417ed` 的检查记录对应 alpha.7 和 58 个测试；本次 `main` 已更新到 `d78c4dc`，根 README、应用 README 和 alpha.9 发布说明同步改为 alpha.9/94。该差异说明检查结果必须绑定提交基线。根 README 和 alpha.9 发布说明中关于 `study_hub`、四个主入口和 94 个测试的表述一致。

## 证据

- [根 README 当前版本与快速入口](evidence/01-readme-current-version.png)
- [PPT 目录与当前文件](evidence/02-ppt-path-version.png)
- [alpha.1—alpha.9 发布说明目录](evidence/03-release-notes.png)
- [四个主入口定义](evidence/04-four-main-entries.png)
- [证据说明](evidence/README.md)
