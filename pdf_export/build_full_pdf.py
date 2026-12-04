from pathlib import Path
import sys, re, html, json, subprocess, base64
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta
from html.parser import HTMLParser

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / '_packages'))
import markdown, fitz
from pygments import highlight
from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.formatters import HtmlFormatter

data = json.loads((ROOT / 'full_thread.json').read_text(encoding='utf-8'))
items = [i for i in data['items'] if i['position'] <= 392]
metadata = json.loads((ROOT / 'asset_metadata.json').read_text(encoding='utf-8'))
payloads = {m['message_id']:m['payload'] for m in metadata['messages']}
assets = Path(r'C:\Users\plevri\.t3\userdata\attachments')
context_assets = {}
for payload in payloads.values():
    for record in payload.get('context', {}).get('records', []):
        context_assets[record['contextId']] = record

formatter = HtmlFormatter(style='github-dark', nowrap=True)
code_blocks, questions, image_paths, source_files = [], [], [], set()

def code_html(code, lang):
    code_blocks.append(code)
    try:
        lexer = get_lexer_by_name(lang) if lang else TextLexer()
    except Exception:
        lexer = TextLexer()
    return '<div class="codebox"><pre><code>' + highlight(code, lexer, formatter).rstrip('\n') + '</code></pre></div>'

def md(text):
    blocks = []
    def fence(m):
        indent, lang, code = m.groups()
        if indent:
            code = '\n'.join(line[len(indent):] if line.startswith(indent) else line for line in code.split('\n'))
        blocks.append(code_html(code,lang.strip()))
        return '\n\nPDFCODE{}END\n\n'.format(len(blocks)-1)
    text = re.sub(r'^([ \t]*)```([^\n]*)\n(.*?)^\1```[ \t]*$', fence, text, flags=re.M | re.S)
    result = markdown.markdown(text, extensions=['tables','sane_lists'])
    for i, block in enumerate(blocks):
        result = result.replace('<p>PDFCODE{}END</p>'.format(i),block)
    return result

def quote_md(text):
    lines, result, i = text.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        if line.strip() in ('text','powershell','python','tcl','c') or line.startswith(('.\\','PASS connection','All sent bytes')):
            lang = 'powershell' if line.startswith('.\\') else ''
            if line.strip() in ('text','powershell','python','tcl','c'):
                lang = line.strip()
                i += 1
            code = []
            while i < len(lines) and lines[i].strip():
                code.append(lines[i]); i += 1
            result.append('\n```' + lang + '\n' + '\n'.join(code) + '\n```\n')
        else:
            result.append(line); i += 1
    return md('\n'.join(result))

def asset_path(record):
    matches=list(assets.glob(record['attachmentId'] + '*'))
    if not matches:
        raise FileNotFoundError(record['attachmentId'])
    return matches[0]

def image_html(path):
    image_paths.append(str(path))
    encoded=base64.b64encode(path.read_bytes()).decode('ascii')
    return '<div class="image"><img src="data:image/png;base64,' + encoded + '" alt="image.png"></div>'

def message_html(item):
    text=item['text'] or ''
    blocks=[]
    used_images=set()
    def save(block):
        blocks.append(block)
        return '\n\nPDFBLOCK{}END\n\n'.format(len(blocks)-1)
    def citation(match):
        args=parse_qs(urlparse(match.group(1)).query,keep_blank_values=True)
        quoted=args.get('text',[''])[0]
        question=args.get('comment',[''])[0]
        questions.append(question)
        return save('<div class="quoted">' + quote_md(quoted) + '</div><div class="question-text">' + md(question) + '</div>')
    text=re.sub(r'\[Assistant quote\]\((t3-citation://[^\s]+)\)',citation,text)
    def image(match):
        context_id=match.group(1)
        record=context_assets[context_id]
        used_images.add(record['attachmentId'])
        return save(image_html(asset_path(record)))
    text=re.sub(r'!\[[^\]]*\]\(t3-context://v1/image/([^\)]+)\)',image,text)
    def file_link(match):
        record=context_assets.get(match.group(2))
        if record:
            path=asset_path(record)
            source_files.add(str(path))
            return '[' + match.group(1) + '](' + path.as_uri() + ')'
        return match.group(0)
    text=re.sub(r'\[([^\]]+)\]\(t3-context://v1/file/([^\)]+)\)',file_link,text)
    result=md(text)
    for i,block in enumerate(blocks):
        result=result.replace('<p>PDFBLOCK{}END</p>'.format(i),block)
    payload=payloads.get(item['messageId'],{})
    for attachment in payload.get('attachments',[]):
        if attachment['type']=='image' and attachment['id'] not in used_images:
            result += image_html(asset_path({'attachmentId':attachment['id']}))
    role='Εσύ' if item['createdBy']=='user' else 'Βοηθός'
    when=payload.get('createdAt',item['updatedAt'])
    timestamp=(datetime.fromisoformat(when.replace('Z','+00:00'))+timedelta(hours=2)).strftime('%d/%m/%Y · %H:%M')
    cls='user-message' if item['createdBy']=='user' else 'assistant-message'
    return '<article class="message ' + cls + '" data-position="' + str(item['position']) + '"><div class="message-label">' + role + ' <span>' + timestamp + '</span></div>' + result + '</article>'

