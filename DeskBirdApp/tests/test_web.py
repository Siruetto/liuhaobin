import base64
import datetime
import http.client
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from unittest import mock

from pypdf import PdfWriter
from app import create_agent
from web_server import MAX_REQUEST_BYTES, AppState, create_server


class WebServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.now = datetime.datetime(2026, 11, 23, 10, 0)
        agent = create_agent(
            db_path=os.path.join(self.tmp, "deskbird.db"),
            memory_path=os.path.join(self.tmp, "memory.json"),
            schedule_path=os.path.join(self.tmp, "schedule.json"),
            clock=lambda: self.now,
            offline=True,
        )
        self.state = AppState(agent, clock=lambda: self.now)
        self.server = create_server(self.state, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:{}".format(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def request(self, path, method="GET", body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def test_status(self):
        status, data = self.request("/api/status")
        self.assertEqual(200, status)
        self.assertEqual(10, data["tools"])
        self.assertEqual("0.1.0-beta.1", data["version"])
        self.assertIsNone(data["model"])
        self.assertEqual(0, data["latest_event_id"])
        request = urllib.request.Request(self.base + "/api/status")
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual("nosniff", response.headers["X-Content-Type-Options"])
            self.assertEqual("SAMEORIGIN", response.headers["X-Frame-Options"])
            self.assertIn(
                "default-src 'self'",
                response.headers["Content-Security-Policy"],
            )
            self.assertIn(
                "microphone=(self)",
                response.headers["Permissions-Policy"],
            )

        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=3
        )
        connection.putrequest("POST", "/api/chat")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(MAX_REQUEST_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        self.assertEqual(400, response.status)
        self.assertIn("32 MB", response.read().decode("utf-8"))
        connection.close()

    def test_index_is_served(self):
        request = urllib.request.Request(self.base + "/")
        with urllib.request.urlopen(request, timeout=3) as response:
            body = response.read().decode("utf-8")
        self.assertIn("报时鸟", body)
        self.assertIn('src="/time.js"', body)
        self.assertIn('src="/knowledge.js"', body)
        self.assertIn('src="/reading.js"', body)

    def test_domain_scripts_are_served(self):
        for name in ("time.js", "knowledge.js", "reading.js"):
            request = urllib.request.Request(self.base + "/" + name)
            with urllib.request.urlopen(request, timeout=3) as response:
                self.assertEqual(200, response.status)
                self.assertIn(b"/api/", response.read())

    def test_chat_endpoint(self):
        status, data = self.request(
            "/api/chat", "POST", {"message": "帮我算一下 (3+5)*2"}
        )
        self.assertEqual(200, status)
        self.assertEqual("16", data["reply"])

    def test_chat_rejects_oversized_message(self):
        status, data = self.request(
            "/api/chat", "POST", {"message": "x" * 4001}
        )
        self.assertEqual(400, status)
        self.assertIn("4000", data["error"])

    def test_json_body_must_be_an_object(self):
        status, data = self.request("/api/chat", "POST", ["not", "an", "object"])
        self.assertEqual(400, status)
        self.assertIn("JSON", data["error"])

    def test_boolean_fields_reject_strings(self):
        self.state.knowledge_store.add_note(
            "测试", "软件测试可以发现缺陷。", now=self.now
        )
        card = self.state.knowledge_store.due_cards("2026-11-23")[0]
        status, data = self.request(
            "/api/knowledge/cards/{}/answer".format(card["card_id"]),
            "POST",
            {"correct": "false"},
        )
        self.assertEqual(400, status)
        self.assertIn("布尔值", data["error"])

    def test_events_cursor_rejects_non_integer(self):
        status, data = self.request("/api/events?after=not-a-number")
        self.assertEqual(400, status)
        self.assertIn("整数", data["error"])

    def test_import_commit_rejects_oversized_batch(self):
        status, data = self.request(
            "/api/import/commit",
            "POST",
            {"items": [{}] * 101},
        )
        self.assertEqual(400, status)
        self.assertIn("100", data["error"])

    def test_create_and_complete_reminder(self):
        status, created = self.request(
            "/api/reminders",
            "POST",
            {
                "content": "交软工作业",
                "remind_at": "2026-11-24 22:00",
                "repeat_type": "once",
                "repeat_interval": 0,
            },
        )
        self.assertEqual(201, status)
        reminder_id = created["reminder"]["reminder_id"]
        status, _ = self.request(
            "/api/reminders/{}".format(reminder_id),
            "PATCH",
            {"action": "done"},
        )
        self.assertEqual(200, status)
        self.assertEqual([], self.state.scheduler.list("pending"))
        status, _ = self.request(
            "/api/reminders/{}".format(reminder_id),
            "DELETE",
        )
        self.assertEqual(200, status)
        self.assertIsNone(self.state.scheduler.get(reminder_id))

    def test_due_event_is_returned_once(self):
        self.state.scheduler.add("演示", "2026-11-23 10:00")
        self.state.tick(self.now)
        _, data = self.request("/api/events?after=0")
        self.assertEqual(1, len(data["events"]))
        _, again = self.request("/api/events?after=1")
        self.assertEqual([], again["events"])

    def test_tools_are_ten(self):
        _, data = self.request("/api/tools")
        names = [item["function"]["name"] for item in data["tools"]]
        self.assertEqual(10, len(names))
        self.assertIn("study_hub", names)

    def test_conflict_endpoint(self):
        status, data = self.request(
            "/api/conflicts", "POST", {"remind_at": "2026-12-02 09:00"}
        )
        self.assertEqual(200, status)
        self.assertEqual("course", data["conflicts"][0]["type"])
        self.assertIsNotNone(data["suggested_time"])

    def test_parse_notice_endpoint(self):
        status, data = self.request(
            "/api/import/parse",
            "POST",
            {"text": "周五 23:59 提交报告\n12月3日 10:00 考试"},
        )
        self.assertEqual(200, status)
        self.assertEqual(2, len(data["items"]))

    def test_commit_notice_endpoint(self):
        _, parsed = self.request(
            "/api/import/parse",
            "POST",
            {"text": "周五 23:59 提交报告\n12月3日 10:00 考试"},
        )
        status, data = self.request(
            "/api/import/commit",
            "POST",
            {"items": parsed["items"]},
        )
        self.assertEqual(201, status)
        self.assertEqual(2, len(data["created"]))
        self.assertEqual(2, len(self.state.scheduler.list("pending")))

    def test_learning_domain_overviews(self):
        status, time_data = self.request("/api/time/overview")
        self.assertEqual(200, status)
        self.assertEqual(
            {"reminders", "tasks", "exams", "focus", "schedule"},
            set(time_data),
        )
        self.assertEqual([], time_data["tasks"])
        _, knowledge_data = self.request("/api/knowledge/overview")
        self.assertEqual(
            {"notes", "cards", "mistakes", "weak_points"},
            set(knowledge_data),
        )
        self.assertEqual([], knowledge_data["notes"])
        _, reading_data = self.request("/api/reading/overview")
        self.assertEqual({"papers"}, set(reading_data))
        self.assertEqual([], reading_data["papers"])

    def test_study_coach_plan_and_apply_endpoints(self):
        _, task = self.request(
            "/api/time/tasks",
            "POST",
            {
                "title": "提交数据库实验",
                "course": "数据库",
                "due_at": "2026-11-23 20:00",
                "estimated_minutes": 45,
                "priority": 1,
            },
        )
        self.assertIn("task_id", task["task"])
        status, plan = self.request("/api/coach/today")
        self.assertEqual(200, status)
        self.assertEqual(1, plan["source_counts"]["pending_tasks"])
        self.assertTrue(plan["recommendations"])
        self.assertEqual("task", plan["recommendations"][0]["kind"])

        title = self.state.agent.toolbox.call(
            "study_hub", {"action": "today_plan"}
        )
        self.assertIn("今日学习教练建议", title)
        status, applied = self.request(
            "/api/coach/apply", "POST", {"limit": 1}
        )
        self.assertEqual(201, status)
        self.assertEqual(1, len(applied["created"]))
        status, repeated = self.request(
            "/api/coach/apply", "POST", {"limit": 1}
        )
        self.assertEqual(200, status)
        self.assertEqual([], repeated["created"])
        self.assertEqual(1, len(repeated["skipped"]))

        self.state.time_store.add_task(
            "软件测试复习",
            "2026-11-24 19:00",
            course="软件工程",
        )
        paper = self.state.reading_store.add_paper(
            "主动学习提醒研究",
            "摘要正文",
            authors="测试作者",
            outline=["研究问题：如何减少遗忘"],
            extracted_text="论文指出主动提醒可以减少任务遗忘。",
        )
        _, reading_reply = self.request(
            "/api/chat",
            "POST",
            {"message": "你能看到我在阅读域里导入的论文阅读吗"},
        )
        self.assertIn("主动学习提醒研究", reading_reply["reply"])
        self.assertEqual("study_hub", reading_reply["actions"][0]["tool"])
        self.assertEqual("papers", reading_reply["actions"][0]["arguments"]["action"])
        paper_detail = self.state.agent.toolbox.call(
            "study_hub",
            {"action": "paper", "paper_id": paper["paper_id"]},
        )
        self.assertIn("论文指出主动提醒可以减少任务遗忘", paper_detail)

        _, task_reply = self.request(
            "/api/chat",
            "POST",
            {"message": "看看我的学习任务"},
        )
        self.assertIn("软件测试复习", task_reply["reply"])
        self.assertEqual("tasks", task_reply["actions"][0]["arguments"]["action"])

        self.state.knowledge_store.add_mistake(
            "边界值测试有哪些取值？",
            "min-1、min、min+1、max-1、max、max+1",
            topic="边界值",
            course="软件工程",
        )
        _, weak_reply = self.request(
            "/api/chat",
            "POST",
            {"message": "我有哪些薄弱知识点"},
        )
        self.assertIn("边界值", weak_reply["reply"])
        self.assertEqual(
            "weak_points", weak_reply["actions"][0]["arguments"]["action"]
        )

        added = self.state.agent.toolbox.call(
            "study_hub",
            {
                "action": "add_tasks",
                "tasks": [
                    {
                        "title": "边界值专项",
                        "course": "软件工程",
                        "due_at": "2026-11-24 20:00",
                        "estimated_minutes": 45,
                        "priority": 1,
                    }
                ],
            },
        )
        self.assertIn("边界值专项", added)
        reminders = self.state.agent.toolbox.call(
            "study_hub",
            {
                "action": "add_reminders",
                "reminders": [
                    {
                        "content": "完成边界值专项",
                        "remind_at": "2026-11-24 19:00",
                        "repeat_type": "once",
                    }
                ],
            },
        )
        self.assertIn("完成边界值专项", reminders)

    def test_create_task_and_generate_plan(self):
        _, created = self.request(
            "/api/time/tasks",
            "POST",
            {
                "title": "复习数据库",
                "course": "数据库",
                "due_at": "2026-12-01 20:00",
                "estimated_minutes": 60,
                "priority": 3,
            },
        )
        self.assertTrue(created["task"]["task_id"])
        _, plan = self.request(
            "/api/time/plan",
            "POST",
            {
                "day": "2026-12-01",
                "start_time": "19:00",
                "end_time": "21:00",
            },
        )
        self.assertEqual("复习数据库", plan["blocks"][0]["title"])
        status, _ = self.request(
            "/api/time/tasks/{}".format(created["task"]["task_id"]),
            "DELETE",
        )
        self.assertEqual(200, status)
        self.assertIsNone(self.state.time_store.get_task(created["task"]["task_id"]))

    def test_create_note_and_get_review_cards(self):
        _, created = self.request(
            "/api/knowledge/notes",
            "POST",
            {
                "title": "软件测试",
                "course": "软件工程",
                "content": "黑盒测试关注输入输出。白盒测试关注代码结构。",
            },
        )
        self.assertTrue(created["note"]["note_id"])
        _, overview = self.request("/api/knowledge/overview")
        self.assertGreaterEqual(len(overview["cards"]), 1)

    def test_delete_note_and_review_card_endpoints(self):
        _, first = self.request(
            "/api/knowledge/notes",
            "POST",
            {
                "title": "待删除笔记",
                "content": "软件测试可以发现缺陷。回归测试保证修改没有破坏功能。",
            },
        )
        note_id = first["note"]["note_id"]
        _, overview = self.request("/api/knowledge/overview")
        cards = [item for item in overview["cards"] if item["note_id"] == note_id]
        self.assertGreaterEqual(len(cards), 1)

        status, _ = self.request(
            "/api/knowledge/cards/{}".format(cards[0]["card_id"]),
            "DELETE",
        )
        self.assertEqual(200, status)
        status, _ = self.request(
            "/api/knowledge/notes/{}".format(note_id),
            "DELETE",
        )
        self.assertEqual(200, status)
        _, overview = self.request("/api/knowledge/overview")
        self.assertNotIn(note_id, [item["note_id"] for item in overview["notes"]])
        self.assertNotIn(note_id, [item["note_id"] for item in overview["cards"]])

    def test_import_docx_to_review_cards(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(
                "word/document.xml",
                '<w:document xmlns:w="urn:w"><w:body>'
                "<w:p><w:r><w:t>黑盒测试关注输入输出。</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>白盒测试关注代码结构。</w:t></w:r></w:p>"
                "</w:body></w:document>",
            )
        status, created = self.request(
            "/api/knowledge/import-document",
            "POST",
            {
                "filename": "软件测试.docx",
                "course": "软件工程",
                "data_base64": base64.b64encode(output.getvalue()).decode("ascii"),
            },
        )
        self.assertEqual(201, status)
        self.assertEqual("软件测试", created["note"]["title"])
        self.assertGreater(created["source"]["character_count"], 0)
        _, overview = self.request("/api/knowledge/overview")
        self.assertGreaterEqual(len(overview["cards"]), 1)

    def test_import_pdf_to_review_cards(self):
        with mock.patch(
            "content_importer.extract_pdf_text",
            return_value={
                "title": "PDF 课件",
                "page_count": 2,
                "text": "黑盒测试关注输入输出。白盒测试关注代码结构。",
            },
        ):
            status, created = self.request(
                "/api/knowledge/import-document",
                "POST",
                {
                    "filename": "软件测试课件.pdf",
                    "course": "软件工程",
                    "data_base64": base64.b64encode(b"%PDF-test").decode("ascii"),
                },
            )
        self.assertEqual(201, status)
        self.assertEqual("软件测试课件", created["note"]["title"])
        self.assertGreater(created["source"]["character_count"], 0)

    def test_generate_exam_tasks(self):
        _, created = self.request(
            "/api/time/exams",
            "POST",
            {
                "name": "软件测试考试",
                "course": "软件工程",
                "exam_at": "2026-12-05 09:00",
                "scope": "基础，黑盒，白盒",
                "daily_minutes": 60,
            },
        )
        _, tasks = self.request(
            "/api/time/exams/{}/generate".format(
                created["exam"]["exam_id"]
            ),
            "POST",
            {},
        )
        self.assertGreaterEqual(len(tasks["tasks"]), 1)
        exam_id = created["exam"]["exam_id"]
        status, _ = self.request("/api/time/exams/{}".format(exam_id), "DELETE")
        self.assertEqual(200, status)
        self.assertIsNone(self.state.time_store.get_exam(exam_id))

    def test_create_paper(self):
        status, data = self.request(
            "/api/reading/papers",
            "POST",
            {
                "title": "示例论文",
                "abstract": "针对问题，本文提出新方法。实验结果表明准确率提高。",
                "authors": "张三",
                "year": "2026",
            },
        )
        self.assertEqual(201, status)
        self.assertIn("方法：", data["paper"]["outline"])

    def test_import_pdf_and_serve_range_preview(self):
        output = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=400)
        writer.write(output)
        status, data = self.request(
            "/api/reading/import-pdf",
            "POST",
            {
                "filename": "测试论文.pdf",
                "title": "PDF 导入测试",
                "data_base64": base64.b64encode(output.getvalue()).decode("ascii"),
            },
        )
        self.assertEqual(201, status)
        paper_id = data["paper"]["paper_id"]
        self.assertEqual("测试论文.pdf", data["paper"]["file_name"])
        request = urllib.request.Request(
            self.base + "/api/reading/papers/{}/file".format(paper_id),
            headers={"Range": "bytes=0-3"},
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual(206, response.status)
            self.assertEqual(b"%PDF", response.read())
        stored_pdf = self.state.reading_store.get_paper(paper_id)["file_path"]
        pdf_path = os.path.join(self.state.papers_dir, stored_pdf)
        self.assertTrue(os.path.exists(pdf_path))
        status, _ = self.request(
            "/api/reading/papers/{}".format(paper_id),
            "DELETE",
        )
        self.assertEqual(200, status)
        self.assertIsNone(self.state.reading_store.get_paper(paper_id))
        self.assertFalse(os.path.exists(pdf_path))

    def test_paper_question_endpoint_updates_outline_and_history(self):
        paper = self.state.reading_store.add_paper(
            "问答测试",
            "测试摘要",
            outline=["研究问题：原问题"],
            extracted_text="论文正文说明主动提醒可以减少遗忘。",
        )
        self.state.agent.mode = "llm"
        response = {
            "answer": "主动提醒可以减少遗忘。",
            "outline": ["研究问题：原问题", "主要结果：减少遗忘"],
        }
        with mock.patch(
            "web_server.llm_features.answer_paper_question",
            return_value=response,
        ):
            status, data = self.request(
                "/api/reading/papers/{}/ask".format(paper["paper_id"]),
                "POST",
                {"question": "结论是什么？"},
            )
        self.assertEqual(200, status)
        self.assertIn("减少遗忘", data["paper"]["outline"])
        self.assertEqual(
            1,
            len(self.state.reading_store.list_turns(paper["paper_id"])),
        )

    def test_conversation_history_persists(self):
        self.request("/api/chat", "POST", {"message": "我叫刘浩彬"})
        _, data = self.request("/api/conversation")
        self.assertEqual("user", data["messages"][0]["role"])
        self.assertIn("刘浩彬", data["messages"][0]["content"])
        self.assertEqual("assistant", data["messages"][1]["role"])

    def test_schedule_import_updates_query_and_conflict_check(self):
        status, data = self.request(
            "/api/schedule/import",
            "POST",
            {"text": "周一 09:00-10:30 数据结构 @实验楼 101"},
        )
        self.assertEqual(201, status)
        self.assertEqual(1, data["count"])
        _, overview = self.request("/api/time/overview")
        self.assertEqual("数据结构", overview["schedule"][0]["name"])
        _, reply = self.request(
            "/api/chat",
            "POST",
            {"message": "周一有什么课"},
        )
        self.assertIn("数据结构", reply["reply"])
        _, conflict = self.request(
            "/api/conflicts",
            "POST",
            {"remind_at": "2026-11-23 09:30"},
        )
        self.assertEqual("course", conflict["conflicts"][0]["type"])

    def test_clear_conversation_and_schedule(self):
        self.request("/api/chat", "POST", {"message": "记住这条临时对话"})
        status, _ = self.request("/api/conversation", "DELETE")
        self.assertEqual(200, status)
        _, conversation = self.request("/api/conversation")
        self.assertEqual([], conversation["messages"])

        self.request(
            "/api/schedule/import",
            "POST",
            {"text": "周一 09:00-10:30 临时课程 @教1-101"},
        )
        status, _ = self.request("/api/schedule", "DELETE")
        self.assertEqual(200, status)
        _, schedule = self.request("/api/schedule")
        self.assertEqual([], schedule["courses"])

    def test_focus_session_endpoints(self):
        status, created = self.request(
            "/api/time/focus/start",
            "POST",
            {"title": "复习数据库", "planned_minutes": 45},
        )
        self.assertEqual(201, status)
        focus_id = created["focus"]["focus_id"]
        _, paused = self.request(
            "/api/time/focus/{}/pause".format(focus_id),
            "POST",
            {"reason": "回复消息"},
        )
        self.assertEqual("paused", paused["focus"]["status"])
        _, resumed = self.request(
            "/api/time/focus/{}/resume".format(focus_id),
            "POST",
            {},
        )
        self.assertEqual("running", resumed["focus"]["status"])
        _, finished = self.request(
            "/api/time/focus/{}/finish".format(focus_id),
            "POST",
            {},
        )
        self.assertEqual("completed", finished["focus"]["status"])
        status, _ = self.request(
            "/api/time/focus/{}".format(focus_id),
            "DELETE",
        )
        self.assertEqual(200, status)
        self.assertIsNone(self.state.time_store.get_focus(focus_id))

    def test_mistake_endpoint_creates_weak_point(self):
        status, created = self.request(
            "/api/knowledge/mistakes",
            "POST",
            {
                "question": "事务的原子性是什么？",
                "correct_answer": "全部成功或全部失败",
                "my_answer": "部分成功",
                "course": "数据库",
                "topic": "事务",
            },
        )
        self.assertEqual(201, status)
        mistake_id = created["mistake"]["mistake_id"]
        _, overview = self.request("/api/knowledge/overview")
        self.assertEqual("事务", overview["weak_points"][0]["topic"])
        _, reviewed = self.request(
            "/api/knowledge/mistakes/{}/review".format(mistake_id),
            "POST",
            {"mastered": True},
        )
        self.assertEqual("mastered", reviewed["mistake"]["status"])
        _, after_review = self.request("/api/knowledge/overview")
        self.assertEqual([], after_review["weak_points"])
        status, _ = self.request(
            "/api/knowledge/mistakes/{}".format(mistake_id),
            "DELETE",
        )
        self.assertEqual(200, status)
        self.assertIsNone(self.state.knowledge_store.get_mistake(mistake_id))


if __name__ == "__main__":
    unittest.main()
