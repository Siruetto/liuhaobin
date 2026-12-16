"""跨时间、知识和阅读域的今日学习教练。"""

import datetime

from study_common import DATETIME_FORMAT, DATE_FORMAT, DomainError


IMPORTANCE_LABELS = {"high": "重点", "medium": "一般", "low": "了解"}


def build_today_plan(
    time_store,
    knowledge_store,
    reading_store,
    scheduler,
    now=None,
    limit=4,
):
    """读取真实学习数据，生成有依据的优先行动建议。"""
    current = now or datetime.datetime.now()
    today = current.strftime(DATE_FORMAT)
    all_tasks = time_store.list_tasks(None)
    tasks = [
        task
        for task in all_tasks
        if task["status"] == "pending"
        and not str(task.get("source") or "").startswith("coach:")
    ]
    exams = time_store.list_exams(now=current)
    weak_points = knowledge_store.weak_points(limit=8)
    due_cards = knowledge_store.due_cards(today)
    papers = reading_store.list_papers()
    reminders = scheduler.list("pending")
    applied_sources = {item["source"] for item in all_tasks}
    recommendations = []

    for task in tasks:
        due = datetime.datetime.strptime(task["due_at"], DATETIME_FORMAT)
        if due.date() > current.date():
            continue
        overdue_days = max(0, (current.date() - due.date()).days)
        score = 120 + overdue_days * 18 + (20 if task["priority"] == 1 else 0)
        reason = (
            "已逾期 {} 天".format(overdue_days)
            if overdue_days
            else "今天 {} 截止".format(due.strftime("%H:%M"))
        )
        recommendations.append(
            _recommendation(
                "task",
                task["task_id"],
                task["title"],
                task["course"],
                reason,
                score,
                min(90, max(20, int(task["estimated_minutes"]))),
                task["due_at"],
                current,
                applied_sources,
            )
        )

    for exam in exams:
        days_left = int(exam["days_left"])
        if days_left > 14:
            continue
        score = 110 - days_left * 4
        title = "{}冲刺：{}".format(
            exam["name"], _shorten(exam["scope"], 32)
        )
        recommendations.append(
            _recommendation(
                "exam",
                exam["exam_id"],
                title,
                exam["course"],
                "距考试 {} 天，范围：{}".format(
                    days_left, _shorten(exam["scope"], 48)
                ),
                score,
                min(90, max(30, int(exam["daily_minutes"]))),
                _due_slot(current, 0),
                current,
                applied_sources,
            )
        )

    due_by_course = {}
    for card in due_cards:
        course = card["course"] or "未分类"
        due_by_course.setdefault(course, []).append(card)
    weak_related_cards = set()
    for point in weak_points[:5]:
        course = point["course"] or "未分类"
        related = [
            card
            for card in due_by_course.get(course, [])
            if point["topic"] in card["note_title"]
            or any(
                token and token in "{}{}".format(card["question"], card["note_title"])
                for token in _keywords(point["topic"])
            )
        ]
        score = 95 + int(point["score"]) * 4 + len(related) * 3
        title = "复习薄弱点：{}".format(_shorten(point["topic"], 36))
        reason = "薄弱分 {}".format(point["score"])
        if related:
            reason += "，今天有 {} 张相关到期卡".format(len(related))
            weak_related_cards.update(card["card_id"] for card in related)
        recommendations.append(
            _recommendation(
                "review",
                "{}:{}".format(course, point["topic"]),
                title,
                course,
                reason,
                score,
                25,
                _due_slot(current, 1),
                current,
                applied_sources,
            )
        )

    remaining_cards = [
        card
        for card in due_cards
        if card["card_id"] not in weak_related_cards
    ]
    grouped_cards = {}
    for card in remaining_cards:
        grouped_cards.setdefault(card["note_title"], []).append(card)
    for title, cards in sorted(
        grouped_cards.items(), key=lambda item: (-len(item[1]), item[0])
    )[:2]:
        high = sum(1 for card in cards if card["importance"] == "high")
        when = max(
            cards,
            key=lambda card: {"high": 3, "medium": 2, "low": 1}.get(
                card["importance"], 0
            ),
        )["next_review_at"]
        recommendations.append(
            _recommendation(
                "cards",
                title,
                "完成到期复习卡：{}".format(_shorten(title, 32)),
                cards[0]["course"],
                "今日到期 {} 张，其中重点 {} 张，最早复习日 {}".format(
                    len(cards), high, when
                ),
                75 + len(cards) * 3 + high * 4,
                max(10, len(cards) * 4),
                _due_slot(current, 2),
                current,
                applied_sources,
            )
        )

    for paper in papers:
        if paper["status"] == "done":
            continue
        score = 45 + (20 if paper["status"] == "reading" else 0)
        score += min(20, int(paper.get("turn_count") or 0) * 4)
        recommendations.append(
            _recommendation(
                "paper",
                paper["paper_id"],
                "阅读论文：{}".format(_shorten(paper["title"], 32)),
                "",
                "论文状态 {}，已有 {} 轮问答".format(
                    paper["status"], paper.get("turn_count") or 0
                ),
                score,
                20,
                _due_slot(current, 3),
                current,
                applied_sources,
            )
        )

    recommendations.sort(
        key=lambda item: (
            -item["score"],
            item["suggested_due_at"],
            item["title"],
        )
    )
    selected = recommendations[: max(1, min(6, int(limit or 4)))]
    return {
        "date": today,
        "generated_at": current.strftime("%Y-%m-%d %H:%M:%S"),
        "source_counts": {
            "pending_tasks": len(tasks),
            "exams": len(exams),
            "weak_points": len(weak_points),
            "due_cards": len(due_cards),
            "papers": len(papers),
            "pending_reminders": len(reminders),
        },
        "recommendations": selected,
        "empty": not selected,
    }


