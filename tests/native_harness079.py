"""Run C fixture tests with platform-appropriate compiler options."""
import os, shutil, subprocess, tempfile
from pathlib import Path

def run_c_fixture(code, root):
    # MinGW's GCC on the Windows runner lacks ASan/UBSan; still execute every
    # parser/relocation assertion. Apple/Linux retain both sanitizer runs.
    windows = os.name == 'nt'
    compilers = ('gcc',) if windows else ('gcc', 'clang')
    for compiler in compilers:
        cc = shutil.which(compiler)
        if cc is None:
            raise RuntimeError('Required C test compiler is missing: ' + compiler)
        with tempfile.TemporaryDirectory(prefix='fusion-native-c-') as d:
            p = Path(d); src = p/'fixture.c'
            src.write_text(code, encoding='utf-8')
            exe = p/('fixture.exe' if windows else 'fixture')
            flags = ['-std=c11','-Wall','-Wextra','-Werror','-UNDEBUG']
            if not windows:
                flags += ['-fsanitize=address,undefined']
                if compiler == 'gcc' and os.uname().sysname == 'Linux':
                    flags += ['-no-pie']
            subprocess.run([cc,*flags,'-I',str(root/'overlay/dm/host'),str(src),'-o',str(exe)],check=True,timeout=120)
            subprocess.run([str(exe)],check=True,timeout=60)
