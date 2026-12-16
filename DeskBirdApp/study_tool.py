"""对话域访问时间、知识、阅读和课表的统一工具。"""

from bootstrap import ensure_agent_project_on_path

ensure_agent_project_on_path()

from tools import ToolError  # noqa: E402

from schedule import query_schedule  # noqa: E402
from study_coach import (  # noqa: E402
    apply_today_plan,
    build_today_plan,
    format_today_plan,
)


def run_study_tool(
    arguments,
    scheduler,
    schedule_store,
    time_store,
    knowledge_store,
    reading_store,
    clock,
):
    action = str(arguments.get("action") or "overview").strip()
    if action == "schedule":
        return query_schedule(
            arguments.get("day", "today"),
            schedule_store=schedule_store,
        )
    if action == "today_plan":
        if time_store is None or knowledge_store is None or reading_store is None:
            raise ToolError("学习业务域尚未初始化")
        plan = build_today_plan(
            time_store,
            knowledge_store,
            reading_store,
            scheduler,
            now=clock(),
        )
        return format_today_plan(plan)
    if action == "apply_today_plan":
        if time_store is None or knowledge_store is None or reading_store is None:
            raise ToolError("学习业务域尚未初始化")
        result = apply_today_plan(
            time_store,
            knowledge_store,
            reading_store,
            scheduler,
            now=clock(),
        )
        lines = ["已写入时间域 {} 条任务。".format(len(result["created"]))]
        if result["skipped"]:
            lines.append("已存在 {} 条，未重复创建。".format(len(result["skipped"])))
        return "\n".join(lines)
    if action == "overview":
        return _overview(
            scheduler, time_store, knowledge_store, reading_store, clock
        )
    store = _required_store(action, time_store, knowledge_store, reading_store)
    if action == "weak_points":
        return _weak_points(store, arguments)
    if action == "review_cards":
        return _review_cards(store, clock)
    if action == "notes":
        return _notes(store, arguments)
    if action == "papers":
        return _papers(store, arguments)
    if action == "paper":
        return _paper(store, arguments)
    if action == "tasks":
        return _tasks(store, arguments)
    if action == "exams":
        return _exams(store)
    if action == "add_tasks":
        return _add_tasks(store, arguments, clock)
    if action == "add_reminders":
        return _add_reminders(scheduler, arguments)
    raise ToolError("不支持的 study_hub action: {}".format(action))


def _required_store(action, time_store, knowledge_store, reading_store):
    if action in ("weak_points", "review_cards", "notes"):
        if knowledge_store is None:
            raise ToolError("知识域尚未初始化")
        return knowledge_store
    if action in ("papers", "paper"):
        if reading_store is None:
            raise ToolError("阅读域尚未初始化")
        return reading_store
    if action in ("tasks", "exams", "add_tasks"):
        if time_store is None:
            raise ToolError("时间域尚未初始化")
        return time_store
    return None


def _overview(scheduler, time_store, knowledge_store, reading_store, clock):
    if time_store is None or knowledge_store is None or reading_store is None:
        raise ToolError("学习业务域尚未初始化")
    tasks = time_store.list_tasks("pending")
    exams = time_store.list_exams(now=clock())
    weak = knowledge_store.weak_points(limit=3)
    notes = knowledge_store.list_notes()
    papers = reading_store.list_papers()
    reminders = scheduler.list("pending")
    lines = [
        "学习域概览",
        "未完成提醒：{} 条".format(len(reminders)),
        "待完成学习任务：{} 条".format(len(tasks)),
        "考试：{} 场".format(len(exams)),
        "课程资料：{} 份".format(len(notes)),
        "论文：{} 篇".format(len(papers)),
    ]
    if tasks:
        lines.append("最近任务：" + "；".join(
            "{}（{}）".format(item["title"], item["due_at"]) for item in tasks[:3]
        ))
    if exams:
        lines.append("最近考试：" + "；".join(
            "{}（{}，{} 天）".format(
                item["name"], item["exam_at"], item["days_left"]
            )
            for item in exams[:2]
        ))
    if weak:
        lines.append("薄弱点：" + "；".join(
            "{}（{}）".format(item["topic"], item["course"]) for item in weak
        ))
    if papers:
        lines.append("论文：" + "；".join(
            "#{} {}".format(item["paper_id"], item["title"]) for item in papers[:3]
        ))
    return "\n".join(lines)


def _weak_points(store, arguments):
    points = store.weak_points(limit=arguments.get("limit", 8))
    if not points:
        return "当前没有薄弱知识点。"
    return "薄弱知识点：\n" + "\n".join(
        "{}. {}｜{}｜错题 {}｜卡片答错 {}｜薄弱分 {}".format(
            index,
            item["topic"],
            item["course"],
            item["mistake_count"],
            item["wrong_card_count"],
            item["score"],
        )
        for index, item in enumerate(points, start=1)
    )


def _review_cards(store, clock):
    cards = store.due_cards(clock().strftime("%Y-%m-%d"))
    if not cards:
        return "今天没有到期复习卡。"
    return "今日到期复习卡：\n" + "\n".join(
        "#{} [{}] {}（{}）".format(
            item["card_id"],
            {"high": "重点", "medium": "一般", "low": "了解"}.get(
                item.get("importance"), "一般"
            ),
            item["question"],
            item["course"] or "未分类",
        )
        for item in cards[:20]
    )


