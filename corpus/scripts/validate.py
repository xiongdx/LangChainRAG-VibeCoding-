from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parents[1]
def rows(p):return [json.loads(s) for s in (r/p).read_text(encoding='utf8').splitlines()]
sources=rows('sources.jsonl');chunks=rows('chunks.jsonl');db={x['chunk_id']:x for x in chunks}
for s in sources:assert hashlib.sha256((r/'raw'/s['filename']).read_bytes()).hexdigest()==s['sha256']
assert len(db)==len(chunks) and {s['doc_id'] for s in sources}=={c['doc_id'] for c in chunks}
for c in chunks:
 assert c['text'] and (r/c['source_file']).is_file()
 assert c['page_start'] is None or 1<=c['page_start']<=c['page_end']
seen=set()
for sp in ['dev','test']:
 qs=rows(f'eval/{sp}.jsonl')
 for q in qs:
  assert q['question'] not in seen;seen.add(q['question'])
  assert bool(q['gold_chunk_ids'])==q['answerable'] and all(i in db for i in q['gold_chunk_ids'])
 print(sp,len(qs),'可答',sum(q['answerable'] for q in qs),'拒答',sum(not q['answerable'] for q in qs))
print(len(sources),'份原始材料；',len(db),'个唯一片段。')
