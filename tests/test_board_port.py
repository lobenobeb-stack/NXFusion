import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from fusioncore import board_port as port
from fusioncore.aot import TranslationError

sample = Path(__file__).resolve().parents[1]/'mobile/core/ring-lights.json'


class BoardTranslation(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'Unix compiler driver')
    def test_exhaustive(self):
        spec = port.read_spec(sample)
        source, key = port.program(spec)
        self.assertNotIn(spec['instructions'], source)
        self.assertEqual(len(key), 64)
        port.validate(source)
        with self.assertRaises(subprocess.CalledProcessError):
            port.validate(port.program(dict(spec, words=['14000000']))[0])

    def test_invalid(self):
        with self.assertRaises(TranslationError):
            port.program(dict(port.read_spec(sample), words=['ffffffff']))
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder)/'bad.json'
            for changed in ('../outside','ring/lights',''):
                bad.write_text(sample.read_text().replace('ring-lights',changed))
                with self.assertRaises(ValueError):
                    port.read_spec(bad)
