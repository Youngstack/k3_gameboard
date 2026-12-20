import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validate_contracts", ROOT/"tools/validate_contracts.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Contracts(unittest.TestCase):
    def basic(self, kind):
        return json.loads((ROOT/"contracts/examples"/f"{kind}.json").read_text())
    def test_examples(self):
        for k in ("story","save","pack"):
            self.assertEqual(module.validate(k,self.basic(k)), [])
    def test_schema_failures(self):
        for kind, key, value in (
            ("story","nodes",{}), ("story","start",False), ("save","slot_seq","1"),
            ("save","start_day","2026-02-30"), ("pack","pack_version",2)):
            with self.subTest(kind=kind,key=key):
                doc=self.basic(kind);doc[key]=value
                self.assertTrue(any(key in e for e in module.validate(kind,doc)))
        doc=self.basic("story"); del doc["nodes"]
        self.assertTrue(any("nodes" in e for e in module.validate("story",doc)))
    def test_action_and_reference(self):
        for key,value in (("action","EXEC"),("next","missing")):
            doc=self.basic("story");doc["nodes"][0]["choices"][0][key]=value
            self.assertTrue(any(key in e for e in module.validate("story",doc)))
    def test_duplicates(self):
        doc=self.basic("story");doc["nodes"].append(copy.deepcopy(doc["nodes"][-1]))
        self.assertTrue(any("duplicate" in e for e in module.validate("story",doc)))
        doc=self.basic("pack");doc["resources"]*=2
        self.assertTrue(any("duplicate" in e for e in module.validate("pack",doc)))
    def test_unsafe_paths(self):
        for path in ("/tmp/a.pgm","p/../a.pgm","p\\a.pgm","../a.pgm","p/a.pgm\n","p/%2e%2e/a.pgm"):
            with self.subTest(path=path):
                doc=self.basic("pack");doc["resources"][0]["path"]=path
                self.assertTrue(any("path" in e for e in module.validate("pack",doc)))

if __name__ == "__main__":
    unittest.main()
