"""Independent Linux software-OpenGL decoder for bounded linear LDR ASTC 4x4.
Runs Mesa in an isolated subprocess, never loads a GPU driver into Studio.
This is a CPU readback test, not a Metal/device test or a substitute for astcenc.
"""
import ctypes as C
import os
import subprocess
import sys
from pathlib import Path
from .texture import validate_astc


def _decode(data):
    if sys.platform != 'linux':
        raise ValueError('Mesa software ASTC verifier requires Linux with EGL and OpenGL')
    if len(data)<16:raise ValueError('Truncated ASTC file')
    w=int.from_bytes(data[7:10],'little');h=int.from_bytes(data[10:13],'little')
    if not 1<=w<=8192 or not 1<=h<=8192 or w*h>16777216 or data[4:7]!=b'\x04\x04\x01':
        raise ValueError('Only bounded linear ASTC 4x4 supported')
    validate_astc(data,w,h)
    os.environ['EGL_PLATFORM']='surfaceless';os.environ['LIBGL_ALWAYS_SOFTWARE']='1'
    e=C.CDLL('libEGL.so.1');g=C.CDLL('libGL.so.1')
    P=C.c_void_p;I=C.c_int;U=C.c_uint
    def fn(lib,name,ret,*args):
        f=getattr(lib,name);f.restype=ret;f.argtypes=args;return f
    d=fn(e,'eglGetDisplay',P,P)(None);major=I();minor=I()
    if not d or not fn(e,'eglInitialize',U,P,C.POINTER(I),C.POINTER(I))(d,C.byref(major),C.byref(minor)):
        raise ValueError('EGL initialization failed')
    ctx=None;t=U()
    try:
        if not fn(e,'eglBindAPI',U,U)(0x30a2):raise ValueError('Desktop OpenGL binding failed')
        # Mesa surfaceless context with EGL_KHR_no_config_context.
        ext=fn(e,'eglQueryString',C.c_char_p,P,I)(d,0x3055) or b''
        if b'EGL_KHR_no_config_context' not in ext.split() and b'EGL_MESA_configless_context' not in ext.split():
            raise ValueError('Mesa configless context extension unavailable')
        if b'EGL_KHR_surfaceless_context' not in ext.split():raise ValueError('EGL surfaceless context unavailable')
        attr=(I*5)(0x3098,3,0x30fb,3,0x3038)
        ctx=fn(e,'eglCreateContext',P,P,P,P,C.POINTER(I))(d,None,None,attr)
        if not ctx or not fn(e,'eglMakeCurrent',U,P,P,P,P)(d,None,None,ctx):raise ValueError('OpenGL context unavailable')
        gs=fn(g,'glGetString',C.c_char_p,U)
        renderer=(gs(0x1f01) or b'').decode('ascii','replace');version=(gs(0x1f02) or b'').decode('ascii','replace')
        if 'mesa' not in version.lower() or not any(s in renderer.lower() for s in ('llvmpipe','softpipe')):raise ValueError('Expected Mesa software renderer, got '+renderer)
        n=I();fn(g,'glGetIntegerv',None,U,C.POINTER(I))(0x821d,C.byref(n));getext=fn(g,'glGetStringi',C.c_char_p,U,U)
        if not any(getext(0x1f03,i)==b'GL_KHR_texture_compression_astc_ldr' for i in range(n.value)):raise ValueError('ASTC LDR extension unavailable')
        fn(g,'glGenTextures',None,I,C.POINTER(U))(1,C.byref(t));fn(g,'glBindTexture',None,U,U)(0x0de1,t)
        payload=data[16:];err=fn(g,'glGetError',U)
        fn(g,'glCompressedTexImage2D',None,U,I,U,I,I,I,I,P)(0x0de1,0,0x93b0,w,h,0,len(payload),C.c_char_p(payload))
        if err():raise ValueError('OpenGL rejected ASTC upload')
        out=(C.c_ubyte*(w*h*4))();fn(g,'glGetTexImage',None,U,I,U,U,P)(0x0de1,0,0x1908,0x1401,out)
        if err():raise ValueError('OpenGL ASTC readback failed')
        return bytes(out),renderer+'; '+version
    finally:
        if ctx:
            if t.value:fn(g,'glDeleteTextures',None,I,C.POINTER(U))(1,C.byref(t))
            fn(e,'eglMakeCurrent',U,P,P,P,P)(d,None,None,None)
            fn(e,'eglDestroyContext',U,P,P)(d,ctx)
        fn(e,'eglTerminate',U,P)(d)


def decode(data):
    """Use an isolated process and check exact output dimensions."""
    if len(data)<16 or len(data)>16777232:raise ValueError('ASTC payload exceeds verifier bounds')
    w=int.from_bytes(data[7:10],'little');h=int.from_bytes(data[10:13],'little')
    if not 1<=w<=8192 or not 1<=h<=8192 or w*h>16777216:raise ValueError('Invalid ASTC dimensions')
    validate_astc(data,w,h)
    try:r=subprocess.run([sys.executable,'-m','fusioncore.mesa_astc'],input=data,capture_output=True,timeout=120,cwd=Path(__file__).resolve().parent.parent)
    except subprocess.TimeoutExpired as exc:raise ValueError('Mesa decode timed out') from exc
    if r.returncode or len(r.stdout)!=w*h*4:raise ValueError('Mesa decode failed: '+r.stderr.decode('utf-8','replace')[-1000:])
    return r.stdout,r.stderr.decode('utf-8','replace').strip()


if __name__=='__main__':
    try:
        data=sys.stdin.buffer.read(16777233)
        if len(data)>16777232:raise ValueError('ASTC payload exceeds verifier bounds')
        raw,backend=_decode(data);sys.stdout.buffer.write(raw);print(backend,file=sys.stderr)
    except (ValueError,OSError) as exc:
        print(str(exc),file=sys.stderr);sys.exit(2)
