"""Local-only launcher configuration; no authentication or remote servers."""
import re
import ipaddress
from pathlib import Path


def lan_documented(root):
    """Check this checkout's documented settings contract, not the latest web docs.
    This is a capability hint, not a gameplay or entitlement test.
    """
    p=Path(root)/'docs'/'settings.md'
    if not p.is_file():return False
    return any(re.search(r'\|\s*LAN play\s*\|\s*`DM_NETWORK`\s*\|\s*`lan`(?:\s*,|\s*\|)',line,re.I)
               for line in p.read_text(encoding='utf-8',errors='replace').splitlines())


def peers_documented(root):
    p=Path(root)/'docs'/'settings.md'
    return p.is_file() and any(re.search(r'\|\s*Players on this network\s*\|\s*`DM_LAN_PEERS`\s*\|',line,re.I) for line in p.read_text(encoding='utf-8',errors='replace').splitlines())


def local_peers(value):
    """Only private/link-local IPv4 literals; no DNS, URLs or public servers."""
    if not isinstance(value,str):raise ValueError('Enter comma-separated local IPv4 addresses')
    if not value.strip():return []
    fields=value.split(',')
    if len(fields)>16:raise ValueError('At most 16 LAN peers')
    networks=tuple(ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','169.254.0.0/16'))
    out=[]
    for f in fields:
        try:a=ipaddress.IPv4Address(f.strip())
        except ValueError:raise ValueError('Use only local IPv4 addresses') from None
        if not any(a in n for n in networks):raise ValueError('Public, loopback and non-local addresses are not supported')
        if str(a) not in out:out.append(str(a))
    return out


def export_lan(root,dest,enabled,peers=""):
    """Write a NEW env.txt; never clobber an existing game's settings."""
    if type(enabled) is not bool:raise ValueError('Choose LAN or Off')
    if not lan_documented(root):raise ValueError('Selected runtime does not document DM_NETWORK=lan; LAN not enabled.')
    addresses=local_peers(peers)
    if addresses and (not enabled or not peers_documented(root)):raise ValueError('Manual LAN peers require LAN enabled and a runtime documenting DM_LAN_PEERS')
    dest=Path(dest)
    if dest.name!='env.txt':raise ValueError('Export to a new file named env.txt')
    with dest.open('x',encoding='utf-8',newline='\n') as f:
        f.write('DM_NETWORK='+('lan' if enabled else 'off')+'\n')
        if addresses:f.write('DM_LAN_PEERS='+','.join(addresses)+'\n')
    return dest
