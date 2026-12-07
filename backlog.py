"""Match test leads to exact profile names, without guessing title IDs."""
import argparse,json,unicodedata
from pathlib import Path
from compatibility import catalog

def normalize(name):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKC',name).casefold() if c not in '™®©').split())

def match(entries, profiles):
    index={}
    for p in profiles: index.setdefault(normalize(p['name']),[]).append(p)
    rows=[]
    for e in entries:
        hits=index.get(normalize(e['title']),[])
        family='0400-series' if e['platform']=='switch2' else '0100-series'
        candidates=sorted({p['profile_id'] for p in hits if p['id_family_hint']==family})
        rows.append({'title':e['title'],'platform':e['platform'],'candidate_profile_ids':candidates,'status':'candidate-profile' if len(candidates)==1 else 'ambiguous' if candidates else 'unmatched','gameplay_verified':False})
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('engine',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    entries=json.loads(Path(__file__).with_name('game-test-backlog.json').read_text())['entries']
    rows=match(entries,catalog(a.engine));a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
