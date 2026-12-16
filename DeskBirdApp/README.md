# 报时鸟 App（Beta 版）

当前版本：`0.1.0-beta.1`

本目录复用 `AgentProject`，并把提醒、任务、知识复习、阅读和今日学习教练接入同一套可运行系统：

```text
数据导入 -> 跨域学习教练 -> 时间任务 -> 到点主动提醒
```

保留上一版的四个核心模块，不复制、不改写：

- `Agent`
- `Planner`
- `ToolBox`
- `Memory`

本阶段新增：

- `reminder_scheduler.py`：提醒存储、到期扫描、once/daily/interval 重排；
- `reminder_planner.py`：识别常见提醒说法，其余请求交回上一版规划器；
- `notice_parser.py`：把一段群通知拆成多条待确认提醒；
- `conflict.py`：检查课程与已有提醒冲突，并建议可用时间；
- `schedule.py`：课表存储、文本导入、自然语言查询和冲突检测数据源；
- `input_normalizer.py`：归一化全角数字、括号和中文序号；
- `llm_features.py`：可选的模型辅助提醒解析、笔记分析和论文提纲；
- `time_hub.py`：学习任务、每日计划、考试冲刺和专注训练；
- `knowledge_hub.py`：课程笔记、摘要、复习卡、错题本和薄弱知识点；
- `content_importer.py`：PPTX、DOCX、TXT、MD 与 PDF 的本地文字提取；
- `reading_hub.py`：论文题录、PDF 文件、阅读状态、问答记录和动态阅读卡；
- `study_common.py`：三个学习域共用的数据库连接与文本分析工具；
- `study_tool.py`：让对话统一读取课表、任务、考试、薄弱点、课程资料和论文，并可写入任务与提醒；
- `study_coach.py`：跨域今日学习教练，合并任务、考试、薄弱点、到期卡和论文，并可一键写入时间任务；
- `reminder_toolbox.py`：在原有 9 个工具上增加统一学习域工具，工具总数保持 10；
- `web_server.py`：REST API、到期事件推送和后台值守线程；
- `web/`：真实可交互网页，支持文字、浏览器语音、提醒面板和主动弹窗；
- `app.py`：命令行入口与值守扫描。

## 运行

在仓库根目录执行：

```powershell
python DeskBirdApp/app.py "提醒我 明天 22:00 交软工作业"
python DeskBirdApp/app.py "每天 21:00 提醒背单词"
python DeskBirdApp/app.py "每 45 分钟提醒我起来喝水"
python DeskBirdApp/app.py "查看提醒"
python DeskBirdApp/app.py --tick
python DeskBirdApp/app.py --watch 5
```

不带消息时进入交互模式。`--watch 5` 表示每 5 秒检查一次到期提醒。

## 网页运行

首次运行时先双击 `安装依赖.bat`，再双击 `启动报时鸟.bat`。脚本会启动服务并打开浏览器。

浏览器打开 <http://127.0.0.1:8765>。网页支持：

- 自然语言对话，后台工具按需调用；
- 今日学习教练：展示优先级依据，并支持幂等写入时间任务；
- 课表查询；
- 一次性、每日、固定间隔提醒；
- 提醒完成与 10 分钟推迟；
- 到期主动弹窗和语音播报；
- 浏览器中文连续语音识别：5 个候选择优、实时显示中间结果、可校对后发送，并区分麦克风权限、设备、网络和无语音错误；
- 提醒中心按待处理、逾期、全部和已完成筛选；
- 粘贴一段群通知，自动识别多件事并批量加入；
- 在时间页导入自己的 TXT/CSV 课表，课表查询和冲突检测使用同一份数据；
- 新增提醒时检测课程/提醒冲突并给出顺延时间；
- 时间域：提醒协同、今日分段计划、学习任务、考试冲刺和专注训练；
- 知识域：课程笔记摘要、间隔复习卡、错题本和薄弱知识点；
- 知识域：上传 PPTX/DOCX 后生成“重点、一般、了解”分层复习卡；
- 知识域：从已有错题文档批量提取题目、错误答案、正确答案和解析；
- 阅读域：上传 PDF、内嵌原文预览、DeepSeek 论文问答和划选原文翻译；
- 阅读域：问答后自动更新结构化阅读卡，并保存论文对话记录；
- 所有用户数据统一提供轻量删除按钮和站内二次确认；
- 成功、警告和错误使用不同提示样式；提交期间按钮自动禁用，避免重复创建；
- 窄屏下保留四个中文入口，长弹窗可滚动，多条到期提醒按队列逐个显示；
- 删除考试会清理其生成的冲刺任务，删除论文会清理本地 PDF 与问答记录；
- 支持清空对话历史和课表，完成的学习任务与专注记录也可以删除；
- “触发主动提醒演示”按钮。

