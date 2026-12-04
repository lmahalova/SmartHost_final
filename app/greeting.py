"""Renders the HTML page served by GET /api/v1/greeting."""
from html import escape

from .config import API_VERSION, ENDPOINTS, PROJECT_DESCRIPTION, PROJECT_NAME, TEAM

_CSS = """
:root{--bg:#f6f8fa;--card:#fff;--text:#1b2733;--muted:#5b6b7a;--accent:#0f766e;--border:#e2e8ee;
--get:#2563eb;--post:#16a34a;--put:#d97706;--delete:#dc2626;}
@media (prefers-color-scheme:dark){:root{--bg:#0f1720;--card:#16212c;--text:#e6edf3;--muted:#93a4b3;
--accent:#2dd4bf;--border:#263646;}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:2rem 1rem 3rem}
header h1{margin:0 0 .25rem;font-size:2rem}
header p{margin:.25rem 0 0;color:var(--muted)}
.status{display:inline-flex;align-items:center;gap:.5rem;margin-top:1rem;padding:.35rem .8rem;
border:1px solid var(--border);border-radius:999px;background:var(--card);font-size:.9rem}
.dot{width:.6rem;height:.6rem;border-radius:50%;background:#22c55e}
section{margin-top:1.5rem;padding:1.25rem;background:var(--card);border:1px solid var(--border);border-radius:12px}
h2{margin:0 0 .75rem;font-size:1.2rem;color:var(--accent)}
.team{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.75rem}
.member{padding:.75rem;border:1px solid var(--border);border-radius:8px}
.member strong{display:block}.member small{color:var(--muted)}
.member p{margin:.4rem 0 0;font-size:.92rem}
ul.endpoints{list-style:none;margin:0;padding:0}
ul.endpoints li{display:flex;flex-wrap:wrap;gap:.25rem .75rem;align-items:baseline;
padding:.6rem 0;border-top:1px solid var(--border)}
ul.endpoints li:first-child{border-top:0}
.m{min-width:4.5rem;text-align:center;padding:.1rem .5rem;border-radius:6px;color:#fff;
font:600 .8rem ui-monospace,Menlo,Consolas,monospace}
.GET{background:var(--get)}.POST{background:var(--post)}.PUT{background:var(--put)}.DELETE{background:var(--delete)}
code{font:.92rem ui-monospace,Menlo,Consolas,monospace;word-break:break-all}
.desc{flex-basis:100%;color:var(--muted);font-size:.92rem}
@media(min-width:640px){.desc{flex-basis:auto}}
footer{margin-top:1.5rem;color:var(--muted);font-size:.85rem}
"""


def render_greeting() -> str:
    members = "".join(
        f'<div class="member"><strong>{escape(m["name"])}</strong>'
        f'<small>Student ID: {escape(m["student_id"])}</small>'
        f'<p>{escape(m["summary"])}</p></div>'
        for m in TEAM
    )
    endpoints = "".join(
        f'<li><span class="m {escape(method)}">{escape(method)}</span>'
        f'<code>{escape(path)}</code><span class="desc">{escape(desc)}</span></li>'
        for method, path, desc in ENDPOINTS
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(PROJECT_NAME)} API</title>
<style>{_CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Welcome to {escape(PROJECT_NAME)}</h1>
    <p>{escape(PROJECT_DESCRIPTION)}</p>
    <div class="status"><span class="dot"></span>API is running &middot; version {escape(API_VERSION)}</div>
  </header>
  <section>
    <h2>Team</h2>
    <div class="team">{members}</div>
  </section>
  <section>
    <h2>Available endpoints</h2>
    <ul class="endpoints">{endpoints}</ul>
  </section>
  <footer>User accounts and apartments are stored in SQLite. Historical market data is imported separately. Interactive docs: <code>/docs</code></footer>
</div>
</body>
</html>"""
