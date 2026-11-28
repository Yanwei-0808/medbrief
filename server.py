from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from backend.workflow import process
from providers.model import model_status, ModelError
from renderers.templates import template_catalog

ROOT = Path(__file__).resolve().parent
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,code,data,mime):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path == "/api/templates":
            return self.reply(200, json.dumps(template_catalog()).encode(), "application/json")
        if self.path == "/api/status":
            try:
                status = model_status()
            except ModelError as exc:
                return self.reply(502, json.dumps({"error":str(exc)}).encode(), "application/json")
            return self.reply(200, json.dumps(status).encode(), "application/json")
        files={"/":("frontend/index.html","text/html; charset=utf-8"),"/example":("examples/synthetic.json","application/json")}
        files["/simple"]=("frontend/simple.html","text/html; charset=utf-8")
        files.update({"/openapi.json":("docs/openapi.json","application/json"), "/editor.js":("frontend/editor.js","text/javascript; charset=utf-8"),"/api.js":("frontend/api.js","text/javascript; charset=utf-8"),"/app.js":("frontend/app.js","text/javascript; charset=utf-8"),"/style.css":("frontend/style.css","text/css; charset=utf-8")})
        if self.path not in files: return self.send_error(404)
        name,mime=files[self.path]
        self.reply(200,(ROOT/name).read_bytes(),mime)
    def do_POST(self):
        host=self.headers.get("Host","")
        if host.split(":")[0] not in ("localhost","127.0.0.1") or self.headers.get("Origin","http://"+host)!="http://"+host:
            return self.send_error(403)
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<24000000 or self.headers.get_content_type()!="application/json": raise ValueError("需 JSON 请求且小于 24 MB")
            result=process(self.path,json.loads(self.rfile.read(n)))
            if isinstance(result,bytes): self.reply(200,result,"application/vnd.openxmlformats-officedocument.presentationml.presentation")
            else: self.reply(200,json.dumps(result,ensure_ascii=False).encode(),"application/json")
        except ModelError as exc:
            self.reply(502, json.dumps({"error":str(exc)}).encode(), "application/json")
        except Exception as exc:
            message=str(exc) if type(exc) is ValueError else "处理失败，请核对输入格式或本地模型服务"
            self.reply(400,json.dumps({"error":message}).encode(),"application/json")
if __name__=="__main__":
    port=int(os.getenv("PORT","8765"))
    print(f"医汇智呈 http://127.0.0.1:{port}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()

