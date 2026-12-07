"""SteamGridDB v2 artwork client. Only sends game names/IDs, never game files.
API token is supplied by the user and kept in memory by the desktop UI.
"""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

API = 'https://www.steamgriddb.com/api/v2/'
MAX_ART = 8 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_url(url, limit, headers=None):
    req = Request(url, headers={'User-Agent': 'NXFusion-Beta/0.31', **(headers or {})})
    with build_opener(NoRedirect()).open(req, timeout=20) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError('SteamGridDB response exceeds size limit')
        return data


def normalize(name):
    return ''.join(c for c in str(name).casefold() if c.isalnum())


def image_suffix(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return '.png'
    if data.startswith(b'\xff\xd8\xff'): return '.jpg'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP': return '.webp'
    raise ValueError('Unsupported artwork image format')


def cdn_url(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.netloc == 'cdn.steamgriddb.com' and p.path.startswith('/') and not p.fragment


class ArtworkClient:
    def __init__(self, token, cache, fetch=read_url):
        self.token = token.strip()
        if not self.token or any(c.isspace() for c in self.token):
            raise ValueError('Enter your SteamGridDB API key in Settings')
        self.cache = Path(cache)
        self.fetch = fetch

    def api(self, route, params=None):
        url = API + route + ('?' + urlencode(params) if params else '')
        try:
            response = json.loads(self.fetch(url, MAX_JSON, {'Authorization': 'Bearer '+self.token}))
        except OSError as e:
            raise ValueError('SteamGridDB request failed; check your connection, API key or rate limit') from e
        if not isinstance(response, dict) or response.get('success') is not True or not isinstance(response.get('data'), list):
            raise ValueError('SteamGridDB returned no usable result')
        return response['data']

    def search(self, title):
        rows = self.api('search/autocomplete/' + quote(title.strip()[:120], safe=''))
        return [(x['id'], x['name']) for x in rows if isinstance(x,dict) and type(x.get('id')) is int and x['id'] > 0 and isinstance(x.get('name'),str)][:25]

    def exact_id(self, title):
        matches = [i for i,n in self.search(title) if normalize(n)==normalize(title)]
        if len(set(matches)) != 1:
            raise ValueError('No unique exact SteamGridDB match. Choose Find artwork to select the correct game.')
        return matches[0]

    def download(self, url):
        if not isinstance(url,str) or not cdn_url(url):
            raise ValueError('Untrusted artwork URL')
        # Never send the API token to the image CDN.
        data = self.fetch(url, MAX_ART, None)
        ext = image_suffix(data)
        self.cache.mkdir(parents=True, exist_ok=True)
        path = self.cache / (hashlib.sha256(data).hexdigest()+ext)
        if not path.exists():
            fd,tmp = tempfile.mkstemp(dir=self.cache)
            try:
                with os.fdopen(fd,'wb') as f: f.write(data)
                os.replace(tmp,path)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
        return str(path)

    def assets(self, game_id):
        if type(game_id) is not int or game_id <= 0: raise ValueError('Invalid SteamGridDB game ID')
        result = {'sgdb_id':game_id}
        for kind,field in [('heroes','hero'),('grids','cover'),('icons','icon')]:
            params = {'nsfw':'false','humor':'false','types':'static','mimes':'image/png,image/jpeg,image/webp'}
            if kind == 'grids': params['dimensions']='920x430,460x215'
            try: rows = self.api(f'{kind}/game/{game_id}',params)
            except ValueError: continue
            # Exclude explicitly mature, humorous or animated entries.
            rows = [r for r in rows if isinstance(r,dict) and not r.get('nsfw') and not r.get('humor') and not r.get('epilepsy') and isinstance(r.get('url'),str) and cdn_url(r['url'])]
            rows.sort(key=lambda r: r.get('score',0) if isinstance(r.get('score'),(int,float)) else 0,reverse=True)
            for row in rows[:3]:
                try:
                    result[field] = self.download(row['url'])
                    result[field+'_source'] = row['url']
                    break
                except (ValueError,OSError): continue
        if len(result)==1: raise ValueError('No suitable SteamGridDB artwork was downloaded')
        return result
