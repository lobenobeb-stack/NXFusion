"""Catalog identity snapshot only: no game code, upstream runtime, shaders or patches."""
import base64
REVISION='8f68e274ce3aefe4e42ac258663a9b24dfd2a88a'
# Delta-coded program ID metadata taken from the pinned public Git tree.
PACKED={
'0100':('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',514,0xfca0d135),
'0400':('oNXlgAvAhJ+APMCVj4C6AYCJj4Au4K2X/wzB/PL/FICD2oD0AYDvh4DmAYCukIAWoMjg/z6A0YyAdID69/8pof/h/zTA6KyAM6H4nf9M4MjtgJYB4LTm/xKAr+r/zQOB6tz/BOD9ooAj4dmQ/3yA8n3g4JSA1wHAnOn/GeDKkIA8wIiKgAXg2Ov/NYC+gIAtwMz4/7UBwJmWgB7gqu7+5gOg1JGBN8Dfh4Az4JvY/5gB4OuPgJkBoJqVgK0B4aP5/gzhr7WAlwHh0d3/FqDb6oAVwYWr/5wB',41,0x538ca64b)}

def ids():
    out=[]
    for prefix,(encoded,count,checksum) in PACKED.items():
        data=base64.b64decode(encoded,validate=True); group=[]; value=shift=previous=0
        for byte in data:
            value|=(byte&127)<<shift
            if byte&128:
                shift+=7
                if shift>49:raise ValueError('invalid snapshot varint')
                continue
            previous+=value>>4
            group.append(prefix+f'{(previous<<12)|(value&15):012X}')
            value=shift=0
        h=2166136261
        for byte in ('\n'.join(group)+'\n').encode('ascii'):h=((h^byte)*16777619)&0xffffffff
        if shift or len(group)!=count or group!=sorted(set(group)) or h!=checksum:raise ValueError('catalog snapshot mismatch')
        out.extend(group)
    return out