聊天记录会保存到 `data/memory.json`，刷新页面后会恢复最近 20 轮对话。

停止服务时双击 `停止报时鸟.bat`。

PDF 预览和文字提取使用 `pypdf`，图片型页面使用 `PyMuPDF` 渲染和
`RapidOCR` 识别，OOXML 使用安全的 `defusedxml` 解析。首次运行前在
`DeskBirdApp` 目录执行：

```powershell
python -m pip install -r requirements.txt
```

## 课程资料与论文导入

知识域支持 `.pdf`、新版 `.pptx`、`.docx`、`.txt` 和 `.md`：

- 课程材料会生成摘要、关键词、重点、非重点和带重要度原因的复习卡；
- 没有文字层的图片型 PDF 会自动在本机运行 OCR，再把提取文本交给 DeepSeek；
- 错题文档只提取材料中明确存在的题目与答案，不会把普通正文当作错题；
- 旧版 `.doc`、`.ppt` 需要先另存为新版格式；
- 图片型扫描件没有 OCR，无法直接提取文字。

阅读域支持 `.pdf`：

- PDF 原文件保存在本机 `data/papers/`，不会提交 Git；
- 左侧预览原 PDF，右侧可提问、翻译选中原文和查看动态阅读卡；
- 论文问答会保存最近记录，并把有效的新理解合并到阅读卡；
- 扫描型 PDF 可以预览，但如果没有文字层，模型问答和自动提纲不可用。

## 导入课表

打开“时间”页面，在“我的课表”中粘贴文本或选择 TXT/CSV 文件。每行支持两种格式：

```text
周一 08:30-10:00 软件工程 @博学楼302
周一,08:30,10:00,软件工程,博学楼302
```

保存后：

- “明天有什么课”等自然语言查询会读取新课程；
- 新建提醒时的课程冲突检测会使用新课程；
- 点击“恢复示例课表”可以恢复默认演示数据。

课表保存在 `data/schedule.json`，不会提交 Git。

## 配置大模型

系统支持任何兼容 OpenAI Chat Completions 与 function calling 的接口。

1. 复制配置模板：

```powershell
Copy-Item .env.example .env
```

2. 编辑 `.env`：

```text
DESKBIRD_LLM_API_KEY=你的Key
DESKBIRD_LLM_BASE_URL=https://api.openai.com/v1
DESKBIRD_LLM_MODEL=gpt-4o-mini
```

3. 重启 `启动报时鸟.bat`。

配置成功后，页面左上角显示“大模型 · 模型名”；没有 API Key 或调用失败时继续使用离线规则。

国内 OpenAI 兼容服务可以按控制台提供的信息填写。免费额度、免费模型和地区政策会调整，以下只作为配置格式参考：

| 平台 | Base URL 示例 | 模型示例 | 说明 |
| --- | --- | --- | --- |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-flash` | 接口模型 ID 示例；通常为低价付费，需确认账户额度 |
| 阿里云百炼 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` | 新用户常有免费额度，以控制台为准 |
| 智谱开放平台 | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` | 部分轻量模型曾有免费方案，以控制台为准 |
| 硅基流动 | `https://api.siliconflow.cn/v1` | `Qwen/Qwen2.5-7B-Instruct` | 部分开源模型提供免费额度，以控制台为准 |

API Key 只写入本机 `.env`，不要提交 GitHub。模型返回的内容会经过本地格式校验；模型不可用时自动回退到本地规则。

## 测试

```powershell
python -m unittest discover -s DeskBirdApp/tests -t DeskBirdApp -v
.\DeskBirdApp\verify_alpha.ps1
```

也可以直接双击 `一键验收.bat`。

## 当前范围

已验证：

- 一次性、每日、固定间隔提醒；
- 提醒持久化、完成、推迟；
- 后台工具仍可在对话中调用；
- 对话中的工具调用仍可用，但不提供无交互的工具列表页；
- 到期事件可触发弹窗与语音；
- 117 个自动化测试通过，包含今日学习教练、非法输入、超长文本、资源上限、过去考试、负推迟、
  未知论文问答和并发专注冲突等边界用例。

尚未实现：

- ESP32 硬件联动（等核心功能稳定后再接入）；
- 云端部署与大模型接口现场联调；
- 14 天冲刺的团队成员原始视频和亲笔过程材料。
