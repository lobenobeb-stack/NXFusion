"""Private runner input staging. No upload or network access unless invoked explicitly."""
import hashlib, os, re, shutil, tempfile, urllib.parse, urllib.request
from pathlib import Path

class InputError(ValueError): pass

MAX_BYTES=32*1024**3

def digest_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def check_url(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.fragment:
        raise InputError('Use a private HTTPS direct download URL, without embedded credentials or fragment')
    return url

class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def copy_verified(stream,dest,digest,limit):
    if not re.fullmatch(r'[0-9a-fA-F]{64}',digest or ''):raise InputError('Expected 64 hexadecimal SHA-256 characters')
    if limit<=0:raise InputError('Insufficient disk space for staged input')
    dest=Path(dest)
    if dest.exists():raise InputError('Input destination already exists')
    h=hashlib.sha256();size=0
    fd,tmp=tempfile.mkstemp(prefix='.input-',dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            for block in iter(lambda:stream.read(1024*1024),b''):
                size+=len(block)
                if size>limit:raise InputError('Download exceeds input limit or available disk space')
                out.write(block);h.update(block)
        if not size or h.hexdigest()!=digest.lower():raise InputError('Input SHA-256 mismatch or empty download')
        # Reserve name exclusively, then atomically replace our reservation.
        with dest.open('xb'):pass
        try:os.replace(tmp,dest)
        except BaseException:
            dest.unlink();raise
        return size
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def stage(url,digest,dest):
    check_url(url)
    dest=Path(dest)
    if dest.suffix.lower()!='.nup':raise InputError('Only a prepared NUP input is supported by this runner route')
    if not re.fullmatch(r'[0-9a-fA-F]{64}',digest or ''):raise InputError('Expected 64 hexadecimal SHA-256 characters')
    limit=min(MAX_BYTES,shutil.disk_usage(dest.parent).free-4*1024**3)
    if limit<=0:raise InputError('Runner lacks even the minimum 4 GiB reserve')
    try:
        with urllib.request.build_opener(HTTPSRedirect()).open(url,timeout=60) as response:
            check_url(response.geturl())
            length=response.headers.get('Content-Length')
            if length and int(length)>limit:raise InputError('Input exceeds disk budget; choose a larger runner')
            return copy_verified(response,dest,digest,limit)
    except InputError:raise
    except (OSError,ValueError):raise InputError('Private HTTPS download failed; check the secret, direct download access, and disk space') from None

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);a=p.parse_args()
    try:print('Verified input bytes:',stage(os.environ.get('GAME_NUP_URL',''),os.environ.get('GAME_NUP_SHA256',''),a.destination))
    except (InputError,OSError):p.exit(2,'Private input staging failed; verify URL, SHA-256 and available space. No URL logged.\n')
