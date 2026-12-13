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


def internet_supported(root):
    """Check the reviewed Apple socket backend itself, including its mode reader."""
    import hashlib
    p = Path(root) / 'dm/host/hle_net_backend.c'
    if not p.is_file() or p.stat().st_size > 256 * 1024:
        return False
    data = p.read_bytes().replace(b'\r\n', b'\n')
    digest = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    return digest == 'aa5e51db406a18c8bd9eb26f4201024587687b69'


def export_game_network(root, dest, mode, peers=''):
    if mode in ('off', 'lan'):
        return export_lan(root, dest, mode == 'lan', peers)
    if mode != 'online' or peers.strip() or Path(dest).name != 'env.txt':
        raise ValueError('Internet mode takes no LAN peers. Choose a new env.txt.')
    if not internet_supported(root):
        raise ValueError('Internet mode needs the reviewed NXNative Apple socket backend.')
    with Path(dest).open('x', encoding='ascii', newline='\n') as stream:
        stream.write('DM_NETWORK=online\n')
    return Path(dest)
