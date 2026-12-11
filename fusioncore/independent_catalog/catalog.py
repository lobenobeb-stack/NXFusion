"""Independent metadata registry. No third-party runtime is imported or executed."""
import concurrent.futures, contextlib, html, json, re, sqlite3, urllib.request
from pathlib import Path
from .snapshot import REVISION, ids
REPO='seedds/nxnative'  # metadata source only, not the build backend
API='https://api.github.com/repos/'+REPO
RAW='https://raw.githubusercontent.com/'+REPO+'/'
TITLE=re.compile(r'(?:0100|0400)[0-9A-F]{12}\Z')
COMMIT=re.compile(r'[0-9a-f]{40}\Z')
BID=re.compile(r'[0-9a-fA-F]{32}\Z')
VERSION=re.compile(r'v(?:0|[1-9][0-9]{0,9})\Z')
MODULE=re.compile(r'(?:main|sdk|rtld|subsdk[0-9]{1,3})\Z')
PROFILE=re.compile(r'dm/games/((?:0100|0400)[0-9A-F]{12})/game\.tsv\Z')
MAX=16*1024*1024

def get(url,limit=MAX):
    # Every URL is assembled internally from a checked revision/title. No game URLs or tokens.
    if not (url.startswith(API+'/') or url.startswith(RAW)):raise ValueError('unexpected metadata URL')
    req=urllib.request.Request(url,headers={'User-Agent':'NXFusion-independent-catalog/1','Accept':'application/json' if url.startswith(API) else 'text/plain'})
    with urllib.request.urlopen(req,timeout=30) as response:
        if not (response.geturl().startswith(API+'/') or response.geturl().startswith(RAW)):raise ValueError('unexpected redirect')
        data=response.read(limit+1)
    if len(data)>limit:raise ValueError('metadata response too large')
    return data.decode('utf-8')

def valid_revision(rev):
    if not COMMIT.fullmatch(rev):raise ValueError('Use a full 40-character commit SHA')
    return rev

def latest(fetch=get):
    return valid_revision(json.loads(fetch(API+'/commits/main'))['sha'])

def profile_ids(tree):
    if tree.get('truncated') is not False:raise ValueError('incomplete upstream tree; refusing partial catalog')
    found=[]
    for item in tree['tree']:
        m=PROFILE.fullmatch(item['path'])
        if m:
            if item.get('type')!='blob' or item.get('mode')!='100644':raise ValueError('profile is not a regular data file')
            found.append(m.group(1))
    if not found or len(found)!=len(set(found)):raise ValueError('empty or duplicate profile catalog')
    return sorted(found)

def clean(value):
    return ' '.join(html.unescape(value).split())[:300]

def names_from_table(text):
    # Extract factual table cells only, never copy game notes or scripts.
    names={}
    for line in text.splitlines():
        if not line.startswith('| '):continue
        m=re.match(r'^\|\s*\[(.*?)\]\(((?:0100|0400)[0-9A-F]{12})/README\.md(?:#[^)]*)?\)\s*\|\s*`([0-9A-F]{16})`\s*\|\s*([^|]*)\|',line)
        if m and m[2]==m[3]:
            if m[2] in names:raise ValueError('duplicate table title')
            names[m[2]]=(clean(m[1]),clean(m[4]).split(' (',1)[0])
    return names

def parse_profile(text,title):
    if not TITLE.fullmatch(title):raise ValueError('invalid title ID')
    name=''; builds={}; declared=None
    for line in text.splitlines():
        if not line or line.lstrip().startswith('#'):continue
        key,*values=line.split('\t')
        if key=='title_id' and values:declared=values[0].strip().upper()
        elif key=='name' and values:name=clean(values[0])
        elif key=='build' and len(values)>=2 and VERSION.fullmatch(values[0]):
            version=values[0]; modules={}
            if version in builds:raise ValueError('duplicate version')
            for item in values[2:]:
                mod,sep,bid=item.partition('=')
                if sep and MODULE.fullmatch(mod):
                    if mod in modules or not BID.fullmatch(bid):raise ValueError('invalid executable metadata')
                    modules[mod]=bid.lower()
            if 'main' in modules:builds[version]={'display':clean(values[1]),'modules':modules}
    if declared is not None and declared!=title:raise ValueError('profile identity mismatch')
    return name,builds

