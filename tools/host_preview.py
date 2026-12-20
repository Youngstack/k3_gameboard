#!/usr/bin/env python3
"""Loopback-only visual frontend; the C host runner decides every state transition."""
import argparse
from http import HTTPStatus as Status
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import subprocess
import tempfile

PAGES = frozenset(("call", "selected-a", "selected-b", "confirmed-a", "confirmed-b", "archive-1", "archive-2"))
ACTIONS = frozenset(("SELECT_A","SELECT_B","CONFIRM","NEXT","PREV","ARCHIVE","BACK","EXIT"))
HTML = """<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>滇西来信 · M1</title>
<style>
body{background:#f4eee2;color:#272118;font:17px/1.5 system-ui;margin:0;padding:20px}
main{display:flex;gap:30px;flex-wrap:wrap;align-items:start;margin:0 auto;max-width:1000px}
img{width:min(540px,100%);height:auto;border:7px solid #292723;box-sizing:border-box}
section{flex:1;min-width:min(300px,100%)} button{padding:9px;margin:4px;cursor:pointer}
</style><main><img id=screen alt="竖版 Kindle 游戏屏幕"><section>
<h1>滇西来信</h1><p>离线中文交互样机。先选 A/B，再确认；也可在确认前查阅档案。</p>
<div id=actions></div><p id=status role=status aria-live=polite></p></section></main>
<script>
const screen=document.querySelector('#screen'), statusText=document.querySelector('#status');
const actionBox=document.querySelector('#actions');
const names={SELECT_A:'A · 电台',SELECT_B:'B · 驿站',CONFIRM:'确认',ARCHIVE:'查档',PREV:'上一页',NEXT:'下一页',BACK:'返回',EXIT:'退出',RESET:'重开'};
let history=[], working=false;
for(const [action,name] of Object.entries(names)){
 const b=document.createElement('button');b.textContent=name;b.onclick=()=>apply(action);actionBox.append(b);
}
async function apply(action){
 if(working)return;
 working=true;
 const next=action==='RESET'?[]:action?[...history,action]:history;
 try{
  const response=await fetch('/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(next)});
  if(!response.ok)throw Error('invalid state');
  const state=await response.json();history=next;
  screen.src='/page/'+state.page+'.png';
  statusText.textContent=state.exited?'会话已退出。点重开可重新试玩。':'已提交选择：'+state.commits;
 }catch(_){statusText.textContent='操作未提交。请重试或重新启动预览。';}
 finally{working=false;}
}
apply();
</script></html>"""


def handler(pages, runner):
    class Handler(BaseHTTPRequestHandler):
        def send_data(self, content, typ):
            self.send_response(Status.OK)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.path == "/":
                self.send_data(HTML.encode(), "text/html; charset=utf-8")
            elif self.path.startswith("/page/") and self.path.endswith(".png") and self.path[6:-4] in PAGES:
                file = pages/"preview"/f"{self.path[6:-4]}.png"
                if file.is_file():
                    self.send_data(file.read_bytes(),"image/png")
                else:
                    self.send_error(Status.NOT_FOUND)
            else:
                self.send_error(Status.NOT_FOUND)

        def do_POST(self):
            if self.path != "/state":
                self.send_error(Status.NOT_FOUND); return
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 8192 or self.headers.get_content_type() != "application/json":
                    raise ValueError("body")
                seq = json.loads(self.rfile.read(size))
                if not isinstance(seq,list) or len(seq)>256 or any(not isinstance(a,str) or a not in ACTIONS for a in seq):
                    raise ValueError("action")
                if "EXIT" in seq and seq[-1] != "EXIT":
                    raise ValueError("exited")
            except (ValueError,TypeError):
                self.send_error(Status.BAD_REQUEST); return
            try:
                with tempfile.TemporaryDirectory() as temp:
                    script = Path(temp)/"events.txt"
                    script.write_text("".join(f"{a}\n" for a in seq), encoding="ascii")
                    result = subprocess.run([str(runner),"--pages",str(pages),"--script",str(script)],
                                            capture_output=True,text=True,timeout=3,check=True)
                m = re.fullmatch(r"page=([a-z0-9-]+) commits=([01])",result.stdout.splitlines()[-1])
                if not m or m[1] not in PAGES:
                    raise ValueError("summary")
            except (OSError,ValueError,IndexError,subprocess.SubprocessError):
                self.send_error(Status.INTERNAL_SERVER_ERROR); return
            self.send_data(json.dumps(dict(page=m[1],commits=int(m[2]),exited="EXIT" in seq)).encode(),"application/json")
    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pages", type=Path, default=Path("dist/proofs"))
    p.add_argument("--binary", type=Path, default=Path("dist/host/page-demo"))
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    server = HTTPServer(("127.0.0.1", args.port), handler(args.pages.resolve(), args.binary.resolve()))
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
