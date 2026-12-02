# 邓家俊 · 实际检查结果（result.md）

- 学号 / 姓名：3124004465 邓家俊
- 冲刺角色：PM / 测试
- 检查对象：报时鸟 DeskBird `v0.1.0-alpha.7`（tag `v0.1.0-alpha.7`，commit `a777c2c`）
- 检查日期：2026-12-02

## 0. 结论摘要

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 一键验收.bat 完整执行 | 执行 3 次，每次 **58 / 58 通过** | `01`、`05` 截图，`onekey-verify-2026-12-02.log` |
| 测试总数确认 | **58 个**（与 README「58 个自动化测试通过」一致） | 同上日志 `Ran 58 tests` |
| 补验收用例（要求 ≥10 条） | 设计并实跑 **15 条，15 / 15 通过** | `验收用例.md`、`acceptance_check.ps1` |
| 关键流程截图（要求 ≥3 张） | **10 张**（5 张验收控制台 + 5 张真实页面，其中 1 张为回切复检） | `evidence/01`～`10` |
| 发现问题 | 4 个（见第 5 节），均不影响本次验收结论 | 见第 5 节 |

一句话结论：**alpha.7 的一键验收链路可重复通过，58 个自动化测试全绿，15 条补充验收用例全绿；但验收脚本本身存在「测试失败也照样打印 Verification passed」的风险，建议 beta 前修复。**

## 1. 检查环境

| 项 | 值 |
| --- | --- |
| 操作系统 | Windows 10（10.0.19045） |
| Python | 3.14.3（`C:\Users\FOUR\AppData\Local\Programs\Python\Python314`） |
| PowerShell | 5.1.19041.6456 |
| 浏览器 | Google Chrome 158.0.8127.89 |
| 代码来源 | `git clone --depth 1 https://github.com/Siruetto/liuhaobin`，`git worktree` 检出 tag `v0.1.0-alpha.7` |
| 服务端口 | 一键验收自检 8766；补充验收用例 8788；页面截图演示 8791 |

> 环境说明：本机 Python 为 3.14，比项目开发时的版本新。新版 Python 默认打开 `ResourceWarning`，导致原始输出里混入大量 `unclosed database` 警告（第 5 节 P1）。

## 2. 一键验收.bat 实际执行

### 2.1 执行记录

| 次数 | 开始时间 | 结束时间 | 测试耗时 | 测试结果 | 自检结果 |
| --- | --- | --- | --- | --- | --- |
| 第 1 次 | 2026-12-02 10:51 左右 | 10:51:49（截图时间） | `Ran 58 tests in 10.459s` | OK（58/58） | `Verification passed` |
| 第 2 次 | 2026-12-02 10:59 左右 | 11:00:07 | `Ran 58 tests in 10.271s` | OK（58/58） | `Verification passed` |
| 第 3 次（出图用） | 2026-12-02 11:00:56 | 11:01:08 | `Ran 58 tests in 9.710s` | OK（58/58） | `Verification passed` |

- 命令：双击等价执行 `DeskBirdApp\一键验收.bat`（内部调用 `verify_alpha.ps1`）
- 三段式流程均正常：`[1/3] Running automated tests` → `[2/3] Starting the web app` → `[3/3] Checking the public API`
- 第 3 次为让截图可读，仅在启动时设置 `PYTHONWARNINGS=ignore::ResourceWarning`，**未改动任何代码或测试**

### 2.2 自检（[3/3]）实际通过的项目

| 自检项 | 预期 | 实测 |
| --- | --- | --- |
| 工具数 | 10 | 10 |
| 对话计算 | `1+1 → 2` | 2 |
| 首页 | HTTP 200 且含 `DeskBird` | HTTP 200 |
| 到期事件 | `/api/events` 有事件 | 有 |
| 冲突检测 | `2026-12-02 09:00` 与课表冲突 | 有冲突 |
| 学习域接口 | time / knowledge / reading 字段非空 | 全部非空 |

### 2.3 58 个测试逐条结果

