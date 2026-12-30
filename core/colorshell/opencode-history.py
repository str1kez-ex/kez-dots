"""Read OpenCode v2 session metadata without loading chat text."""
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

db = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")/"opencode/opencode.db"
today = int(datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()*1000)
stats = dict(chats=[], requestsToday=0, requestsTotal=0, todayTokens=0,
             inputTokens=0, outputTokens=0, cacheReadTokens=0, topModel="—", version="—")
if db.exists():
    con = sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=2)
    con.row_factory = sqlite3.Row
    con.execute("BEGIN")
    for row in con.execute("""
        SELECT s.*, coalesce(m.requests,0) AS requests, coalesce(m.daily,0) AS daily
        FROM session_v2 s LEFT JOIN (
            SELECT session_id, count(*) requests, sum(time_created>=?) daily
            FROM session_message WHERE type='user' GROUP BY session_id
        ) m ON s.id=m.session_id
        WHERE parent_id IS NULL AND time_archived IS NULL ORDER BY s.time_updated DESC
    """, (today,)):
        if not stats["chats"]:
            stats["version"] = row["version"]
            stats["topModel"] = (json.loads(row["model"] or "{}") or {}).get("id","—")
        stats["chats"].append(dict(id=row["id"], title=row["title"] or row["slug"],
            workspacePath=row["directory"], stepCount=row["requests"],
            modifiedText=datetime.fromtimestamp(row["time_updated"]/1000).strftime("%d.%m %H:%M"),
            isRunning=(row["time_busy"] or 0) > (row["time_idle"] or 0)))
        stats["requestsTotal"] += row["requests"]
        stats["requestsToday"] += row["daily"]
        stats["inputTokens"] += row["tokens_input"] + row["tokens_cache_write"]
        stats["cacheReadTokens"] += row["tokens_cache_read"]
        stats["outputTokens"] += row["tokens_output"] + row["tokens_reasoning"]
    for (raw,) in con.execute("""
        SELECT json_extract(m.data,'$.tokens') FROM session_message m
        JOIN session_v2 s ON s.id=m.session_id
        WHERE m.time_created>=? AND m.type='assistant'
        AND s.parent_id IS NULL AND s.time_archived IS NULL
    """, (today,)):
        tokens = json.loads(raw or "{}")
        stats["todayTokens"] += sum(tokens.get(k,0) for k in ("input","output","reasoning"))
        stats["todayTokens"] += sum((tokens.get("cache") or {}).values())
    con.close()
stats["conversations"] = len(stats["chats"])
print(json.dumps(stats))
