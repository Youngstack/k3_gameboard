from http.server import HTTPServer
import importlib.util
import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen, Request

SPEC = importlib.util.spec_from_file_location("host_preview", "tools/host_preview.py")
preview = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preview)

class Preview(unittest.TestCase):
    def test_real_runtime_over_http(self):
        with HTTPServer(("127.0.0.1",0),preview.handler(Path("dist/proofs").resolve(),
                                                         Path("dist/host/page-demo").resolve())) as s:
            worker=threading.Thread(target=s.serve_forever)
            worker.start()
            base = f"http://127.0.0.1:{s.server_port}"
            try:
                with urlopen(base+"/") as r:
                    self.assertIn("滇西来信",r.read().decode())
                with urlopen(base+"/page/archive-2.png") as r:
                    self.assertTrue(r.read(8).startswith(b"\x89PNG"))
                for seq, state in (
                    ([],("call",0)), (["SELECT_B","ARCHIVE","NEXT","BACK"],("selected-b",0)),
                    (["SELECT_A","CONFIRM","CONFIRM"],("confirmed-a",1))):
                    req=Request(base+"/state",json.dumps(seq).encode(),{"Content-Type":"application/json"})
                    with urlopen(req) as r:
                        actual = json.load(r)
                    self.assertEqual((actual["page"],actual["commits"]),state)
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(base+"/state",b'["UNKNOWN"]',{"Content-Type":"application/json"}))
                self.assertEqual(error.exception.code,400)
            finally:
                s.shutdown()
                worker.join()

if __name__=="__main__":
    unittest.main()