def _notes(store, arguments):
    query = str(arguments.get("query") or "").strip().lower()
    notes = store.list_notes()
    if query:
        notes = [
            item
            for item in notes
            if query
            in " ".join(
                (
                    str(item.get("title", "")),
                    str(item.get("course", "")),
                    str(item.get("summary", "")),
                    str(item.get("keywords", "")),
                )
            ).lower()
        ]
    if not notes:
        return "没有找到匹配的课程资料。"
    return "课程资料：\n" + "\n".join(
        "#{} {}｜{}｜{}".format(
            item["note_id"],
            item["title"],
            item["course"] or "未分类",
            item["summary"],
        )
        for item in notes[:12]
    )


def _papers(store, arguments):
    query = str(arguments.get("query") or "").strip().lower()
    papers = store.list_papers()
    if query:
        papers = [
            item
            for item in papers
            if query
            in " ".join(
                (
                    str(item.get("title", "")),
                    str(item.get("authors", "")),
                    str(item.get("abstract", "")),
                )
            ).lower()
        ]
    if not papers:
        return "阅读域里没有找到论文。"
    lines = []
    for item in papers[:12]:
        lines.append(
            "#{} {}｜{}｜{}｜{} 页｜{}".format(
                item["paper_id"],
                item["title"],
                item["authors"] or "未知作者",
                item["status"],
                item.get("page_count") or 0,
                item.get("venue") or "未填写来源",
            )
        )
        if item.get("outline"):
            outline = item["outline"].splitlines()
            lines.append(
                "  阅读卡：" + "；".join(line for line in outline[:3] if line)
            )
    return "阅读域论文：\n" + "\n".join(
        lines
    )


def _paper(store, arguments):
    paper_id = arguments.get("paper_id")
    query = str(arguments.get("query") or "").strip().lower()
    paper = store.get_paper(paper_id) if paper_id else None
    if paper is None and query:
        paper = next(
            (
                item
                for item in store.list_papers()
                if query in "{} {}".format(item["title"], item["authors"]).lower()
            ),
            None,
        )
        if paper is not None:
            paper = store.get_paper(paper["paper_id"])
    if paper is None:
        raise ToolError("没有找到指定论文，请先查看阅读域论文列表")
    turns = store.list_turns(paper["paper_id"], limit=6)
    lines = [
        "#{} {}".format(paper["paper_id"], paper["title"]),
        "作者：{}".format(paper["authors"] or "未知"),
        "状态：{}｜页数：{}".format(paper["status"], paper.get("page_count") or 0),
        "阅读卡：\n{}".format(paper["outline"] or "尚未生成"),
    ]
    if paper.get("notes"):
        lines.append("笔记：{}".format(paper["notes"]))
    if turns:
        lines.append(
            "最近问答：\n"
            + "\n".join(
                "问：{}\n答：{}".format(item["question"], item["answer"])
                for item in turns
                if item["mode"] == "ask"
            )
        )
    if paper.get("extracted_text"):
        lines.append("论文正文摘录：\n{}".format(paper["extracted_text"][:8000]))
    return "\n\n".join(lines)


def _tasks(store, arguments):
    status = str(arguments.get("status") or "pending")
    tasks = store.list_tasks(None if status == "all" else status)
    if not tasks:
        return "时间域里没有匹配的学习任务。"
    return "学习任务：\n" + "\n".join(
        "#{} {}｜{}｜{}｜{}".format(
            item["task_id"],
            item["title"],
            item["due_at"],
            item["course"] or "未分类",
            "已完成" if item["status"] == "done" else "待完成",
        )
        for item in tasks[:20]
    )


def _exams(store):
    exams = store.list_exams()
    if not exams:
        return "时间域里没有考试。"
    return "考试：\n" + "\n".join(
        "#{} {}｜{}｜还剩 {} 天｜范围：{}".format(
            item["exam_id"],
            item["name"],
            item["exam_at"],
            item["days_left"],
            item["scope"],
        )
        for item in exams
    )


def _add_tasks(store, arguments, clock):
    tasks = arguments.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ToolError("add_tasks 需要 tasks 数组")
    created = []
    for item in tasks[:20]:
        if not isinstance(item, dict):
            continue
        created.append(
            store.add_task(
                item.get("title"),
                item.get("due_at"),
                course=item.get("course", ""),
                estimated_minutes=item.get("estimated_minutes", 45),
                priority=item.get("priority", 2),
                source="conversation",
                now=clock(),
            )
        )
    if not created:
        raise ToolError("没有创建任何学习任务")
    return "已加入时间域：\n" + "\n".join(
        "#{} {}｜{}".format(item["task_id"], item["title"], item["due_at"])
        for item in created
    )


def _add_reminders(scheduler, arguments):
    reminders = arguments.get("reminders")
    if not isinstance(reminders, list) or not reminders:
        raise ToolError("add_reminders 需要 reminders 数组")
    created = []
    for item in reminders[:20]:
        if not isinstance(item, dict):
            continue
        created.append(
            scheduler.add(
                item.get("content"),
                item.get("remind_at"),
                item.get("repeat_type", "once"),
                item.get("repeat_interval", 0),
            )
        )
    if not created:
        raise ToolError("没有创建任何提醒")
    return "已加入提醒：\n" + "\n".join(
        "#{} {}｜{}".format(
            item["reminder_id"], item["content"], item["remind_at"]
        )
        for item in created
    )
