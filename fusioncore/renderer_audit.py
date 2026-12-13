"""Read-only source audit for the reviewed Windows NVN renderer revision.
Source verification is not a compilation, GPU or game test.
"""
import hashlib
from pathlib import Path

PIN = 'e327bb3384121a619985fae5c620bebf0f4a98eb'
BLOBS = {
    'dm/gfx/nvn/nvn_mtl.m': 'b9fef5ebae837e52bcf5a628c7b3605e101bc401',
    'dm/gfx/tex/bc_soft.c': '087229e74f49ab7dd1c3846a440a0e8a959255a3',
    'dm/gfx/tex/bc_soft.h': '18b0f0ba0d685fd814cf5ac79d51a7611566aef6',
    'dm/gfx/tex/bc_tables.inc': '65d058a911e806c907bd4e50db8faca7b925d5cb',
    'dm/gfx/tex/nvn_fmt_mtl.c': 'bd220e2fc4678baaccd211db1ad6ffc7a49ed2ea',
    'dm/ios/Sources/main.m': '312c6c63f48937758125b9dde1f1477fc9a28931',
    'win/build_app.py': '4d5cb6a33d190ac2a37f7af9fd591c68540d824c',
}

def blob_id(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data).hexdigest()

def audit(root):
    root=Path(root).resolve(); files=[]
    experimental=False;gpu_hook=False
    for rel, expected in BLOBS.items():
        path=root/rel
        actual=None; state='missing'
        # Do not follow a symlink outside the selected source tree.
        if path.is_file() and path.resolve().is_relative_to(root):
            if path.stat().st_size>16*1024*1024: state='oversized'
            else:
                data=path.read_bytes();actual=blob_id(data);state='exact' if actual==expected else 'changed'
                if state=='changed' and rel=='dm/gfx/tex/bc_soft.c':
                    from .runtime_patch import MARK,LEGACY_MARK,transform
                    if MARK.encode() in data or LEGACY_MARK.encode() in data:
                        import subprocess
                        try:
                            r=subprocess.run(['git','-C',str(root),'show',f'{PIN}:{rel}'],capture_output=True,timeout=15)
                            if r.returncode==0 and data in (transform(r.stdout),transform(r.stdout,legacy=True)):
                                state='reviewed_experimental_patch';experimental=True
                        except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired):pass
                if state=='changed' and rel=='dm/gfx/nvn/nvn_mtl.m':
                    from .nvn_gpu_patch import legacy_hook, transform as gpu_transform
                    import subprocess
                    try:
                        r=subprocess.run(['git','-C',str(root),'show',f'{PIN}:{rel}'],capture_output=True,timeout=15)
                        if r.returncode==0 and (data==gpu_transform(r.stdout) or legacy_hook(data)):
                            state='reviewed_gpu_hook';gpu_hook=True
                    except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired):pass
        files.append({'path':rel,'status':state,'expected_git_blob':expected,'actual_git_blob':actual})
    exact=all(f['status']=='exact' for f in files)
    recognized=all(f['status'] in ('exact','reviewed_experimental_patch','reviewed_gpu_hook') for f in files)
    experimental=experimental and recognized;gpu_hook=gpu_hook and recognized
    return {'schema':1,'reviewed_revision':PIN,'source_path':str(root),'status':'reviewed_source_present' if exact else 'reviewed_gpu_hook_present' if gpu_hook else 'reviewed_experimental_patch_present' if experimental else 'source_unverified',
            'files':files,'source_features':{
                'device_bc_capability_selection':recognized,'native_bc_path':recognized,
                'bc1_bc7_cpu_software_decode':recognized,'cpu_astc_bc1_bc2_bc3_bc7':recognized,
                'bc4_bc5_channel_fallback':recognized,'srgb_format_remap':recognized,
                'nvn_upload_call_sites':recognized,'ios_bc_startup_guard_removed_by_fork':recognized},
            'experimental_cpu_astc_patch':experimental,'opt_in_gpu_hook_source_present':gpu_hook,'gpu_astc_verified':False,'metal_compilation_verified':False,'older_iphone_gameplay_verified':False,
            'note':'Exact matches attest to seven reviewed source files, not the full build tree. The recognized experimental patch changes CPU weight selection only. False feature values mean unverified, not necessarily absent. The optional GPU hook is a source integration only, default off; Metal compilation and gameplay are not verified.'}