以下为第 3 次运行日志的逐条结果（`onekey-verify-2026-12-02.log`），全部为 `ok`：

| # | 模块 | 测试方法 | 结果 |
| ---: | --- | --- | --- |
| 1 | test_conflict | test_conflict_between_imported_items | ok |
| 2 | test_conflict | test_course_conflict | ok |
| 3 | test_conflict | test_no_conflict | ok |
| 4 | test_conflict | test_reminder_conflict_and_suggestion | ok |
| 5 | test_integration | test_add_then_list_reminder | ok |
| 6 | test_integration | test_due_reminder_returns_notification | ok |
| 7 | test_integration | test_old_calculator_still_works | ok |
| 8 | test_integration | test_schedule_query | ok |
| 9 | test_integration | test_tool_count_stays_at_ten | ok |
| 10 | test_learning_domains | test_answer_card_schedules_next_review | ok |
| 11 | test_learning_domains | test_daily_plan_uses_urgent_tasks | ok |
| 12 | test_learning_domains | test_exam_generates_study_tasks | ok |
| 13 | test_learning_domains | test_focus_pauses_resumes_and_tracks_interruptions | ok |
| 14 | test_learning_domains | test_focus_rejects_a_second_active_session | ok |
| 15 | test_learning_domains | test_mistakes_and_wrong_cards_form_weak_points | ok |
| 16 | test_learning_domains | test_note_creates_summary_and_cards | ok |
| 17 | test_learning_domains | test_paper_outline | ok |
| 18 | test_learning_domains | test_rejects_empty_task | ok |
| 19 | test_notice_parser | test_parses_daily_statement | ok |
| 20 | test_notice_parser | test_parses_multiple_notices | ok |
| 21 | test_notice_parser | test_reports_unparsed_line | ok |
| 22 | test_reminder_parser | test_chinese_hour | ok |
| 23 | test_reminder_parser | test_daily | ok |
| 24 | test_reminder_parser | test_half_hour_from_now | ok |
| 25 | test_reminder_parser | test_hours_from_now | ok |
| 26 | test_reminder_parser | test_interval | ok |
| 27 | test_reminder_parser | test_minutes_from_now | ok |
| 28 | test_reminder_parser | test_non_reminder_is_not_parsed | ok |
| 29 | test_reminder_parser | test_past_time_without_date_moves_to_tomorrow | ok |
| 30 | test_reminder_parser | test_today_without_date | ok |
| 31 | test_reminder_parser | test_tomorrow_morning_shortcut | ok |
| 32 | test_reminder_parser | test_tomorrow_once | ok |
| 33 | test_reminder_parser | test_tonight_shortcut | ok |
| 34 | test_reminder_parser | test_weekday | ok |
| 35 | test_scheduler | test_add_and_reload | ok |
| 36 | test_scheduler | test_daily_reschedules_next_day | ok |
| 37 | test_scheduler | test_interval_requires_positive_minutes | ok |
| 38 | test_scheduler | test_interval_reschedules | ok |
| 39 | test_scheduler | test_invalid_repeat_type | ok |
| 40 | test_scheduler | test_once_fires_and_becomes_done | ok |
| 41 | test_scheduler | test_snooze | ok |
| 42 | test_web | test_chat_endpoint | ok |
| 43 | test_web | test_commit_notice_endpoint | ok |
| 44 | test_web | test_conflict_endpoint | ok |
| 45 | test_web | test_create_and_complete_reminder | ok |
| 46 | test_web | test_create_note_and_get_review_cards | ok |
| 47 | test_web | test_create_paper | ok |
| 48 | test_web | test_create_task_and_generate_plan | ok |
| 49 | test_web | test_domain_scripts_are_served | ok |
| 50 | test_web | test_due_event_is_returned_once | ok |
| 51 | test_web | test_focus_session_endpoints | ok |
| 52 | test_web | test_generate_exam_tasks | ok |
| 53 | test_web | test_index_is_served | ok |
| 54 | test_web | test_learning_domain_overviews | ok |
| 55 | test_web | test_mistake_endpoint_creates_weak_point | ok |
| 56 | test_web | test_parse_notice_endpoint | ok |
| 57 | test_web | test_status | ok |
| 58 | test_web | test_tools_are_ten | ok |