def record(title,name='',display='',builds=None):
    return {'title_id':title,'name':name or title,'display_version':display,'platform':'Switch 2' if title.startswith('0400') else 'Switch','program_index':int(title[-3:],16),'builds':builds or {},'independent_status':'untested'}

def offline():
    names=dict(line.split('\t',1) for line in Path(__file__).with_name('switch2_names.tsv').read_text(encoding='utf-8').splitlines())
    if set(names)!={x for x in ids() if x.startswith('0400')}:raise ValueError('Switch 2 name inventory mismatch')
    return [record(x,names.get(x,'')) for x in ids()]

def sync(revision,fetch=get,all_builds=False):
    revision=valid_revision(revision)
    wanted=profile_ids(json.loads(fetch(API+'/git/trees/'+revision+'?recursive=1')))
    if revision==REVISION and wanted!=ids():raise ValueError('pinned tree differs from embedded inventory')
    names=names_from_table(fetch(RAW+revision+'/dm/games/README.md'))
    rows=[record(title,*names.get(title,('',''))) for title in wanted]
    if all_builds or any(r['name']==r['title_id'] for r in rows):
        def enrich(row):
            if not all_builds and row['name']!=row['title_id']:return row
            title=row['title_id'];name,builds=parse_profile(fetch(RAW+revision+'/dm/games/'+title+'/game.tsv',512*1024),title)
            return record(title,name or row['name'],row['display_version'],builds)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(enrich,rows))
    return rows

def validate(rows):
    titles=[r['title_id'] for r in rows]
    if not titles or titles!=sorted(set(titles)) or any(not TITLE.fullmatch(x) for x in titles):raise ValueError('invalid catalog identity/order')
    for r in rows:
        if r['independent_status']!='untested':raise ValueError('no runtime evidence supplied')
        if r['program_index']!=int(r['title_id'][-3:],16) or r['platform']!=('Switch 2' if r['title_id'].startswith('0400') else 'Switch'):raise ValueError('inconsistent platform/program index')
        for v,b in r['builds'].items():
            if not VERSION.fullmatch(v) or 'main' not in b['modules'] or any(not MODULE.fullmatch(m) or not BID.fullmatch(x) for m,x in b['modules'].items()):raise ValueError('invalid build metadata')
    return {'profile_count':len(rows),'switch_profiles':sum(x.startswith('0100') for x in titles),'switch2_profiles':sum(x.startswith('0400') for x in titles),'indexed_program_profiles':sum(int(x[-3:],16)!=0 for x in titles),'profiles_with_main_build_ids':sum(bool(r['builds']) for r in rows),'named_profiles':sum(r['name']!=r['title_id'] for r in rows),'independent_playable_verified':0,'goal':1000}

def check_input(row,version,actual):
    """Compare metadata supplied by an independent reader; not a runtime test."""
    b=row['builds'].get(version)
    if not b:return {'status':'no_reference_build','matches':False}
    missing=[k for k,v in b['modules'].items() if actual.get(k,'').lower()!=v]
    return {'status':'module_ids_match' if not missing else 'module_ids_mismatch','matches':not missing,'mismatched_modules':missing}

def export(rows,revision,out):
    counts=validate(rows);revision=valid_revision(revision);out=Path(out)
    if out.exists():raise FileExistsError('Choose a new output directory; existing reports are never overwritten')
    out.mkdir(parents=True)
    report={'schema':1,'metadata_source':REPO,'source_revision':revision,'summary':counts,'profiles':rows}
    (out/'catalog.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (out/'title-ids.txt').write_bytes(('\n'.join(r['title_id'] for r in rows)+'\n').encode('ascii'))
    with contextlib.closing(sqlite3.connect(out/'catalog.sqlite')) as db:
        db.executescript((Path(__file__).with_name('schema.sql')).read_text(encoding='utf-8'))
        db.executemany('INSERT INTO profiles VALUES(?,?,?,?,?,?)',[(r['title_id'],r['name'],r['display_version'],r['platform'],r['program_index'],r['independent_status']) for r in rows])
        db.executemany('INSERT INTO modules VALUES(?,?,?,?)',[(r['title_id'],v,m,bid) for r in rows for v,b in r['builds'].items() for m,bid in b['modules'].items()])
        if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise RuntimeError('SQLite integrity failure')
        db.commit()
    # JSON is data, not script. Escape angle brackets to prevent closing the script element.
    source=Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    payload=json.dumps(report,ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    (out/'index.html').write_text(source.replace('/*CATALOG_DATA*/',payload),encoding='utf-8')
    return counts