def apply_today_plan(
    time_store,
    knowledge_store,
    reading_store,
    scheduler,
    now=None,
    limit=3,
):
    """把当前最高优先级建议幂等写入时间域。"""
    current = now or datetime.datetime.now()
    plan = build_today_plan(
        time_store,
        knowledge_store,
        reading_store,
        scheduler,
        now=current,
        limit=limit,
    )
    created = []
    skipped = []
    for index, item in enumerate(plan["recommendations"]):
        if item["already_applied"]:
            skipped.append(item)
            continue
        created.append(
            time_store.add_task(
                item["title"],
                item["suggested_due_at"],
                course=item["course"],
                estimated_minutes=item["estimated_minutes"],
                priority=min(3, max(1, index + 1)),
                source=item["source_key"],
                now=current,
            )
        )
    return {
        "created": created,
        "skipped": skipped,
        "plan": build_today_plan(
            time_store,
            knowledge_store,
            reading_store,
            scheduler,
            now=current,
            limit=limit,
        ),
    }


def format_today_plan(plan):
    if plan["empty"]:
        return "今天没有可安排的学习项目。先添加任务、考试、复习卡或论文。"
    lines = ["今日学习教练建议："]
    for index, item in enumerate(plan["recommendations"], start=1):
        suffix = "（已加入时间域）" if item["already_applied"] else ""
        lines.append(
            "{}. {}｜{}｜约 {} 分钟｜建议 {}".format(
                index,
                item["title"],
                item["reason"],
                item["estimated_minutes"],
                item["suggested_due_at"],
            )
            + suffix
        )
    return "\n".join(lines)


def _recommendation(
    kind,
    source_id,
    title,
    course,
    reason,
    score,
    estimated_minutes,
    suggested_due_at,
    current,
    applied_sources,
):
    source_key = "coach:{}:{}:{}".format(
        current.strftime(DATE_FORMAT), kind, source_id
    )
    return {
        "key": "{}:{}".format(kind, source_id),
        "kind": kind,
        "source_id": source_id,
        "title": _shorten(title, 120),
        "course": _shorten(course, 60),
        "reason": _shorten(reason, 160),
        "score": int(score),
        "estimated_minutes": int(estimated_minutes),
        "suggested_due_at": suggested_due_at,
        "source_key": source_key,
        "already_applied": source_key in applied_sources,
    }


def _due_slot(current, offset):
    if current.hour < 18:
        base = current.replace(hour=20, minute=0, second=0, microsecond=0)
    elif current.hour < 21:
        base = current.replace(hour=22, minute=0, second=0, microsecond=0)
    else:
        base = (current + datetime.timedelta(days=1)).replace(
            hour=9, minute=0, second=0, microsecond=0
        )
    return (base + datetime.timedelta(hours=offset)).strftime(DATETIME_FORMAT)


def _shorten(value, limit):
    text = str(value or "").strip()
    return text if len(text) <= limit else text[: max(1, limit - 1)] + "…"


def _keywords(value):
    return [
        part.strip()
        for part in str(value or "").replace("：", "，").replace(":", "，").split("，")
        if len(part.strip()) >= 2
    ]
