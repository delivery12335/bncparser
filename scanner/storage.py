from pathlib import Path

import aiosqlite


class Store:
    async def open(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = await aiosqlite.connect(path, isolation_level=None)
        await self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS sales (
            uid INTEGER PRIMARY KEY,
            lo INTEGER DEFAULT 174000,
            hi INTEGER DEFAULT 222000,
            minimum INTEGER DEFAULT 5000000,
            maximum INTEGER DEFAULT 9000000,
            active INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS delivered (
            uid INTEGER,
            ad TEXT,
            PRIMARY KEY (uid, ad)
        );
        """)

    async def register(self, uid: int):
        # Older databases used an open upper limit. Keep existing profiles intact.
        await self.db.execute(
            "INSERT OR IGNORE INTO sales(uid,lo,hi) VALUES(?,174000,222000)", (uid,)
        )

    async def set_active(self, uid: int, enabled: bool):
        await self.db.execute("UPDATE sales SET active=? WHERE uid=?", (enabled, uid))

    async def set_range(self, uid: int, low: int, high: int, *, price: bool):
        sql = (
            "UPDATE sales SET lo=?,hi=? WHERE uid=?"
            if price
            else "UPDATE sales SET minimum=?,maximum=? WHERE uid=?"
        )
        await self.db.execute(sql, (low, high, uid))

    async def seen(self, uid: int, ids):
        if not ids:
            return set()
        placeholders = ",".join("?" for _ in ids)
        rows = await self.db.execute_fetchall(
            f"SELECT ad FROM delivered WHERE uid=? AND ad IN ({placeholders})",  # noqa: S608
            (uid, *ids),
        )
        return {ad for (ad,) in rows}

    async def mark_sent(self, uid: int, batch):
        await self.db.executemany(
            "INSERT OR IGNORE INTO delivered VALUES(?,?)",
            [(uid, ad.ad_id) for ad in batch],
        )

    async def settings(self, uid):
        rows = await self.db.execute_fetchall(
            "SELECT lo,hi,minimum,maximum,active FROM sales WHERE uid=?", (uid,)
        )
        return rows[0] if rows else (174000, 222000, 5000000, 9000000, 0)

    async def subscribers(self, ids):
        rows = await self.db.execute_fetchall("SELECT uid FROM sales WHERE active=1")
        return [uid for (uid,) in rows if ids is None or uid in ids]
