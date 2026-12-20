"""Run after make package-m1 to verify independent archive rejection paths."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
import zipfile

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

audit=module("audit","tests/acceptance/verify_package.py")
builder=module("builder","tools/package_m1.py")

class Package(unittest.TestCase):
    def test_tampered_pgm_fails(self):
        source=Path("dist/m1/dianxi-k3-m1.zip")
        base=audit.validate_package(source)
        self.assertEqual(base["hardware_verdict"],"NOT TESTED")
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"tampered.zip"
            with zipfile.ZipFile(source) as src, zipfile.ZipFile(target,"w") as dst:
                for item in src.infolist():
                    data=src.read(item)
                    if item.filename.endswith("/pages/call.pgm"):
                        data=data[:-1]+bytes([17 if data[-1] != 17 else 0])
                    dst.writestr(item,data)
            with self.assertRaisesRegex(ValueError,"SHA256SUMS"):
                audit.validate_package(target)
    def test_host_binary_not_accepted(self):
        with self.assertRaisesRegex(ValueError,"not ELF32 ARM"):
            builder.validate_elf(Path("dist/host/page-demo"))

if __name__=="__main__":
    unittest.main()
