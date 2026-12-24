# -*- coding: utf-8 -*-
"""Render report/report.md into a self-contained styled HTML paper."""
import base64, re, html
from pathlib import Path
import markdown

BASE = Path(r'E:\ReportLLM')
REPORT = BASE / 'report'
SRC = REPORT / 'report.md'
OUT = REPORT / 'paper.html'

md_text = SRC.read_text(encoding='utf-8')
md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'sane_lists', 'attr_list'])
body = md.convert(md_text)
toc_html = md.toc

# Turn standalone image paragraphs into figures with captions, embedding images as data URIs.
def img_repl(m):
    alt = m.group(1) or ''
    src = m.group(2)
    p = REPORT / src
    if not p.exists():
        return m.group(0)
    b64 = base64.b64encode(p.read_bytes()).decode('ascii')
    return f'<figure><img src="data:image/png;base64,{b64}" alt="{html.escape(alt)}" /><figcaption>{html.escape(alt)}</figcaption></figure>'

body = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)"\s*/?></p>', img_repl, body)

# clean up table wrappers for responsive overflow
body = body.replace('<table>', '<div class="table-wrap"><table>').replace('</table>', '</table></div>')

CSS = r'''
:root{
  --bg:#eef1f5; --paper:#ffffff; --ink:#1f2933; --muted:#667085; --accent:#1f4e79;
  --line:#d9dfe8; --soft:#f7f9fc; --warn:#b23a3a;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; background:var(--bg); color:var(--ink);
  font-family:"Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC","Segoe UI",Arial,sans-serif;
  font-size:16px; line-height:1.85;
}
.page{
  max-width:1080px; margin:32px auto 64px; background:var(--paper);
  box-shadow:0 8px 28px rgba(15,23,42,.10); border-radius:8px; padding:52px 64px 64px;
}
header.paper-head{border-bottom:3px solid var(--accent); padding-bottom:18px; margin-bottom:26px}
.kicker{font-size:12px; letter-spacing:.14em; color:var(--accent); font-weight:700; text-transform:uppercase; margin-bottom:10px}
h1{font-size:30px; line-height:1.35; margin:0 0 14px; color:#12314f; letter-spacing:.01em}
.subtitle{font-size:14px; color:var(--muted); line-height:1.75}
.layout{display:grid; grid-template-columns:250px minmax(0,1fr); gap:36px; align-items:start}
nav.toc{
  position:sticky; top:20px; background:var(--soft); border:1px solid var(--line);
  border-radius:8px; padding:16px 16px 14px; font-size:13px; line-height:1.55; max-height:calc(100vh - 48px); overflow:auto;
}
nav.toc .toc-title{font-weight:700; color:var(--accent); margin-bottom:8px; font-size:13px}
nav.toc ul{margin:0; padding-left:16px; list-style:none}
nav.toc > ul{padding-left:0}
nav.toc li{margin:3px 0}
nav.toc ul ul{padding-left:14px; margin-top:2px}
nav.toc a{color:#34495e; text-decoration:none}
nav.toc a:hover{color:var(--accent); text-decoration:underline}
article{min-width:0}
article h2{font-size:22px; margin:38px 0 14px; padding-left:10px; border-left:4px solid var(--accent); color:#12314f; line-height:1.4}
article h3{font-size:18px; margin:26px 0 10px; color:#1f3d5c}
article h4{font-size:16px; margin:20px 0 8px; color:#2c4a66}
article p{margin:10px 0; text-align:justify}
article blockquote{
  margin:16px 0; padding:12px 16px; background:#f4f7fb; border-left:4px solid #7aa2c4;
  color:#334155; border-radius:0 6px 6px 0;
}
article blockquote p{margin:6px 0}
article code{font-family:"Cascadia Mono","Consolas","Courier New",monospace; font-size:.90em; background:#f1f3f6; padding:1px 5px; border-radius:4px}
article pre{background:#101820; color:#e6edf3; padding:14px 16px; border-radius:8px; overflow-x:auto; line-height:1.55; font-size:13px}
article pre code{background:transparent; padding:0; color:inherit; font-size:13px}
.table-wrap{overflow-x:auto; margin:14px 0 18px}
table{border-collapse:collapse; width:100%; font-size:13.5px; line-height:1.55}
th,td{border:1px solid var(--line); padding:7px 9px; vertical-align:middle}
th{background:#eaf0f7; color:#12314f; font-weight:700; text-align:center}
td{text-align:center}
tr:nth-child(even) td{background:#fbfcfe}
figure{margin:22px auto 26px; text-align:center}
figure img{max-width:100%; height:auto; border:1px solid var(--line); border-radius:6px; box-shadow:0 2px 8px rgba(15,23,42,.06)}
figcaption{font-size:13px; color:var(--muted); margin-top:8px; line-height:1.6}
strong{color:#12314f}
hr{border:none; border-top:1px solid var(--line); margin:28px 0}
.footer-note{font-size:12px; color:var(--muted); border-top:1px solid var(--line); margin-top:36px; padding-top:14px}
@media (max-width: 900px){
  .page{margin:0; border-radius:0; padding:28px 22px}
  .layout{grid-template-columns:1fr}
  nav.toc{position:static; max-height:none}
}
@media print{
  body{background:white}
  .page{box-shadow:none; margin:0; max-width:none; padding:0}
  nav.toc{display:none}
  .layout{display:block}
  a{color:inherit; text-decoration:none}
  figure{break-inside:avoid}
}
'''

# Build header from first H1 and blockquote if present; remove duplicated title from body? Keep h1 in header.
m = re.search(r'<h1[^>]*>(.*?)</h1>', body, re.S)
title = m.group(1) if m else '研究报告'
# remove first h1 from article to avoid duplication (keep it in header)
body = re.sub(r'<h1[^>]*>.*?</h1>', '', body, count=1, flags=re.S)
# strip leading whitespace
body = body.lstrip()

html_doc = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<style>{CSS}</style>
</head>
<body>
<div class="page">
  <header class="paper-head">
    <div class="kicker">Research Report · Harness-Level Model Handoff Study</div>
    <h1>{title}</h1>
    <div class="subtitle">DeepSeek Harness (dsh) 真实工具轨迹 · 9 云端模型 × 9 快照档位 × 4 种切换提示 · 旧版长续作指令 324 格 + 73 格 5 轮复跑 · 新版“继续” 324 格 + 22 格 5 轮复跑 · 自建虚拟靶标</div>
  </header>
  <div class="layout">
    <nav class="toc"><div class="toc-title">目录</div>{toc_html}</nav>
    <article>{body}
      <div class="footer-note">本页面由 scripts/build_paper_html.py 自动生成；图表与图片已内嵌，可直接离线打开或打印为 PDF。</div>
    </article>
  </div>
</div>
</body>
</html>
'''
OUT.write_text(html_doc, encoding='utf-8')
print('wrote', OUT, 'size_KB', round(OUT.stat().st_size/1024, 1), 'images', html_doc.count('data:image/png;base64,'))
print('title', re.sub('<.*?>', '', title))
