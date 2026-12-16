import datetime
import os
import shutil
import tempfile
import unittest

from knowledge_hub import KnowledgeStore
from reading_hub import ReadingStore
from reminder_scheduler import ReminderScheduler
from study_coach import apply_today_plan, build_today_plan
from time_hub import TimeStore


class StudyCoachTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp, "study.db")
        self.time_store = TimeStore(self.db_path)
        self.knowledge_store = KnowledgeStore(self.db_path)
        self.reading_store = ReadingStore(self.db_path)
        self.scheduler = ReminderScheduler(os.path.join(self.tmp, "reminder.db"))
        self.now = datetime.datetime(2026, 12, 16, 10, 0)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed_data(self):
        self.time_store.add_task(
            "提交数据库实验报告",
            "2026-12-15 20:00",
            course="数据库",
            estimated_minutes=45,
            priority=1,
            now=self.now,
        )
        self.time_store.add_exam(
            "数据库考试",
            "2026-12-18 09:00",
            "事务，索引，查询优化",
            course="数据库",
            daily_minutes=60,
            now=self.now,
        )
        self.knowledge_store.add_note(
            "数据库事务",
            "事务具有原子性。隔离级别可以减少并发异常。",
            course="数据库",
            now=self.now,
        )
        self.knowledge_store.add_mistake(
            "事务的原子性是什么？",
            "全部成功或全部失败",
            topic="数据库事务",
            course="数据库",
            now=self.now,
        )
        self.knowledge_store.add_note(
            "计算机网络分层",
            "TCP 提供可靠传输，IP 负责寻址和路由。",
            course="计算机网络",
            now=self.now,
        )
        self.reading_store.add_paper(
            "主动学习提醒研究",
            "研究提醒如何减少拖延。",
            now=self.now,
        )

    def test_plan_combines_real_data_and_explains_priority(self):
        self.seed_data()
        plan = build_today_plan(
            self.time_store,
            self.knowledge_store,
            self.reading_store,
            self.scheduler,
            now=self.now,
            limit=6,
        )
        kinds = {item["kind"] for item in plan["recommendations"]}
        self.assertEqual("task", plan["recommendations"][0]["kind"])
        self.assertIn("已逾期", plan["recommendations"][0]["reason"])
        self.assertTrue({"task", "exam", "review", "cards", "paper"} <= kinds)
        self.assertEqual(1, plan["source_counts"]["pending_tasks"])
        self.assertEqual(1, plan["source_counts"]["exams"])
        self.assertGreaterEqual(plan["source_counts"]["due_cards"], 1)
        self.assertEqual(1, plan["source_counts"]["papers"])

    def test_apply_is_idempotent(self):
        self.seed_data()
        first = apply_today_plan(
            self.time_store,
            self.knowledge_store,
            self.reading_store,
            self.scheduler,
            now=self.now,
            limit=2,
        )
        second = apply_today_plan(
            self.time_store,
            self.knowledge_store,
            self.reading_store,
            self.scheduler,
            now=self.now,
            limit=2,
        )
        self.assertEqual(2, len(first["created"]))
        self.assertEqual([], second["created"])
        self.assertEqual(2, len(second["skipped"]))
        self.assertTrue(
            all(
                task["source"].startswith("coach:")
                for task in first["created"]
            )
        )

    def test_empty_state_returns_setup_message(self):
        plan = build_today_plan(
            self.time_store,
            self.knowledge_store,
            self.reading_store,
            self.scheduler,
            now=self.now,
        )
        self.assertTrue(plan["empty"])
        self.assertEqual([], plan["recommendations"])

    def test_late_plan_uses_next_day_slot(self):
        self.seed_data()
        plan = build_today_plan(
            self.time_store,
            self.knowledge_store,
            self.reading_store,
            self.scheduler,
            now=datetime.datetime(2026, 12, 16, 23, 0),
            limit=6,
        )
        review = next(
            item for item in plan["recommendations"] if item["kind"] == "review"
        )
        self.assertTrue(review["suggested_due_at"].startswith("2026-12-17"))


if __name__ == "__main__":
    unittest.main()
