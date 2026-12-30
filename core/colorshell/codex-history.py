"""Read Codex usage counters and conversation metadata locally."""
import os, json, sqlite3, time
from pathlib import Path
from datetime import datetime
root = Path(os.getenv("CODEX_HOME") or Path.home()/".codex")
db = max(root.glob("state_*.sqlite"), key=lambda p:p.stat().st_mtime, default=None)
if db is None:
    print(json.dumps(dict(chats=[], conversations=0, requestsTotal=0, requestsToday=0,
        inputTokens=0, cacheReadTokens=0, outputTokens=0, todayTokens=0, topModel="—",
        version="—", missing=0, quota=dict(groupName="Codex", fiveHour=None, weekly=None,
        fetchedAtText="—", error="Истории Codex пока нет"))))
    raise SystemExit
conn = sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True, timeout=1)
conn.row_factory = sqlite3.Row
rows = conn.execute("""SELECT id, title, name, cwd, updated_at, rollout_path, model, cli_version
 FROM threads WHERE archived=0 AND source NOT LIKE '%subagent%' AND agent_role IS NULL
 ORDER BY updated_at DESC""").fetchall()
conn.close()
chats = []
today = datetime.now().date()
latest = 0
limits = {}
inp = cached = out = daily = count = daily_count = missing = 0
for row in rows:
    previous = [0,0,0]
    messages = 0
    try:
        with open(row["rollout_path"], "rb") as log:
            for line in log:
                if b'"token_count"' not in line and b'"task_started"' not in line: continue
                try:
                    event = json.loads(line)
                    if event.get("type") != "event_msg": continue
                    data = event["payload"]
                    stamp = datetime.fromisoformat(event["timestamp"]).astimezone()
                except (ValueError, KeyError): continue
                if data.get("type") == "task_started":
                    messages += 1
                    count += 1
                    daily_count += int(stamp.date()==today)
                    continue
                if data.get("type") != "token_count": continue
                rate = data.get("rate_limits") or {}
                if rate.get("limit_id","codex") == "codex" and (rate.get("primary") or rate.get("secondary")) and stamp.timestamp()>latest:
                    limits, latest = rate, stamp.timestamp()
                usage = (data.get("info") or {}).get("total_token_usage")
                if not usage: continue
                current = [usage.get(k,0) for k in ("input_tokens","cached_input_tokens","output_tokens")]
                if stamp.date()==today:
                    daily += max(0,current[0]+current[2]-previous[0]-previous[2])
                previous = current
    except OSError:
        missing += 1
        continue
    inp += previous[0]-previous[1]
    cached += previous[1]
    out += previous[2]
    title = " ".join((row["name"] or row["title"] or "Без названия").split())[:160]
    chats.append(dict(id=row["id"],title=title,workspacePath=row["cwd"],stepCount=messages,
        modifiedText=datetime.fromtimestamp(row["updated_at"]).strftime("%d.%m %H:%M")))
def bucket(minutes):
    for key in ("primary","secondary"):
        b = limits.get(key) or {}
        if b.get("window_minutes")==minutes and (b.get("resets_at") or 0)>time.time():
            return dict(resetUnix=b["resets_at"],remainingPercent=round(100-b["used_percent"],1))
hour, week = bucket(300), bucket(10080)
quota = dict(groupName="Codex " + (limits.get("plan_type") or "").capitalize(),groupModels="",
    fiveHour=hour,weekly=week,error=None if hour or week else "Нет свежих данных о лимитах",
    fetchedAtText=datetime.fromtimestamp(latest).strftime("%d.%m %H:%M") if latest else "—")
print(json.dumps(dict(chats=chats, conversations=len(chats),requestsTotal=count, requestsToday=daily_count,
    inputTokens=inp,cacheReadTokens=cached,outputTokens=out,todayTokens=daily,quota=quota,
    topModel=next((r["model"] for r in rows if r["model"]), "—"),
    version=rows[0]["cli_version"] if rows else "—",missing=missing)))
