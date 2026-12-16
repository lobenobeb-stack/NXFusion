"""Local crash reports for Studio. Never include arguments, locals or exception text."""
import faulthandler
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback


def run_studio(start, directory):
    directory = Path(directory)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        report = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', prefix='studio-',
                                             suffix='.log', dir=directory, delete=False)
    except OSError:
        return start()
    with report:
        path = Path(report.name)
        enabled = False
        clean = False
        try:
            if not faulthandler.is_enabled():
                try:
                    faulthandler.enable(report, all_threads=True)
                    enabled = True
                except (RuntimeError, OSError):
                    pass
            result = start()
            clean = True
            return result
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__, limit=-32)
            json.dump(dict(platform=sys.platform, python=sys.version.split()[0],
                           error=type(error).__name__,
                           frames=[dict(file=os.path.basename(f.filename), line=f.lineno,
                                        function=f.name) for f in frames]), report)
            print('NXFusion crash report saved to', path, file=sys.stderr)
            raise
        finally:
            if enabled:
                faulthandler.disable()
            report.close()
            try:
                if clean or not path.stat().st_size:
                    path.unlink(missing_ok=True)
            except OSError:
                pass
