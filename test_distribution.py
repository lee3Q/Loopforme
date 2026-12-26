from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from package_workshop import ARCHIVE, build, check


class WorkshopDistributionTests(TestCase):
    def test_shipped_zip_matches_sources(self):
        self.assertEqual(check(), 25)

    def test_rebuild_and_detect_stale_or_private_files(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "rebuild.zip"
            self.assertEqual(build(target), 25)
            with ZipFile(target) as rebuilt, ZipFile(ARCHIVE) as published:
                for item in published.namelist():
                    self.assertEqual(rebuilt.read(item), published.read(item))
            with ZipFile(target, "a") as z:
                z.writestr("Loopforme/TRACE.json", "{}")
            with self.assertRaisesRegex(ValueError, "허용하지 않은"):
                check(target)
            with ZipFile(target, "w") as z, ZipFile(ARCHIVE) as src:
                for name in src.namelist():
                    z.writestr(name, b"old" if name.endswith("/field.py") else src.read(name))
            with self.assertRaisesRegex(ValueError, "field.py"):
                check(target)
