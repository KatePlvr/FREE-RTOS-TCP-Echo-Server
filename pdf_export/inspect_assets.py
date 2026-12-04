import sqlite3
conn=sqlite3.connect('file:C:/Users/plevri/.t3/userdata/statev2.sqlite?mode=ro', uri=True)
tables=conn.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND (name LIKE '%attachment%' OR name LIKE '%image%' OR name LIKE '%message%')").fetchall()
import json
from pathlib import Path
rows=conn.execute('SELECT message_id,attachments_json,context_json FROM projection_thread_messages WHERE thread_id IN (?,?)',('c48491f1-1251-4299-bc77-0a9f2afe6ad1','d55503f4-67b3-426b-a035-cb2e9a0baffa')).fetchall()
print('Legacy rows',len(rows))
payloads=conn.execute('SELECT message_id,payload_json FROM orchestration_v2_projection_messages WHERE thread_id IN (?,?)',('c48491f1-1251-4299-bc77-0a9f2afe6ad1','d55503f4-67b3-426b-a035-cb2e9a0baffa')).fetchall()
selected=[]
for mid,raw in payloads:
    data=json.loads(raw)
    if any(t in raw for t in ['image_d2e6','15488fe4','attachments','image.png']):
        selected.append({'message_id':mid,'payload':data})
Path(__file__).with_name('asset_metadata.json').write_text(json.dumps({'legacy':rows,'messages':selected},ensure_ascii=False,indent=2),encoding='utf-8')
print('Selected asset payloads',len(selected))
for row in selected:
    print(json.dumps(row,ensure_ascii=False)[:6500])
