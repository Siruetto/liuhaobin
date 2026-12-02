"""阅读域: 论文题录、状态和结构化阅读提纲。"""

from study_common import (
    DATETIME_FORMAT,
    DomainError,
    connect_database,
    ensure_columns,
    now_or_default,
    split_sentences,
    validated_int,
    validated_text,
)


MAX_TITLE_CHARS = 300
MAX_TEXT_CHARS = 120000
MAX_ABSTRACT_CHARS = 20000
MAX_META_CHARS = 500
MAX_QUESTION_CHARS = 5000
MAX_ANSWER_CHARS = 50000
MAX_OUTLINE_ITEMS = 50


class ReadingStore:
    def __init__(self, db_path):
        self.db_path = db_path
        with connect_database(db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS paper (
                    paper_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    authors TEXT NOT NULL DEFAULT '',
                    venue TEXT NOT NULL DEFAULT '',
                    year TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'queued',
                    abstract TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    outline TEXT NOT NULL,
                    file_name TEXT NOT NULL DEFAULT '',
                    file_path TEXT NOT NULL DEFAULT '',
                    page_count INTEGER NOT NULL DEFAULT 0,
                    extracted_text TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS paper_turn (
                    turn_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    paper_id INTEGER NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'ask',
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(paper_id) REFERENCES paper(paper_id)
                );
                """
            )
            ensure_columns(
                connection,
                "paper",
                (
                    ("file_name", "TEXT NOT NULL DEFAULT ''"),
                    ("file_path", "TEXT NOT NULL DEFAULT ''"),
                    ("page_count", "INTEGER NOT NULL DEFAULT 0"),
                    ("extracted_text", "TEXT NOT NULL DEFAULT ''"),
                ),
            )

    def add_paper(
        self,
        title,
        abstract,
        authors="",
        venue="",
        year="",
        notes="",
        outline=None,
        file_name="",
        file_path="",
        page_count=0,
        extracted_text="",
        now=None,
    ):
        name = validated_text(title, "论文标题", MAX_TITLE_CHARS, required=True)
        abstract_text = validated_text(
            abstract, "论文摘要", MAX_ABSTRACT_CHARS, required=True
        )
        authors = validated_text(authors, "论文作者", MAX_META_CHARS)
        venue = validated_text(venue, "论文来源", MAX_META_CHARS)
        year = validated_text(year, "论文年份", 20)
        notes = validated_text(notes, "论文笔记", MAX_ABSTRACT_CHARS)
        file_name = validated_text(file_name, "PDF 文件名", 255)
        file_path = validated_text(file_path, "PDF 存储名", 255)
        extracted_text = validated_text(
            extracted_text, "论文正文", MAX_TEXT_CHARS
        )
        page_count = validated_int(page_count, "PDF 页数", 0, 10000)
        outline_items = (
            [str(item).strip() for item in outline if str(item).strip()]
            if isinstance(outline, list)
            else []
        )[:MAX_OUTLINE_ITEMS] or build_paper_outline(abstract_text, notes)
        with connect_database(self.db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO paper"
                "(title, authors, venue, year, abstract, notes, outline, file_name, "
                "file_path, page_count, extracted_text, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    name,
                    authors,
                    venue,
                    year,
                    abstract_text,
                    notes,
                    "\n".join(outline_items),
                    file_name,
                    file_path,
                    page_count,
                    extracted_text,
                    now_or_default(now).strftime(DATETIME_FORMAT),
                ),
            )
            paper_id = cursor.lastrowid
        return self.get_paper(paper_id)

    def get_paper(self, paper_id):
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM paper WHERE paper_id = ?", (int(paper_id),)
            ).fetchone()
        return dict(row) if row else None

    def list_papers(self):
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                "SELECT p.paper_id, p.title, p.authors, p.venue, p.year, p.status, "
                "p.abstract, p.notes, p.outline, p.file_name, p.page_count, "
                "p.created_at, COUNT(t.turn_id) AS turn_count "
                "FROM paper p LEFT JOIN paper_turn t ON t.paper_id = p.paper_id "
                "GROUP BY p.paper_id ORDER BY p.paper_id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def public_paper(self, paper):
        if not paper:
            return None
        keys = (
            "paper_id",
            "title",
            "authors",
            "venue",
            "year",
            "status",
            "abstract",
            "notes",
            "outline",
            "file_name",
            "page_count",
            "created_at",
        )
        return {key: paper.get(key) for key in keys if key in paper}

    def set_paper_status(self, paper_id, status):
        if status not in ("queued", "reading", "done"):
            raise DomainError("论文状态不正确")
        with connect_database(self.db_path) as connection:
            cursor = connection.execute(
                "UPDATE paper SET status = ? WHERE paper_id = ?",
                (status, int(paper_id)),
            )
        return self.get_paper(paper_id) if cursor.rowcount else None

    def delete_paper(self, paper_id):
        paper = self.get_paper(paper_id)
        if not paper:
            return None
        with connect_database(self.db_path) as connection:
            connection.execute(
                "DELETE FROM paper_turn WHERE paper_id = ?", (int(paper_id),)
            )
            connection.execute(
                "DELETE FROM paper WHERE paper_id = ?", (int(paper_id),)
            )
        return paper

    def set_outline(self, paper_id, outline):
        if not isinstance(outline, (list, tuple)):
            raise DomainError("阅读卡必须是数组")
        items = [
            validated_text(item, "阅读卡条目", MAX_ANSWER_CHARS)
            for item in (outline or [])[:MAX_OUTLINE_ITEMS]
        ]
        items = [item for item in items if item]
        if not items:
            raise DomainError("优化后的阅读卡不能为空")
        with connect_database(self.db_path) as connection:
            cursor = connection.execute(
                "UPDATE paper SET outline = ? WHERE paper_id = ?",
                ("\n".join(items), int(paper_id)),
            )
        return self.get_paper(paper_id) if cursor.rowcount else None

    def add_turn(self, paper_id, mode, question, answer, now=None):
        if mode not in ("ask", "translate"):
            raise DomainError("论文问答类型不正确")
        question_limit = 20000 if mode == "translate" else MAX_QUESTION_CHARS
        question = validated_text(
            question, "论文问题或原文", question_limit, required=True
        )
        answer = validated_text(
            answer, "论文回答或翻译", MAX_ANSWER_CHARS, required=True
        )
        with connect_database(self.db_path) as connection:
            paper = connection.execute(
                "SELECT paper_id FROM paper WHERE paper_id = ?", (int(paper_id),)
            ).fetchone()
            if paper is None:
                raise DomainError("没有找到该论文")
            cursor = connection.execute(
                "INSERT INTO paper_turn"
                "(paper_id, mode, question, answer, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    int(paper_id),
                    mode,
                    question,
                    answer,
                    now_or_default(now).strftime(DATETIME_FORMAT),
                ),
            )
            turn_id = cursor.lastrowid
            row = connection.execute(
                "SELECT * FROM paper_turn WHERE turn_id = ?", (turn_id,)
            ).fetchone()
        return dict(row) if row else None

    def list_turns(self, paper_id, limit=20):
        limit = validated_int(limit, "问答记录数量", 1, 100)
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM paper_turn WHERE paper_id = ? "
                "ORDER BY turn_id DESC LIMIT ?",
                (int(paper_id), limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]


def build_paper_outline(abstract, notes=""):
    text = "{}\n{}".format(abstract or "", notes or "")
    sentences = split_sentences(text)
    groups = [
        ("研究问题", ("问题", "挑战", "目的", "背景", "针对")),
        ("方法", ("提出", "方法", "模型", "算法", "框架", "设计")),
        ("结果", ("实验", "结果", "验证", "提高", "表明")),
        ("结论与局限", ("结论", "展望", "局限", "未来")),
    ]
    outline = []
    for label, cues in groups:
        match = next(
            (
                sentence
                for sentence in sentences
                if any(cue in sentence for cue in cues)
            ),
            "",
        )
        if match:
            outline.append("{}：{}".format(label, match))
    if not outline:
        outline = ["摘要：{}".format(sentence) for sentence in sentences[:4]]
    return outline
