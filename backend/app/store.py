"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )
            # 指标取样凭据是只追加的不可变快照，单独建表，避免随业务记录被覆盖。
            db.execute(
                "CREATE TABLE IF NOT EXISTS sampling_credentials "
                "(code TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = self.read(db, module)
            token = self.active.set((db, module, records))
            try:
                yield
                db.execute(
                    "UPDATE modules SET records=? WHERE name=?",
                    (json.dumps(records, ensure_ascii=False), module),
                )
            finally:
                self.active.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, current, records = active
            return records if module == current else self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}

    # ---- 指标取样凭据：只追加、不可变，重复打开旧报告读到的永远是同一份快照 ----

    def save_credential(self, code: str, payload: dict, created_at: str) -> None:
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO sampling_credentials VALUES (?,?,?)",
                (code, json.dumps(payload, ensure_ascii=False), created_at),
            )

    def list_credentials(self) -> list[dict]:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT code, payload, created_at FROM sampling_credentials ORDER BY created_at, code"
            ).fetchall()
        result = []
        for code, encoded, created_at in rows:
            payload = json.loads(encoded)
            payload.setdefault("凭据编号", code)
            payload.setdefault("签发时间", created_at)
            result.append(payload)
        return result

    def get_credential(self, code: str) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT code, payload, created_at FROM sampling_credentials WHERE code=?",
                (code,),
            ).fetchone()
        if row is None:
            return None
        payload = json.loads(row[1])
        payload["凭据编号"] = row[0]
        payload["签发时间"] = row[2]
        return payload

    def credential_count(self) -> int:
        with closing(self.connect()) as db:
            return db.execute("SELECT COUNT(*) FROM sampling_credentials").fetchone()[0]


store = Store()
