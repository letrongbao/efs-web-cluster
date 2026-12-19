"""Small HTTP demo for isolated Learner Lab, served behind an IP-filtered ALB."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

MAX = 2 * 1024 * 1024
ROOT = Path('/srv/efs')
HOST = socket.gethostname()
PAGE = """<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kiểm tra lưu trữ chung EFS</title>
<style>
body{margin:7vh auto;max-width:760px;padding:0 20px;background:#f6f8fa;color:#132e48;font:16px/1.6 system-ui}
main{padding:24px;background:white;border:1px solid #d5e2e8;border-radius:16px}
button{background:#006e67;color:white;border:none;padding:10px 18px;border-radius:8px;font-weight:bold;margin:5px 0}
button:disabled{opacity:.45}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-height:230px;max-width:100%}
</style>
<small>22110106 · LÊ TRỌNG BẢO / AWS LEARNER LAB</small>
<h1>Hai máy web, một thư mục EFS</h1>
<main><p>Chọn ảnh thử nghiệm PNG hoặc JPEG tối đa 2 MiB. Không dùng ảnh riêng tư.</p>
<input type=file id=photo accept="image/png,image/jpeg">
<button id=send>Tải ảnh lên</button> <button id=read disabled>Đọc lại</button>
<pre id=result aria-live=polite></pre><img id=preview alt=""><a id=save hidden>Tải bản đã đọc</a></main>
<script>
const el=id=>document.getElementById(id), out=el('result');
let info, url;
async function check(){
  const r=await fetch('/images/'+info.id,{cache:'no-store'});
  if(!r.ok)throw Error('Đọc ảnh thất bại: '+r.status);
  const data=await r.blob(), host=r.headers.get('X-Node'), hash=r.headers.get('X-SHA256');
  URL.revokeObjectURL(url); url=URL.createObjectURL(data);
  el('preview').src=url; el('save').href=url; el('save').download=info.id;el('save').hidden=false;
  out.textContent='Tệp: '+info.id+'\nGhi: '+info.host+'\nSHA-256 khi ghi: '+info.sha256+
    '\nĐọc: '+host+'\nSHA-256 khi đọc: '+hash+'\n'+(hash!==info.sha256?'Sai dữ liệu':
    host===info.host?'Cùng máy. Bấm Đọc lại để thử máy còn lại.':'Hai máy khác nhau, SHA-256 trùng khớp.');
}
async function run(upload){
  el('send').disabled=el('read').disabled=true;
  try{
    if(upload){
      const f=el('photo').files[0];
      if(!f || f.size>2097152)throw Error('Chọn ảnh tối đa 2 MiB.');
      info=null; el('preview').removeAttribute('src');el('save').hidden=true;
      const r=await fetch('/images',{method:'POST',body:f});
      if(!r.ok)throw Error('Không lưu được ảnh: '+r.status);
      info=await r.json();
    }
    await check();
  }catch(e){out.textContent=e.message}
  finally{el('send').disabled=false;el('read').disabled=!info}
}
el('send').onclick=()=>run(true);el('read').onclick=()=>run(false);
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload, mime='text/plain', checksum=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Node', self.server.node)
        if checksum:
            self.send_header('X-SHA256', checksum)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/':
            return self.reply(200, PAGE.encode(), 'text/html; charset=utf-8')
        if path == '/health':
            ok = self.server.ready()
            return self.reply(200 if ok else 503, b'ok' if ok else b'unavailable')
        if not re.fullmatch(r'/images/[0-9a-f]{64}\.(png|jpg)', path):
            return self.send_error(404)
        try:
            data = (self.server.folder / path.split('/')[-1]).read_bytes()
        except FileNotFoundError:
            return self.send_error(404)
        except OSError:
            return self.send_error(503)
        mime = 'image/png' if path.endswith('.png') else 'image/jpeg'
        self.reply(200, data, mime, hashlib.sha256(data).hexdigest())

    def do_POST(self):
        if self.path != '/images':
            return self.send_error(404)
        length = self.headers.get('Content-Length', '')
        if not re.fullmatch('[0-9]{1,10}', length) or self.headers.get('Transfer-Encoding'):
            return self.send_error(400)
        if not 0 < int(length) <= MAX:
            return self.send_error(413)
        data = self.rfile.read(int(length))
        if len(data) != int(length):
            return self.send_error(400)
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            ext = '.png'
        elif data.startswith(b'\xff\xd8\xff'):
            ext = '.jpg'
        else:
            return self.send_error(415)
        digest = hashlib.sha256(data).hexdigest()
        name = digest + ext
        try:
            if not self.server.ready():
                return self.send_error(503)
            import tempfile
            with tempfile.NamedTemporaryFile(dir=self.server.folder, delete=False) as tmp:
                try:
                    tmp.write(data)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                    tmp.close()
                    os.replace(tmp.name, self.server.folder / name)
                finally:
                    tmp.close()
                    Path(tmp.name).unlink(missing_ok=True)
        except OSError:
            return self.send_error(503)
        result = dict(id=name, host=self.server.node, sha256=digest)
        self.reply(201, json.dumps(result).encode(), 'application/json')


def server(address, folder, node, ready):
    http = ThreadingHTTPServer(address, Handler)
    http.folder, http.node, http.ready = folder, node, ready
    return http


if __name__ == '__main__':
    folder = ROOT / 'images'
    def mounted():
        return ROOT.is_mount() and folder.is_dir() and os.access(folder, os.W_OK)
    server(('0.0.0.0', 8080), folder, HOST, mounted).serve_forever()