按模块汇总：

| 模块 | 用例数 | 通过 | 失败 | 覆盖内容 |
| --- | ---: | ---: | ---: | --- |
| test_conflict | 4 | 4 | 0 | 提醒冲突、课程冲突、顺延建议 |
| test_integration | 5 | 5 | 0 | 提醒全链路、到期通知、工具数保持 10 |
| test_learning_domains | 9 | 9 | 0 | 学习任务、每日计划、考试冲刺、专注、复习卡、错题与薄弱点、论文提纲 |
| test_notice_parser | 3 | 3 | 0 | 群通知拆分、未识别行上报 |
| test_reminder_parser | 13 | 13 | 0 | 「明天/今晚/半小时后/每 45 分钟/每周」等自然语言时间 |
| test_scheduler | 7 | 7 | 0 | once/daily/interval 重排、完成、推迟、非法参数 |
| test_web | 17 | 17 | 0 | 首页、状态、对话、提醒、导入、冲突、学习域、事件推送 |
| **合计** | **58** | **58** | **0** | — |

## 3. 补验收用例执行结果

- 用例文档：[`evidence/验收用例.md`](evidence/验收用例.md)（15 条，含操作步骤与预期）
- 可执行脚本：[`evidence/acceptance_check.ps1`](evidence/acceptance_check.ps1)
- 执行时间：2026-12-02 10:49:55 → 10:50:01，服务端口 8788，独立数据库

| 编号 | 功能面 | 结果 | 关键实测值 |
| --- | --- | --- | --- |
| C01 | 首页 | 通过 | HTTP 200，14195 字节 |
| C02 | 首页 | 通过 | version=0.1.0-alpha.7，tools=10 |
| C03 | 对话 | 通过 | reply=2，actions=1 |
| C04 | 提醒 | 通过 | pending=1，2026-12-03 09:00 |
| C05 | 周期提醒 | 通过 | repeat_type=daily |
| C06 | 周期提醒 | 通过 | repeat_interval=45 |
| C07 | 通知导入 | 通过 | items=3，unparsed=0 |
| C08 | 通知导入 | 通过 | created=3，errors=0 |
| C09 | 冲突 | 通过 | conflicts=2，建议 09:30 |
| C10 | 专注 | 通过 | 累计 3 秒，打断 1 次，completed |
| C11 | 复习卡 | 通过 | cards=3，interval_days=3 |
| C12 | 错题 | 通过 | topic=数据库-范式，status=open |
| C13 | 薄弱点 | 通过 | 2 条，命中 score=2 |
| C14 | 论文 | 通过 | queued→reading，outline 59 字 |
| C15 | 提醒推送 | 通过 | events=1 |

**15 / 15 通过，失败 0。**

## 4. 关键流程截图

| 文件 | 内容 | 能说明什么 |
| --- | --- | --- |
| `01-onekey-verify-start.png` | 一键验收控制台：开始时间 11:00:56、版本、58 条测试逐条 `ok` 的前半段 | 命令确实执行、版本正确、测试逐条跑过 |
| `05-onekey-verify-final.png` | 同一窗口后半段：`Ran 58 tests in 9.710s`、`OK`、`[2/3]`、`[3/3]`、`Verification passed`、结束时间 11:01:08 | 测试总数与最终结果、自检通过、起止时间 |
| `02/03/04-onekey-verify-*.png` | 与 `05` 同一屏的重复捕获 | 该次运行输出只占两屏，这三张与 `05` 内容相同，属冗余截图 |
| `06-ui-chat.png` | 对话页：4 条真实提醒（含每天/间隔/一次性标签）、距离下一件事 11:30 | 首页真实数据渲染正常 |
| `07-ui-time.png` | 时间页：待处理 4 / 已过期 0 / 已完成 0，提醒卡片、学习任务表单 | 时间域主页面与筛选正常 |
| `08-ui-knowledge.png` | 知识页：课程笔记 2 条、今日复习卡（含「显示答案」） | 笔记→复习卡自动生成可见 |
| `09-ui-reading.png` | 阅读页：2 篇论文、结构化提纲（研究问题/方法/结果）、待读/在读/已读 | 论文题录与提纲正常 |
| `10-ui-chat-check.png` | 从阅读页切回对话页后的再次截图 | 四个页面来回切换不串页、不白屏 |

