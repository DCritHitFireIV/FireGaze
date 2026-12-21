from __future__ import annotations
import glob, json, os, re, collections

ROOT=os.path.dirname(os.path.abspath(__file__)); PACKS=os.path.join(ROOT,'base-merged-r4')
TOKEN=re.compile(r'(?:\\[nrt]|https?://\S+|###[^\s]+|(?<![\w])/[A-Za-z][\w-]*|%[-+#0-9.*]*[A-Za-z]|\{[^}]*\})')
bad=[]; stats=collections.Counter(); plugin_count=0
for p in sorted(glob.glob(os.path.join(PACKS,'*.json'))):
    name=os.path.basename(p)
    try: d=json.load(open(p,encoding='utf-8'))
    except Exception as e: bad.append((name,'json',str(e))); continue
    if name=='index.json':
        plugin_count=len((d.get('plugins') or {})); continue
    if not isinstance(d,dict) or not all(k in d for k in ('entries','resources','attributes')):
        bad.append((name,'schema','missing sections')); continue
    stats['packs']+=1
    for sec in ('entries','resources','attributes'):
        if not isinstance(d.get(sec),list): bad.append((name,sec,'not-list')); continue
        for i,x in enumerate(d[sec]):
            stats['items']+=1; o=x.get('Original') or x.get('Value') or ''; t=x.get('Translated') or ''
            if '\ufffd' in t or '�' in t: bad.append((name,sec+':'+str(i),'replacement')); continue
            if t:
                stats['translated']+=1
                if TOKEN.findall(o)!=TOKEN.findall(t): bad.append((name,sec+':'+str(i),'token'))
            else: stats['missing']+=1
print(json.dumps({'plugin_count':plugin_count,'stats':dict(stats),'bad_count':len(bad),'bad_sample':bad[:20]},ensure_ascii=False))
if bad: raise SystemExit(1)
