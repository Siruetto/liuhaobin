"""在上一版工具注册表上增加提醒工具。"""

import os

from bootstrap import ensure_agent_project_on_path

ensure_agent_project_on_path()

from study_tool import run_study_tool  # noqa: E402
from tools import LocalToolBox, ToolError  # noqa: E402


EXTRA_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "study_hub",
            "description": (
                "统一访问课表、学习任务、考试、薄弱知识点、课程资料与复习卡、"
                "阅读域论文，并可把计划写入任务或提醒。用户询问导入的论文、"
                "薄弱点、笔记或时间清单时必须使用此工具，不能只看 workspace 文件。"
                "用户给出论文编号、要求总结具体论文或查看阅读卡时，必须使用 "
                "action=paper 并传入 paper_id。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "overview",
                            "schedule",
                            "weak_points",
                            "review_cards",
                            "notes",
                            "papers",
                            "paper",
                            "tasks",
                            "exams",
                            "today_plan",
                            "apply_today_plan",
                            "add_tasks",
                            "add_reminders",
                        ],
                        "description": "要执行的学习域操作",
                    },
                    "day": {
                        "type": "string",
                        "description": "today、tomorrow 或 周一/周二等",
                    },
                    "query": {
                        "type": "string",
                        "description": "课程资料或论文的标题、课程、关键词",
                    },
                    "paper_id": {
                        "type": "integer",
                        "description": "阅读域中的论文编号；具体论文问答必须传此参数",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["pending", "done", "all"],
                        "description": "任务状态筛选",
                    },
                    "tasks": {
                        "type": "array",
                        "description": "批量加入时间域的任务",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "course": {"type": "string"},
                                "due_at": {
                                    "type": "string",
                                    "description": "YYYY-MM-DD HH:MM",
                                },
                                "estimated_minutes": {"type": "integer"},
                                "priority": {
                                    "type": "integer",
                                    "description": "1 高、2 中、3 低",
                                },
                            },
                            "required": ["title", "due_at"],
                        },
                    },
                    "reminders": {
                        "type": "array",
                        "description": "批量加入提醒",
                        "items": {
                            "type": "object",
                            "properties": {
                                "content": {"type": "string"},
                                "remind_at": {
                                    "type": "string",
                                    "description": "YYYY-MM-DD HH:MM",
                                },
                                "repeat_type": {
                                    "type": "string",
                                    "enum": ["once", "daily", "interval"],
                                },
                                "repeat_interval": {"type": "integer"},
                            },
                            "required": ["content", "remind_at"],
                        },
                    },
                },
                "required": ["action"],
            },
        },
    }
]


class ReminderToolBox:
    """原有九个工具加统一学习域工具共十个。"""

    def __init__(self, scheduler, base=None, schedule_store=None):
        self.scheduler = scheduler
        self.base = base or LocalToolBox(
            todo_file=os.path.join(
                os.path.dirname(os.path.abspath(scheduler.db_path)),
                "todos.json",
            )
        )
        self.schedule_store = schedule_store
        self.time_store = None
        self.knowledge_store = None
        self.reading_store = None
        self.clock = None

    def schemas(self):
        return self.base.schemas() + EXTRA_TOOLS

    def mcp_schemas(self):
        return [
            {
                "name": item["function"]["name"],
                "description": item["function"]["description"],
                "inputSchema": item["function"]["parameters"],
            }
            for item in EXTRA_TOOLS
        ]

    def call(self, name, arguments=None):
        arguments = arguments or {}
        try:
            if name == "reminder_add":
                reminder = self.scheduler.add(
                    arguments.get("content"),
                    arguments.get("remind_at"),
                    arguments.get("repeat_type", "once"),
                    arguments.get("repeat_interval", 0),
                )
                return "已记下提醒 #{}: {}（{}，{}）".format(
                    reminder["reminder_id"],
                    reminder["content"],
                    reminder["remind_at"],
                    reminder["repeat_type"],
                )
            if name == "reminder_list":
                return self._list_text()
            if name == "reminder_done":
                reminder_id = int(arguments["reminder_id"])
                if not self.scheduler.mark_done(reminder_id):
                    raise ToolError("没有找到提醒 #{}".format(reminder_id))
                return "提醒 #{} 已标记完成。".format(reminder_id)
            if name == "reminder_snooze":
                reminder_id = int(arguments["reminder_id"])
                minutes = int(arguments.get("minutes", 10))
                reminder = self.scheduler.snooze(reminder_id, minutes)
                if reminder is None:
                    raise ToolError("没有找到提醒 #{}".format(reminder_id))
                return "提醒 #{} 已推迟到 {}。".format(
                    reminder_id, reminder["remind_at"]
                )
            if name == "study_hub":
                return run_study_tool(
                    arguments,
                    scheduler=self.scheduler,
                    schedule_store=self.schedule_store,
                    time_store=self.time_store,
                    knowledge_store=self.knowledge_store,
                    reading_store=self.reading_store,
                    clock=self.clock,
                )
        except (KeyError, TypeError, ValueError) as error:
            raise ToolError("工具参数不正确: {}".format(error))
        return self.base.call(name, arguments)

    def _list_text(self):
        reminders = self.scheduler.list("pending")
        if not reminders:
            return "提醒列表是空的。"
        lines = ["未完成提醒:"]
        for item in reminders:
            lines.append(
                "#{} {} [{} / {}]".format(
                    item["reminder_id"],
                    item["content"],
                    item["remind_at"],
                    item["repeat_type"],
                )
            )
        return "\n".join(lines)