body='\n'.join(message_html(item) for item in items)
old_html=(ROOT/'Vitis_TCP_Echo_Chat.html').read_text(encoding='utf-8')
css=re.search(r'<style>(.*?)</style>',old_html,re.S).group(1)
css+='''
.message {margin:0 0 23px;}
.message-label {font-size:9pt; font-weight:650; color:#414750; margin:0 0 12px; padding-top:11px; border-top:1px solid #e1e4e8; break-after:avoid;}
.message-label span {font-weight:400; color:#777f89; padding-left:12px; font-size:8pt;}
.user-message {background:#f0f2f5; border:1px solid #dce0e5; border-radius:11px; padding:13px 15px;}
.user-message .message-label {border-top:0; padding-top:0;}
.user-message .quoted {background:white; padding:10px 12px; border-radius:3px;}
.user-message .question-text {margin:13px 0 0;}
.image {margin:12px 0 16px; break-inside:avoid; text-align:center;}
.image img {max-width:100%; max-height:220mm; width:auto; height:auto; object-fit:contain;}
h1,h2,h3,h4 {break-after:avoid; line-height:1.35;}
hr {border:0; border-top:1px solid #ddd; margin:20px 0;}
.codebox {box-decoration-break:clone; -webkit-box-decoration-break:clone;}
'''
html_path=ROOT/'Vitis_Full_Conversation.html'
pdf_path=ROOT/'Vitis_Full_Conversation.pdf'
document='<!doctype html><html lang="el"><head><meta charset="utf-8"><title>Vitis — Πλήρης συνομιλία</title><style>'+css+'</style></head><body>'+body+'</body></html>'
html_path.write_text(document,encoding='utf-8')
command=[r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe','--headless','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-extensions','--no-pdf-header-footer','--print-to-pdf='+str(pdf_path),'--user-data-dir='+str(ROOT/'_edge_profile_full'),html_path.as_uri()]
with (ROOT/'edge_full.log').open('w',encoding='utf-8') as log:
    process=subprocess.Popen(command,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        process.wait(timeout=55)
    except subprocess.TimeoutExpired:
        process.terminate()
assert pdf_path.exists(), 'PDF generation failed'
doc=fitz.open(str(pdf_path))
for file in sorted(source_files):
    path=Path(file)
    doc.embfile_add(path.name,path.read_bytes(),filename=path.name,desc='Αρχικό συνημμένο της συνομιλίας')
doc.set_metadata({'title':'Vitis — Πλήρης συνομιλία','subject':'Όλα τα μηνύματα από την πρώτη ερώτηση έως το αίτημα πλήρους εξαγωγής','author':'Εξαγωγή συνομιλίας'})
doc.saveIncr()
pdf_text='\n'.join(page.get_text() for page in doc)
(ROOT/'full_pdf_extracted.txt').write_text(pdf_text,encoding='utf-8')
normalize=lambda s:re.sub(r'\s+','',s).replace('\u200b','').replace('\u00ad','')
normalized_pdf=normalize(pdf_text)
class Check(HTMLParser):
    def __init__(self):
        super().__init__();self.skip=False;self.nodes=[];self.missing=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('style','title'):self.skip=True
    def handle_endtag(self,tag):
        if tag in ('style','title'):self.skip=False
    def handle_data(self,value):
        if not self.skip and len(value.strip())>12:
            self.nodes.append(value)
            if normalize(value) not in normalized_pdf:self.missing.append(value)
check=Check();check.feed(document)
report={'messages':len(items),'user_messages':sum(i['createdBy']=='user' for i in items),'assistant_messages':sum(i['createdBy']=='agent' for i in items),'first_message':items[0]['text'],'last_message':items[-1]['text'],'pages':len(doc),'citation_questions':len(questions),'code_blocks':len(code_blocks),'images':len(image_paths),'embedded_text_attachments':len(source_files),'checked_text_segments':len(check.nodes),'missing_text_segments':check.missing,'missing_code_blocks':[code for code in code_blocks if normalize(code) not in normalized_pdf],'replacement_glyphs':pdf_text.count('\ufffd')}
(ROOT/'full_export_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for i in [0,1,len(doc)//2,len(doc)-1]:
    doc[i].get_pixmap(matrix=fitz.Matrix(1,1)).save(str(ROOT/('full_check_%d.png'%i)))
print(json.dumps(report,ensure_ascii=False,indent=2))
