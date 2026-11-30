"""Rebuild the evidence corpus from bundled originals and verified transcription."""
from pathlib import Path
import json,re,hashlib,subprocess
import csv
from collections import Counter
import fitz
from docx import Document
from docx.table import Table
R=Path(__file__).resolve().parents[1]
cfg=json.loads((R/'config.json').read_text(encoding='utf8'))
out=[]; sources=[];counts=Counter()
def flat(s):return re.sub(r'\s+','',s or '')
def emit(loc,s,a=None,b=None):
 if not s.strip():return
 counts[k]+=1
 out.append(dict(chunk_id=f'{k}-{counts[k]:03}',doc_id=k,title=title,source_file='raw/'+f.name,scope=scope,source_type=kind,section=loc,page_start=a,page_end=b or a,text=s.strip()))
def articles(entries):
 section='';buf=[];label='文件抬头'
 def flush():
  nonlocal buf
  if buf:emit(' / '.join(s for s in (section,label) if s),''.join(s for _,s in buf),buf[0][0],buf[-1][0]);buf=[]
 for n,s in entries:
  if re.match(r'^第[一二三四五六七八九十百]+章',s):
   flush();section=s;label='章标题';continue
  m=re.match(r'^第[一二三四五六七八九十百]+条',s)
  if m:flush();label=m[0]
  elif len(''.join(x for _,x in buf))>=520 and (re.match(r'^(（[一二三四五六七八九十0-9]+）|\d+[.、])',s) or (buf and re.search('[。；：]$',buf[-1][1]))):flush()
  buf.append((n,s))
 flush()
def cells(t):return [[flat(v) for v in row] for row in t.extract()]
def addrow(p,i,s,lab=''):emit(f'表格第{i}行'+(' / '+lab if lab else ''),s,p)
for k,pattern,title,scope,kind in cfg['sources']:
 f=next((R/'raw').glob(pattern)); sources.append(dict(doc_id=k,filename=f.name,title=title,scope=scope,source_type=kind,sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
 if k in ('DEG','SLD'):
  for line in (R/'source_notes'/('scan.tsv' if k=='DEG' else 'slides.tsv')).read_text(encoding='utf8').splitlines():
   pp,loc,s=line.split('\t');nums=[int(n) for n in pp.split('-')];emit(loc,s,nums[0],nums[-1])
 elif k=='FIN':
  d=Document(R/'source_notes/finance.docx');entries=[]
  for block in d.iter_inner_content():
   if isinstance(block,Table):
    for row in block.rows:
     cs=list(dict.fromkeys(flat(c.text) for c in row.cells));entries.append((None,'\n'+' | '.join(cs)+'\n'))
   elif block.text.strip():entries.append((None,flat(block.text)))
  articles(entries)
 elif k in ('SCH','CMP','DIS'):
  pages=subprocess.check_output(['pdftotext','-layout',str(f),'-']).decode().split('\f')
  entries=[]
  for n,p in enumerate(pages,1):
   if k=='DIS' and n==22:continue
   for l in p.splitlines():
    s=flat(l)
    if s and not re.fullmatch(r'[-－]\d+[-－]',s):entries.append((n,s))
  articles(entries)
 else:
  d=fitz.open(f)
  for n,p in enumerate(d,1):
   ts=p.find_tables().tables
   if k=='CRD':
    rect=fitz.Rect(p.rect);rect.y1=ts[0].bbox[1]-1 if ts else rect.y1
    s=flat(p.get_text(clip=rect));emit(['学术交流及必修环节总要求','社会实践','新技术综合训练营','学科竞赛与综合实践'][n-1],s,n)
    if ts:
     rows=cells(ts[0])
     for i,row in enumerate(rows[1:],2):
      if not row[-1] and n==4:row[-1]=rows[1][-1]
      addrow(n,i,'\n'.join(f'{h}：{v}' for h,v in zip(rows[0],row)),row[0])
   else:
    rows=cells(ts[0])
    if n==1:
     for i,row in enumerate(rows[2:9],3):addrow(n,i,f'期刊论文和会议论文｜{row[1]}｜分值标准：{row[2]}\n备注：'+rows[1][-1])
     for i,row in enumerate(rows[10:],11):addrow(n,i,'科技创新｜'+row[1]+'｜'+(f'授权：{row[2]}；受理：{row[3]}' if row[3] else '分值标准：'+row[2])+'\n备注：'+rows[9][-1])
    elif n==2:
     for i,row in enumerate(rows[1:5],2):addrow(n,i,'科技竞赛｜'+ '；'.join(f'{h}：{v}' for h,v in zip(rows[0][1:6],row[1:6]))+'\n备注：'+rows[0][-1])
     addrow(n,6,'其它说明：'+rows[5][1])
    elif n==3:
     cat=''
     for i,row in enumerate(rows[1:],2):
      cat=row[1] or cat;addrow(n,i,f'竞赛级别：{cat}；赛事名称：{row[2]}')
    else:
     for i,row in enumerate(rows[1:],2):addrow(n,i,'\n'.join(f'{h}：{v}' for h,v in zip(rows[0],row)))
  if k == 'SCR':
   # Append notes after the existing rows to preserve evaluation evidence IDs.
   competition_page = d[2]
   competition_table = competition_page.find_tables().tables[0]
   notes_area = fitz.Rect(competition_page.rect)
   notes_area.y0 = competition_table.bbox[3] + 1
   notes = flat(competition_page.get_text(clip=notes_area))
   if not notes:
    raise ValueError('竞赛列表第3页的备注提取为空，请核对原件。')
   emit('附件2 / 竞赛列表备注', notes, 3)
  d.close()
def write(name,rows):
 (R/name).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8')
write('chunks.jsonl',out);write('sources.jsonl',sources);print(dict(counts),len(out))
with (R/'语料预览.csv').open('w', encoding='utf-8-sig', newline='') as preview:
 writer = csv.DictWriter(preview, fieldnames=list(out[0]), lineterminator='\n')
 writer.writeheader()
 writer.writerows(out)
