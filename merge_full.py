from __future__ import annotations
import glob, json, os, re, collections, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(ROOT, 'base-extracted-r2')
R1 = os.path.join(ROOT, 'agent-translations-r1')
R4 = os.path.join(ROOT, 'agent-translations-r4')
REVIEW = os.path.join(ROOT, 'agent-translations-review-r4')
OUT = os.path.join(ROOT, 'base-merged-r4')

TOKEN = re.compile(r'(?:\\[nrt]|https?://\S+|###[^\s]+|(?<![\w])/[A-Za-z][\w-]*|%[-+#0-9.*]*[A-Za-z]|\{[^}]*\})')
COMMON_EN = re.compile(r'\b(?:the|and|with|this|that|when|while|your|you|are|is|was|were|for|from|into|only|click|open|close|enable|disable|select|show|hide|loading|failed|cannot|could|would|should|use|set|start|stop|settings|config|window|button|text|item|player|character)\b', re.I)
RESIDUAL_WORD = re.compile(r'\b[A-Za-z]{3,}\b')
ALLOWED_WORDS = {
    'GitHub','Discord','Dalamud','FFXIV','UI','URL','ID','NPC','BNpc','ENpc','EObj',
    'Aether','AutoDuty','AutoRetainer','GatherBuddy','Penumbra','Mare','DAD','DPS',
    'HP','MP','AP','PvP','PvE','Ctrl','Shift','Alt','Json','JSON','PNG','JPG','WebP',
}

def tolerant(path):
    try:
        raw = open(path, encoding='utf-8').read()
        try:
            return json.loads(raw), None
        except json.JSONDecodeError:
            # Several interrupted writers left a literal backslash-n after the
            # final JSON object. Repair only that exact tail.
            fixed = raw.rstrip()
            if fixed.endswith('\\n'):
                fixed = fixed[:-2].rstrip()
                return json.loads(fixed), 'trim-literal-newline'
            raise
    except Exception as e:
        return None, f'{type(e).__name__}: {e}'

def norm_candidate(d, name):
    if isinstance(d, list):
        d = {'entries': d, 'resources': [], 'attributes': []}
    if not isinstance(d, dict): return None, 'not-object'
    return d, None

def sig(s): return tuple(TOKEN.findall(s or ''))

def quality(original, translated, source):
    if not isinstance(translated, str) or not translated.strip(): return (False, 'empty', 0)
    if '\ufffd' in translated or '�' in translated: return (False, 'replacement-char', 0)
    if sig(original) != sig(translated): return (False, 'token-mismatch', 0)
    if translated == original: return (False, 'unchanged', 0)
    cjk = len(re.findall(r'[\u3400-\u9fff]', translated))
    residual = len(COMMON_EN.findall(translated))
    words = [w for w in RESIDUAL_WORD.findall(translated)
             if w not in ALLOWED_WORDS and not (any(c.isupper() for c in w[1:]) and any(c.islower() for c in w))]
    letters = len(re.findall(r'[A-Za-z]', translated))
    # A candidate that only changed one English token or leaves a sentence
    # mostly English is kept as a review item, never activated in the pack.
    if cjk == 0: return (False, 'no-cjk', 0)
    if residual >= 1 and letters > cjk: return (False, 'mixed-language', 0)
    if words: return (False, 'mixed-language', 0)
    score = (3 if source == 'review' else 2 if source == 'manual' else 1) + min(cjk, 20) / 20
    return (True, 'accepted', score)

def load_candidates():
    out = collections.defaultdict(dict)
    rejects = collections.Counter(); files = collections.Counter(); repairs=[]
    paths = [(p, 'manual') for p in glob.glob(os.path.join(R1, '*.json'))]
    paths += [(p, 'review') for p in glob.glob(os.path.join(REVIEW, '*.json'))]
    paths += [(p, 'generic') for p in glob.glob(os.path.join(R4, 'shard-*', '*.json'))]
    for path, source in paths:
        if os.path.basename(path) == 'summary.json': continue
        d, err = tolerant(path)
        if err:
            rejects['bad-json-file'] += 1; continue
        d, err = norm_candidate(d, path)
        if err:
            rejects['bad-shape'] += 1; continue
        name = os.path.splitext(os.path.basename(path))[0]
        files[source] += 1
        for sec in ('entries', 'resources', 'attributes'):
            for item in d.get(sec, []) if isinstance(d.get(sec, []), list) else []:
                o = item.get('Original') or item.get('Value') or ''
                t = item.get('Translated') or ''
                if not o or not t: continue
                ok, reason, score = quality(o, t, source)
                if not ok:
                    rejects[reason] += 1; continue
                key = (sec, item.get('Container',''), item.get('Key',''), o)
                old = out[name].get(key)
                if old is None or score > old[0]: out[name][key] = (score, t, source)
    return out, rejects, files

def main():
    os.makedirs(OUT, exist_ok=True)
    candidates, rejects, files = load_candidates()
    stats = collections.Counter(); stats['candidate_files_manual']=files['manual']; stats['candidate_files_generic']=files['generic']
    manifest=[]
    for dirpath in sorted(glob.glob(os.path.join(BASE, '*'))):
        if not os.path.isdir(dirpath): continue
        name=os.path.basename(dirpath); src=os.path.join(dirpath, name+'.json')
        if not os.path.isfile(src): stats['empty_dirs']+=1; continue
        d, err=tolerant(src)
        if err or not isinstance(d, dict): stats['bad_base']+=1; continue
        manifest.append(name); stats['packs']+=1
        cmap=candidates.get(name, {})
        for sec in ('entries','resources','attributes'):
            xs=d.get(sec, [])
            if not isinstance(xs,list): continue
            for item in xs:
                stats['items']+=1
                o=item.get('Original') or item.get('Value') or ''
                key=(sec,item.get('Container',''),item.get('Key',''),o)
                hit=cmap.get(key)
                if hit:
                    item['Translated']=hit[1]; item['Source']='agent-'+hit[2]; stats['translated']+=1
                else:
                    item.pop('Translated',None); item.pop('Source',None); stats['missing']+=1
        outp=os.path.join(OUT,name+'.json'); json.dump(d,open(outp,'w',encoding='utf-8'),ensure_ascii=False,indent=2); open(outp,'a',encoding='utf-8').write('\n')
    for k,v in rejects.items(): stats['reject_'+k]=v
    json.dump({'packs':manifest,'stats':dict(stats),'rejects':dict(rejects)},open(os.path.join(OUT,'merge-report.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
    open(os.path.join(OUT,'README.md'),'w',encoding='utf-8').write('# FireGaze extracted translation candidate\n\nThis is an isolated candidate generated from `base-extracted-r2`. It is not activated in the runtime content library. Entries failing JSON, token, replacement-character, or mixed-language checks remain untranslated and are listed in `merge-report.json`.\n')
    print(json.dumps({'stats':dict(stats),'rejects':dict(rejects)},ensure_ascii=False))
if __name__=='__main__': main()
