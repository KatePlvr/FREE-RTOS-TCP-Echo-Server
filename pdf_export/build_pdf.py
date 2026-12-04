from pathlib import Path
import sys, re, html, json, subprocess, time
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / '_packages'))
import markdown
from pygments import highlight
from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.formatters import HtmlFormatter

SOURCE = Path(r'C:\Users\plevri\.t3\userdata\attachments\d55503f4-67b3-426b-a035-cb2e9a0baffa-854f33cb-3cd0-4f94-a8b1-2852ce07dae9-txt.txt')
source = SOURCE.read_text(encoding='utf-8')
formatter = HtmlFormatter(style='github-dark', nowrap=True)
code_blocks = []
questions = []

def render_code(code, language=''):
    code_blocks.append(code)
    try:
        lexer = get_lexer_by_name(language) if language else TextLexer()
    except Exception:
        lexer = TextLexer()
    return '<div class="codebox"><pre><code>' + highlight(code, lexer, formatter).rstrip('\n') + '</code></pre></div>'

def render_md(text):
    saved = []
    def fence(m):
        saved.append(render_code(m.group(2), m.group(1).strip()))
        return '\n\nPDFCODETOKEN{}END\n\n'.format(len(saved)-1)
    text = re.sub(r'^```([^\n]*)\n(.*?)^```\s*$', fence, text, flags=re.M | re.S)
    result = markdown.markdown(text, extensions=['tables', 'sane_lists'])
    for i, block in enumerate(saved):
        result = result.replace('<p>PDFCODETOKEN{}END</p>'.format(i), block)
    return result

def quote_text(text):
    # The citation stores displayed code as plain lines. Restore its code boxes.
    lines = text.splitlines()
    result = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip() == 'text' or line.startswith(('.\\', 'PASS connection', 'All sent bytes')):
            language = 'powershell' if line.startswith('.\\') else ''
            if line.strip() == 'text':
                i += 1
            code = []
            while i < len(lines) and lines[i].strip():
                code.append(lines[i])
                i += 1
            result.append('\n```' + language + '\n' + '\n'.join(code) + '\n```\n')
        else:
            result.append(line)
            i += 1
    return render_md('\n'.join(result))

citations = []
def citation(m):
    data = parse_qs(urlparse(m.group(1)).query, keep_blank_values=True)
    quoted = data.get('text', [''])[0]
    question = data.get('comment', [''])[0]
    questions.append(question)
    citations.append('<section class="citation"><div class="quoted">' + quote_text(quoted) + '</div><div class="question">' + render_md(question) + '</div></section>')
    return '\n\nPDFCITATIONTOKEN{}END\n\n'.format(len(citations)-1)

converted = re.sub(r'\[Assistant quote\]\((t3-citation://[^\s]+)\)', citation, source)
body = render_md(converted)
for i, citation_html in enumerate(citations):
    body = body.replace('<p>PDFCITATIONTOKEN{}END</p>'.format(i), citation_html)

# Keep the direct user question verbatim and distinguish it visually.
direct_question = 'θα μπορτούσα να τρέξω τον tcp echo server απο το vitis κατεθειαν και όχιι από το cmd? Επίσηε αυτές τις εντολές για να τιςς τρέξω από το cmd εγώ πως θα μπορόυσα να τις ξερω? τι εντολες ιεναι ?'
body = body.replace('<p>' + direct_question + '</p>', '<div class="question"><p>' + direct_question + '</p></div>')
body = re.sub(r'<p>(\d{1,2}:\d{2} [AP]M)</p>', r'<p class="timestamp">\1</p>', body)

css = '''
@page {size:A4; margin:17mm 17mm 18mm;}
* {box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact;}
body {font-family:"Segoe UI",Arial,sans-serif; font-size:10.5pt; line-height:1.55; color:#202124; margin:0;}
p {margin:0 0 11px; orphans:3; widows:3;}
p:has(>strong:only-child) {break-after:avoid; margin-top:17px;}
strong {font-weight:650;}
ul,ol {padding-left:24px; margin:8px 0 14px;}
li {padding-left:3px; margin:5px 0; orphans:2; widows:2;}
li p {margin-bottom:5px;}
a {color:#185abc; text-decoration:none; overflow-wrap:anywhere;}
code {font-family:Consolas,"Segoe UI",monospace; font-size:.94em; background:#eff1f4; border-radius:3px; padding:1px 3px; overflow-wrap:anywhere;}
.codebox {background:#0d1117; color:#e6edf3; border:1px solid #30363d; border-radius:7px; padding:12px 14px; margin:11px 0 16px; break-inside:avoid;}
pre {font-family:Consolas,"Segoe UI",monospace; font-size:9pt; line-height:1.5; margin:0; white-space:pre-wrap; overflow-wrap:anywhere; tab-size:4;}
pre code {background:transparent; color:inherit; font:inherit; padding:0; border-radius:0;}
table {border-collapse:collapse; width:100%; margin:12px 0 18px; font-size:9.6pt;}
th,td {border:1px solid #d5d9de; text-align:left; padding:8px 10px; vertical-align:top; overflow-wrap:anywhere;}
th {background:#f1f3f5; font-weight:650;}
tr {break-inside:avoid;}
thead {display:table-header-group;}
blockquote,.quoted {border-left:3px solid #c3c9d1; padding:2px 0 2px 14px; margin:12px 0; color:#454b54;}
.quoted {font-size:10pt;}
.question {background:#f0f2f5; border:1px solid #dce0e5; border-radius:12px; padding:13px 16px; margin:15px 0 18px;}
.question p:last-child,.quoted p:last-child {margin-bottom:0;}
.timestamp {font-size:8.5pt; color:#737a84; margin:16px 0 13px;}
''' + formatter.get_style_defs('pre')

document = '<!doctype html><html lang="el"><head><meta charset="utf-8"><title>Vitis — TCP Echo Server</title><style>' + css + '</style></head><body>' + body + '</body></html>'
html_path = ROOT / 'Vitis_TCP_Echo_Chat.html'
pdf_path = ROOT / 'Vitis_TCP_Echo_Chat.pdf'
html_path.write_text(document, encoding='utf-8')
(ROOT / 'export_manifest.json').write_text(json.dumps({'source':str(SOURCE), 'questions':questions, 'direct_question':direct_question, 'code_blocks':code_blocks}, ensure_ascii=False, indent=2), encoding='utf-8')
edge = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
command = [edge, '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--no-pdf-header-footer', '--print-to-pdf='+str(pdf_path), '--user-data-dir='+str(ROOT / '_edge_profile'), html_path.as_uri()]
with (ROOT / 'edge.log').open('w', encoding='utf-8') as log:
    process = subprocess.Popen(command, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        process.wait(timeout=55)
    except subprocess.TimeoutExpired:
        process.terminate()
print(json.dumps({'pdf':str(pdf_path), 'exists':pdf_path.exists(), 'bytes':pdf_path.stat().st_size if pdf_path.exists() else 0, 'citation_questions':len(questions), 'code_blocks':len(code_blocks)}, ensure_ascii=False))
