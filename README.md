# 软件工程课程作业仓库

本仓库按作业阶段整理代码、设计文档、演示材料和版本发布记录。

| 目录 | 内容 |
| --- | --- |
| `3124004477/` | 第一次个人编程作业：论文查重 |
| `PairProject/` | 结对项目：小学四则运算题目生成与批改 |
| `AgentProject/` | 小组作业：能说会做的办公小助手 |
| `DeskBird/` | 团队项目第一次作业：团队展示、选题、需求分析 |
| `DeskBirdDesign/` | 团队项目第二次作业：原型设计、系统设计与数据库设计 |
| `DeskBirdApp/` | 团队项目第三次作业：当前可运行系统 |
| `AlphaSprint/` | Alpha 冲刺 PPT、Vlog 和版本发布说明 |
| `AlphaSprint/releases/` | 各版本发布说明 |
| `BetaSprint/` | Beta 冲刺 PPT、协作记录、成员体会、测试与界面截图 |

团队项目“报时鸟（DeskBird）”面向大学生，把对话、提醒、学习计划、专注训练、
知识复习和论文阅读组织成四个职责清楚的主入口。
对话通过统一 `study_hub` 工具读取和写入时间、知识、阅读数据。

当前版本：`v0.1.0-beta.1`

快速入口：

- 系统运行：`DeskBirdApp/README.md`
- Beta 发布会 PPT：`BetaSprint/PPT/报时鸟-Beta发布会答辩-v0.1.0-beta.1.pptx`
- Alpha Vlog：`AlphaSprint/vlog/报时鸟-Alpha冲刺Vlog.mp4`

## 系统运行流程

### 1. 环境

- Windows 10/11。
- Python 3.8 或更高版本。
- Chrome 或 Edge 浏览器。
- PDF 文档导入需要安装 `DeskBirdApp/requirements.txt`。

### 2. 获取仓库

```powershell
git clone https://github.com/Siruetto/liuhaobin.git
cd liuhaobin
```

### 3. 自动验收

```powershell
cd DeskBirdApp
.\安装依赖.bat
.\verify_alpha.ps1
```

验收脚本会执行 117 个自动化测试，并检查依赖、测试退出码、服务启动、对话 API、提醒事件、
时间域接口、知识域接口和阅读域接口。

### 4. 启动系统

```powershell
.\启动报时鸟.bat
```

浏览器访问 <http://127.0.0.1:8765/>。

系统只需要 Python 3.8+ 和本机浏览器，不需要 Node.js、npm、MySQL 或
Redis。大模型 API Key 是可选配置，没有 Key 时仍可完成提醒、任务、复习卡、
课表、专注和本地 PDF 流程。

### 5. 建议演示流程

1. 在首页查看“今日学习教练”并点击一键写入时间任务。
2. 输入“提醒我明天 22:00 交软工作业”，在时间页确认入库。
3. 在时间页粘贴或导入自己的课表。
4. 查看提醒、完成或推迟提醒，并验证课程冲突检测。
5. 添加学习任务、考试并生成每日计划。
6. 开始专注，记录一次打断并继续。
7. 在知识页导入 PDF、PPTX 或 DOCX，生成分层复习卡。
8. 导入错题文档，查看薄弱知识点排名。
9. 在阅读页导入 PDF，体验预览、提问、翻译和动态阅读卡。
10. 删除不需要的数据，并点击“触发主动提醒演示”查看弹窗和语音。

大模型配置方法见 `DeskBirdApp/README.md`。没有 API Key 时系统自动使用离线规则。

### 6. 停止系统

```powershell
.\停止报时鸟.bat
```