## 5. 发现的问题

| 编号 | 问题 | 严重度 | 复现 | 建议 |
| --- | --- | --- | --- | --- |
| P1 | Python 3.14 下原始输出被 `ResourceWarning: unclosed database` 刷屏（723 行 vs 干净输出 79 行），`sqlite3.Connection` 在后台线程未关闭 | 低（不影响结果，影响可读性） | 不设 `PYTHONWARNINGS` 直接跑 `一键验收.bat` | 后台线程里用 `with` 或显式 `close()` 数据库连接 |
| P2 | `verify_alpha.ps1` **不检查测试退出码**：`python -m unittest` 失败后脚本仍继续，只要 API 自检通过就打印 `Verification passed` | 中（会把红灯报成绿灯） | 人为让任一测试失败再跑验收 | 在测试命令后加 `if ($LASTEXITCODE -ne 0) { throw "测试失败" }`，或在最后校验 `Ran N tests` 与 `OK` |
| P3 | 测试数量口径不一致：tag `v0.1.0-alpha.7` 为 **58 个**，`main` 已增至 **71 个**（新增 test_schedule 3、test_llm_features 2，integration/learning/web 各增加），而 README 与发布说明仍写 58 | 低（文档口径） | 分别在 tag 与 main 上跑 `unittest discover` | 发布说明写明「本版本 58 个测试」，或在 README 标注随分支变化 |
| P4 | `一键验收.bat` 结尾有 `pause`，无人值守/CI 场景会卡住 | 低 | 在无交互环境运行 | 增加 `if /i "%1"=="-y" goto :eof` 或改用 `start /wait` 形式 |

以上 4 个问题均未影响本次 58/58 与 15/15 的通过结论；P2 建议在进入 beta 前修复。

## 6. 测试边界（本次没有覆盖的部分）

1. **硬件联动未覆盖**：ESP32 相关能力在 README 中标注「尚未实现」，本次不涉及。
2. **真实大模型接口未覆盖**：本次全程 `offline` 模式，未配置 `.env` 中的在线密钥，未验证联网对话。
3. **语音能力未覆盖**：语音识别依赖浏览器 `SpeechRecognition`，本次未做语音输入验证，只验证了文字输入链路。
4. **跨天/长时间运行未覆盖**：到期提醒只用 `/api/demo` 验证了「几秒内触发」的即时链路，没有做「跨天自动重排」的实机等待（该逻辑由 `test_daily_reschedules_next_day` 单测覆盖）。
5. **并发与压力未覆盖**：单用户、单实例，未做多用户并发写库。
6. **其他平台未覆盖**：仅在 Windows 10 + Chrome 上验证，未验证 macOS / Linux / Firefox / Safari。
7. **页面截图范围**：只截了四个主页面的首屏；知识页的「错题本/薄弱知识点排名」在首屏之下，页面内滚动截图未能补拍（受本机权限限制），薄弱点结论以接口实测（C13）与单测（`test_mistakes_and_wrong_cards_form_weak_points`）为准。

## 7. 结论

- `v0.1.0-alpha.7` 的一键验收可重复执行，**58 个自动化测试 3 次运行全部通过**，自检链路（工具数、对话、首页、到期事件、冲突、学习域）全部通过。
- 补充的 **15 条验收用例 15/15 通过**，覆盖了提醒、周期提醒、通知导入、冲突、专注、复习卡、错题、薄弱点、论文 9 个要求功能面。
- 建议：修复 P2（测试退出码校验）后进入下一阶段；P1/P3/P4 属可排期优化项。
