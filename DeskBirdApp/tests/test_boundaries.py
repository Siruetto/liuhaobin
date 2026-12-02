import datetime
import io
import os
import shutil
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from content_importer import extract_material_text, extract_pdf_text
from knowledge_hub import KnowledgeStore
from pypdf import PdfWriter
from reading_hub import ReadingStore
from reminder_scheduler import ReminderScheduler, SchedulerError
from schedule import ScheduleError, ScheduleStore
from study_common import DomainError
from time_hub import TimeStore


class StoreBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp, "study.db")
        self.scheduler = ReminderScheduler(os.path.join(self.tmp, "deskbird.db"))
        self.time_store = TimeStore(self.db_path)
        self.knowledge_store = KnowledgeStore(self.db_path)
        self.reading_store = ReadingStore(self.db_path)
        self.now = datetime.datetime(2026, 11, 30, 10, 0)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_reminder_rejects_invalid_content_and_interval_bounds(self):
        with self.assertRaises(SchedulerError):
            self.scheduler.add("", "2026-11-23 21:00")
        with self.assertRaises(SchedulerError):
            self.scheduler.add("x" * 1001, "2026-11-23 21:00")
        with self.assertRaises(SchedulerError):
            self.scheduler.add(
                "周期提醒", "2026-11-23 21:00", "interval", 10081
            )

    def test_snooze_rejects_non_positive_and_excessive_minutes(self):
        reminder = self.scheduler.add("开会", "2026-11-23 21:00")
        for minutes in (0, -1, 10081):
            with self.assertRaises(SchedulerError):
                self.scheduler.snooze(
                    reminder["reminder_id"],
                    minutes,
                    datetime.datetime(2026, 11, 23, 21, 0),
                )

    def test_task_rejects_invalid_duration_and_oversized_text(self):
        with self.assertRaises(DomainError):
            self.time_store.add_task("任务", "2026-12-01 20:00", estimated_minutes=0)
        with self.assertRaises(DomainError):
            self.time_store.add_task(
                "任务", "2026-12-01 20:00", estimated_minutes=1441
            )
        with self.assertRaises(DomainError):
            self.time_store.add_task("x" * 201, "2026-12-01 20:00")

    def test_exam_rejects_past_time_and_invalid_duration(self):
        with self.assertRaises(DomainError):
            self.time_store.add_exam(
                "过去考试",
                "2026-11-29 09:00",
                "范围",
                now=self.now,
            )
        with self.assertRaises(DomainError):
            self.time_store.add_exam(
                "考试",
                "2026-12-05 09:00",
                "范围",
                daily_minutes=1441,
                now=self.now,
            )

    def test_daily_plan_rejects_wrong_value_types(self):
        with self.assertRaises(DomainError):
            self.time_store.build_daily_plan(None)
        with self.assertRaises(DomainError):
            self.time_store.build_daily_plan("2026-12-01", None)

    def test_note_rejects_oversized_title_and_content(self):
        with self.assertRaises(DomainError):
            self.knowledge_store.add_note("x" * 201, "正文", now=self.now)
        with self.assertRaises(DomainError):
            self.knowledge_store.add_note("标题", "x" * 120001, now=self.now)

    def test_mistake_rejects_wrong_type_and_oversized_text(self):
        with self.assertRaises(DomainError):
            self.knowledge_store.add_mistake(
                {"not": "text"}, "答案", topic="知识点", now=self.now
            )
        with self.assertRaises(DomainError):
            self.knowledge_store.add_mistake(
                "题目", "x" * 10001, topic="知识点", now=self.now
            )

    def test_paper_rejects_oversized_text_and_unknown_turn(self):
        with self.assertRaises(DomainError):
            self.reading_store.add_paper("x" * 301, "摘要", now=self.now)
        with self.assertRaises(DomainError):
            self.reading_store.add_paper(
                "论文", "x" * 20001, now=self.now
            )
        with self.assertRaises(DomainError):
            self.reading_store.add_turn(
                999,
                "ask",
                "问题",
                "回答",
                now=self.now,
            )

    def test_focus_rejects_oversized_interruption_reason(self):
        focus = self.time_store.start_focus("专注", now=self.now)
        with self.assertRaises(DomainError):
            self.time_store.pause_focus(
                focus["focus_id"], "x" * 201, now=self.now
            )

    def test_only_one_concurrent_focus_session_can_start(self):
        def start(index):
            try:
                self.time_store.start_focus(
                    "并发专注{}".format(index), now=self.now
                )
                return True
            except DomainError:
                return False

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(start, range(4)))
        self.assertEqual(1, sum(results))

    def test_schedule_rejects_oversized_import(self):
        store = ScheduleStore(os.path.join(self.tmp, "schedule.json"))
        with self.assertRaises(ScheduleError):
            store.import_text(
                "\n".join(
                    "周一 08:30-10:00 课程{}".format(index)
                    for index in range(501)
                )
            )


class ImportBoundaryTest(unittest.TestCase):
    def test_zip_part_size_limit_is_enforced(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(
                "word/document.xml",
                '<w:document xmlns:w="urn:w"><w:body><w:p><w:r>'
                "<w:t>" + ("x" * 200) + "</w:t></w:r></w:p></w:body></w:document>",
            )
        with mock.patch("content_importer.MAX_ZIP_PART_BYTES", 100):
            with self.assertRaises(DomainError):
                extract_material_text("恶意文档.docx", output.getvalue())

    def test_pdf_page_limit_is_enforced(self):
        output = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=400)
        writer.add_blank_page(width=300, height=400)
        writer.write(output)
        with mock.patch("content_importer.MAX_PDF_PAGES", 1):
            with self.assertRaises(DomainError):
                extract_pdf_text(output.getvalue())


if __name__ == "__main__":
    unittest.main()
