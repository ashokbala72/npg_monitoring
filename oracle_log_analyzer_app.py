import streamlit as st
import sqlite3
import pandas as pd
import re
from pathlib import Path
from collections import Counter

# ------------------------------------------------------------
# Streamlit Setup
# ------------------------------------------------------------
st.set_page_config(page_title="Oracle Log Analyzer", layout="wide")
st.title("⚙️ Oracle Log Analyzer — Smart ML + DB Version")
st.caption("Self-learning, regex-based, and optimized for large Oracle/WebLogic logs (No LLM).")

# ------------------------------------------------------------
# Database Setup
# ------------------------------------------------------------
DB_PATH = Path("keyword_rules.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS keyword_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT UNIQUE,
            reason TEXT,
            action TEXT
        )
    """)
    conn.commit()
    conn.close()

def insert_rule(keyword, reason, action):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO keyword_rules (keyword, reason, action) VALUES (?, ?, ?)",
                (keyword.lower(), reason, action))
    conn.commit()
    conn.close()

def get_all_rules():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT keyword, reason, action FROM keyword_rules", conn)
    conn.close()
    return {row["keyword"]: (row["reason"], row["action"]) for _, row in df.iterrows()}

def seed_defaults():
    """Seed only if DB is empty."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM keyword_rules")
    count = cur.fetchone()[0]
    conn.close()

    if count == 0:
        st.info("🧩 Seeding default Oracle/WebLogic keyword rules...")
        defaults = {
            "ora-": ("Oracle DB error (syntax/privilege).", "Check alert log and correct SQL."),
            "timeout": ("Timeout — DB lock or network latency.", "Increase timeout or optimize query."),
            "connection refused": ("Listener connection refused.", "Check listener.ora and restart listener."),
            "listener": ("Listener not responding.", "Run `lsnrctl status` and restart service."),
            "file not found": ("File or path invalid.", "Validate file path and permissions."),
            "exception": ("Unhandled exception.", "Add try/except block and input validation."),
            "failure": ("Subsystem failure detected.", "Check dependent service logs."),
            "null pointer": ("Null pointer reference.", "Review object initialization."),
            "deadlock": ("Database deadlock detected.", "Kill blocking sessions and adjust transactions."),
            "disk": ("Disk space or I/O issue.", "Free space or increase disk quota."),
            "memory": ("Out-of-memory event.", "Tune JVM or add heap."),
            "cpu": ("CPU spike or saturation.", "Optimize workload or add cores."),
            "network": ("Network connectivity issue.", "Check DNS/firewall/routes."),
        }
        for k, v in defaults.items():
            insert_rule(k, v[0], v[1])

# Initialize DB
init_db()
seed_defaults()
rules = get_all_rules()
st.success(f"✅ Loaded {len(rules)} keyword mappings from DB.")

# ------------------------------------------------------------
# File Upload
# ------------------------------------------------------------
uploaded = st.file_uploader("📁 Upload Oracle/WebLogic log (.txt)", type=["txt"])
if not uploaded:
    st.stop()

text = uploaded.read().decode("utf-8", errors="ignore")
lines = text.splitlines()
pattern = re.compile(r"\[(ERROR|WARNING)\]")
records = []

for ln in lines:
    if pattern.search(ln):
        records.append(ln.strip())

if not records:
    st.warning("⚠️ No ERROR or WARNING entries found.")
    st.stop()

st.info(f"🔍 Parsed {len(records)} lines with ERROR/WARNING markers.")

# ------------------------------------------------------------
# Keyword Detection (Regex-based)
# ------------------------------------------------------------
found_keywords = []
rows = []

for line in records:
    line_lower = line.lower()
    matched_keywords = [kw for kw in rules.keys() if re.search(rf"\b{re.escape(kw)}\b", line_lower)]
    if not matched_keywords:
        matched_keywords = ["general issue"]
    found_keywords.extend(matched_keywords)
    rows.append({
        "Log Line": line,
        "Error/Warning": "ERROR" if "[error]" in line_lower else "WARNING",
        "Keyword Sighted": ", ".join(set(matched_keywords))
    })

df = pd.DataFrame(rows)

# ------------------------------------------------------------
# Add Reason/Action from DB and Learn New Keywords
# ------------------------------------------------------------
keyword_counts = Counter(found_keywords)
new_rules_added = 0
enriched_rows = []

for _, r in df.iterrows():
    reasons, actions = [], []
    for kw in [k.strip() for k in r["Keyword Sighted"].split(",")]:
        if kw in rules:
            reason, action = rules[kw]
        else:
            # Smarter fallback: shorter + context-sensitive reason/action
            reason = f"Unclassified pattern `{kw}` — needs rule review."
            action = "Check logs for recurring occurrences; define corrective rule if persistent."
            insert_rule(kw, reason, action)
            rules[kw] = (reason, action)
            new_rules_added += 1
        reasons.append(reason)
        actions.append(action)

    # Confidence = frequency-based heuristic
    confidence = round(min(1.0, keyword_counts.get(kw, 1) / 10), 2)

    enriched_rows.append({
        "Error/Warning": r["Error/Warning"],
        "Keyword Sighted": r["Keyword Sighted"],
        "Error Summary": r["Log Line"][:200],
        "Reason for Error": "; ".join(set(reasons)),
        "Action to be Taken": "; ".join(set(actions)),
        "Confidence": confidence
    })

final = pd.DataFrame(enriched_rows)

# ------------------------------------------------------------
# Pagination
# ------------------------------------------------------------
per_page = 20
pages = max(1, (len(final) - 1) // per_page + 1)
page = st.number_input("📄 Page", 1, pages, 1)
start, end = (page - 1) * per_page, min(page * per_page, len(final))

st.success("✅ Log analysis complete.")
st.dataframe(final.iloc[start:end], width="stretch", height=550)

if new_rules_added > 0:
    st.warning(f"🧠 Added {new_rules_added} new keywords to DB.")
else:
    st.info("✅ All keywords matched existing DB rules.")
