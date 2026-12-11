"""Read bounded local job reports; structural validation never implies gameplay."""
import json
from pathlib import Path


def recent_jobs(root, limit=20):
    if not isinstance(limit,int) or not 1<=limit<=100:
        raise ValueError('Limit must be between 1 and 100')
    root=Path(root).expanduser()
    if not root.is_dir():return []
    found=[]
    for p in list(root.glob('windows-*/build-report.json'))+list(root.glob('fusion075-*/build-report.json'))+list(root.glob('fusion076-*/build-report.json'))+list(root.glob('fusion077-mac-*/build-report.json')):
        try:
            if p.is_symlink() or p.parent.is_symlink() or p.stat().st_size>2*1024*1024:continue
            found.append((p.stat().st_mtime_ns,p))
        except OSError:continue
    rows=[]
    for _,p in sorted(found,reverse=True):
        try:
            d=json.loads(p.read_text(encoding='utf-8'))
            if not isinstance(d,dict) or d.get('schema')!=1:continue
            status=d.get('status')
            if status not in ('started','failed','ipa_structurally_valid','app_structurally_valid'):continue
            rows.append({'title_id':str(d.get('title_id','Unknown'))[:32],'version':str(d.get('version',''))[:32],
                         'status':status,'folder':str(p.parent),'error':str(d.get('error',''))[:600]})
        except (OSError,ValueError):continue
        if len(rows)>=limit:break
    return rows
