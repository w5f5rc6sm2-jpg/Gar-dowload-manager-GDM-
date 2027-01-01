import os
import sys
import threading
import webview
import pystray
from PIL import Image, ImageDraw
from downloader import GarDownloadAPI, start_bridge_server

def get_resource_path(relative_path):
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, relative_path)

def create_tray_icon():
    img = Image.new("RGBA", (64, 64), (2, 132, 199, 255))
    draw = ImageDraw.Draw(img)
    draw.polygon([(36, 8), (16, 36), (30, 36), (26, 56), (48, 28), (34, 28)], fill=(255, 255, 255, 255))
    return img

if __name__ == "__main__":
    ui_path = get_resource_path("ui.html")
    api = GarDownloadAPI()

    window = webview.create_window(
        "Gar Download Manager (GDM)",
        url=ui_path,
        js_api=api,
        width=920,
        height=560,
        min_size=(760, 450),
    )

    start_bridge_server(api, on_new_link=lambda: window.show())

    def on_closing():
        window.hide()
        return False

    window.events.closing += on_closing

    def show_window(icon, item):
        window.show()

    def quit_app(icon, item):
        icon.stop()
        window.destroy()
        os._exit(0)

    menu = pystray.Menu(
        pystray.MenuItem("⚡ Mở Gar Download Manager", show_window, default=True),
        pystray.MenuItem("❌ Thoát hoàn toàn", quit_app),
    )
    tray = pystray.Icon("GDM", create_tray_icon(), "Gar Download Manager", menu)
    threading.Thread(target=tray.run, daemon=True).start()

    webview.start()
import os
import sys
import json
import time
import threading
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, unquote
from concurrent.futures import ThreadPoolExecutor
import requests

SAVE_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
STATE_FILE = "gar_dm_tasks.json"
DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GarDM/1.1"

class DownloadTask:
    def __init__(self, data):
        self.id = data.get("id", str(int(time.time() * 1000)))
        self.url = data["url"]
        self.filename = data.get("filename", "")
        self.filepath = data.get("filepath", "")
        self.total_size = data.get("total_size", 0)
        self.threads = data.get("threads", 8)
        self.chunks = data.get("chunks", [])
        self.status = data.get("status", "paused")
        self.error_msg = data.get("error_msg", "")
        self.cookie = data.get("cookie", "")
        self.ua = data.get("ua") or DEFAULT_UA
        self.speed = 0.0
        self.stop_flag = False

    def get_headers(self):
        h = {"User-Agent": self.ua}
        if self.cookie:
            h["Cookie"] = self.cookie
        return h

    def to_dict(self):
        downloaded = sum(c[2] - c[0] for c in self.chunks) if self.chunks else 0
        percent = round((downloaded / self.total_size) * 100, 1) if self.total_size > 0 else 0
        chunk_progress = [
            round(((c[2] - c[0]) / max(1, (c[1] - c[0] + 1))) * 100, 1)
            for c in self.chunks
        ]
        return {
            "id": self.id,
            "url": self.url,
            "filename": self.filename,
            "filepath": self.filepath,
            "total_size": self.total_size,
            "downloaded": downloaded,
            "percent": percent,
            "threads": self.threads,
            "chunks": self.chunks,
            "chunk_progress": chunk_progress,
            "status": self.status,
            "error_msg": self.error_msg,
            "speed": self.speed,
        }

class GarDownloadAPI:
    def __init__(self):
        self.tasks = {}
        self.load_tasks()

    def load_tasks(self):
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    for item in json.load(f):
                        if item.get("status") == "downloading":
                            item["status"] = "paused"
                        t = DownloadTask(item)
                        self.tasks[t.id] = t
            except Exception:
                pass

    def save_tasks(self):
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump([t.to_dict() for t in self.tasks.values()], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_all_tasks(self):
        return [t.to_dict() for t in reversed(list(self.tasks.values()))]

    def add_download(self, url, threads=8, filename="", cookie="", ua=""):
        url = url.strip()
        if not url:
            return {"ok": False, "msg": "Vui lòng nhập đường dẫn tải!"}
        task = DownloadTask({
            "url": url,
            "filename": os.path.basename(filename) if filename else "",
            "threads": int(threads),
            "cookie": cookie,
            "ua": ua,
            "status": "downloading"
        })
        self.tasks[task.id] = task
        threading.Thread(target=self._run_task, args=(task,), daemon=True).start()
        return {"ok": True}
    def pause_download(self, task_id):
        task = self.tasks.get(task_id)
        if task and task.status == "downloading":
            task.stop_flag = True
            task.status = "paused"
            task.speed = 0.0
            self.save_tasks()

    def resume_download(self, task_id):
        task = self.tasks.get(task_id)
        if task and task.status in ("paused", "error"):
            task.stop_flag = False
            task.status = "downloading"
            task.error_msg = ""
            threading.Thread(target=self._run_task, args=(task,), daemon=True).start()

    def delete_download(self, task_id, delete_file=False):
        task = self.tasks.pop(task_id, None)
        if task:
            task.stop_flag = True
            if delete_file and task.filepath and os.path.exists(task.filepath):
                try:
                    os.remove(task.filepath)
                except Exception:
                    pass
            self.save_tasks()

    def open_folder(self, task_id):
        task = self.tasks.get(task_id)
        target_file = task.filepath if (task and task.filepath and os.path.exists(task.filepath)) else None
        if sys.platform == "win32":
            if target_file:
                subprocess.Popen(f'explorer /select,"{target_file}"')
            else:
                os.startfile(SAVE_DIR)
        elif sys.platform == "darwin":
            if target_file:
                subprocess.Popen(["open", "-R", target_file])
            else:
                subprocess.Popen(["open", SAVE_DIR])
        else:
            subprocess.Popen(["xdg-open", SAVE_DIR])

    def _run_task(self, task):
        try:
            base_headers = task.get_headers()
            if not task.chunks:
                resp = requests.head(task.url, headers=base_headers, allow_redirects=True, timeout=15)
                if resp.status_code >= 400:
                    resp = requests.get(task.url, headers=base_headers, stream=True, timeout=15)
                task.total_size = int(resp.headers.get("Content-Length", 0))
                accept_ranges = resp.headers.get("Accept-Ranges", "").lower() == "bytes"

                if not task.filename:
                    cd = resp.headers.get("Content-Disposition", "")
                    if "filename=" in cd:
                        task.filename = cd.split("filename=")[-1].strip('"; ')
                    else:
                        path_name = unquote(os.path.basename(urlparse(resp.url).path))
                        task.filename = path_name if path_name else f"file_{task.id}.bin"

                os.makedirs(SAVE_DIR, exist_ok=True)
                base, ext = os.path.splitext(task.filename)
                candidate = os.path.join(SAVE_DIR, task.filename)
                idx = 1
                while os.path.exists(candidate):
                    candidate = os.path.join(SAVE_DIR, f"{base} ({idx}){ext}")
                    idx += 1
                task.filepath = candidate

                with open(task.filepath, "wb") as f:
                    if task.total_size > 0:
                        f.truncate(task.total_size)

                n_threads = task.threads if (accept_ranges and task.total_size > 1024 * 512) else 1
                if task.total_size > 0:
                    part = task.total_size // n_threads
                    for i in range(n_threads):
                        start = i * part
                        end = (task.total_size - 1) if i == n_threads - 1 else (start + part - 1)
                        task.chunks.append([start, end, start])
                else:
                    task.chunks.append([0, -1, 0])

            self.save_tasks()
            last_bytes = sum(c[2] - c[0] for c in task.chunks)
            last_time = time.time()

            def monitor():
                nonlocal last_bytes, last_time
                while task.status == "downloading" and not task.stop_flag:
                    time.sleep(0.5)
                    now = time.time()
                    cur_bytes = sum(c[2] - c[0] for c in task.chunks)
                    dt = max(0.1, now - last_time)
                    task.speed = max(0.0, (cur_bytes - last_bytes) / dt)
                    last_bytes, last_time = cur_bytes, now
                    self.save_tasks()

            threading.Thread(target=monitor, daemon=True).start()

            def download_chunk(chunk_idx):
                c = task.chunks[chunk_idx]
                if c[1] != -1 and c[2] > c[1]:
                    return
                req_headers = task.get_headers()
                if c[1] != -1:
                    req_headers["Range"] = f"bytes={c[2]}-{c[1]}"
                with requests.get(task.url, headers=req_headers, stream=True, timeout=20) as r:
                    r.raise_for_status()
                    with open(task.filepath, "r+b") as f:
                        f.seek(c[2])
                        for data in r.iter_content(chunk_size=131072):
                            if task.stop_flag:
                                return
                            if data:
                                f.write(data)
                                c[2] += len(data)
                                if c[1] == -1:
                                    task.total_size = c[2]

            with ThreadPoolExecutor(max_workers=len(task.chunks)) as pool:
                futures = [pool.submit(download_chunk, i) for i in range(len(task.chunks))]
                for fut in futures:
                    fut.result()

            if not task.stop_flag:
                task.status = "done"
                task.speed = 0.0
                self.save_tasks()

        except Exception as e:
            if not task.stop_flag:
                task.status = "error"
                task.speed = 0.0
                task.error_msg = str(e)[:80]
                self.save_tasks()

def start_bridge_server(api_instance, on_new_link=None):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path == "/add":
                length = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                api_instance.add_download(
                    data.get("url", ""),
                    data.get("threads", 8),
                    data.get("filename", ""),
                    data.get("cookie", ""),
                    data.get("ua", "")
                )
                if on_new_link:
                    on_new_link()
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

        def do_OPTIONS(self):
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", 9632), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; font-family: 'Segoe UI', sans-serif; user-select: none; }
  body { margin: 0; display: flex; height: 100vh; background: #f3f5f9; color: #1e293b; }
  .sidebar { width: 200px; background: #1e293b; color: #cbd5e1; padding: 16px 10px; display: flex; flex-direction: column; gap: 6px; }
  .brand { font-size: 16px; font-weight: 700; color: #38bdf8; padding: 0 10px 14px; border-bottom: 1px solid #334155; margin-bottom: 6px; }
  .nav-item { padding: 9px 12px; border-radius: 6px; cursor: pointer; font-size: 13.5px; transition: 0.15s; }
  .nav-item:hover { background: #334155; color: #fff; }
  .nav-item.active { background: #0284c7; color: #fff; font-weight: 600; }
  .main { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
  .toolbar { background: #fff; padding: 12px 16px; border-bottom: 1px solid #e2e8f0; display: flex; gap: 8px; align-items: center; }
  input[type="text"] { flex: 1; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 13.5px; outline: none; }
  input[type="text"]:focus { border-color: #0284c7; }
  select, button { padding: 8px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; font-size: 13px; cursor: pointer; }
  button.primary { background: #0284c7; color: #fff; border: none; font-weight: 600; }
  button.primary:hover { background: #0369a1; }
  .list { flex: 1; overflow-y: auto; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  .card { background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px; box-shadow: 0 1px 2px rgba(0,0,0,0.03); }
  .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .fname { font-weight: 600; font-size: 14px; color: #0f172a; word-break: break-all; }
  .meta { font-size: 12px; color: #64748b; display: flex; gap: 14px; margin-bottom: 8px; }
  .chunks-bar { display: flex; gap: 2px; height: 8px; background: #e2e8f0; border-radius: 4px; overflow: hidden; margin-bottom: 8px; }
  .chunk-seg { flex: 1; background: #e2e8f0; position: relative; }
  .chunk-fill { height: 100%; background: #0ea5e9; transition: width 0.25s; }
  .done .chunk-fill { background: #10b981; }
  .actions { display: flex; gap: 6px; justify-content: flex-end; }
  .actions button { padding: 4px 10px; font-size: 12px; }
  .empty { text-align: center; color: #94a3b8; margin-top: 60px; font-size: 14px; }
</style>
</head>
<body>
  <div class="sidebar">
    <div class="brand">⚡ Gar Downloader</div>
    <div class="nav-item active" onclick="setFilter('all', this)">📁 Tất cả tải xuống</div>
    <div class="nav-item" onclick="setFilter('downloading', this)">⬇️ Đang tải</div>
    <div class="nav-item" onclick="setFilter('paused', this)">⏸️ Tạm dừng</div>
    <div class="nav-item" onclick="setFilter('done', this)">✅ Hoàn tất</div>
  </div>
  <div class="main">
    <div class="toolbar">
      <input type="text" id="urlInput" placeholder="Dán đường dẫn tải tệp (URL) vào đây..." onkeydown="if(event.key==='Enter') startAdd()">
      <select id="threadsSelect" title="Số luồng chia file">
        <option value="4">4 luồng</option>
        <option value="8" selected>8 luồng (Khuyên dùng)</option>
        <option value="16">16 luồng (Tối đa)</option>
      </select>
      <button class="primary" onclick="startAdd()">+ Tải xuống</button>
    </div>
    <div class="list" id="taskList"></div>
  </div>

<script>
  let currentFilter = 'all';

  function setFilter(f, el) {
    currentFilter = f;
    document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
    el.classList.add('active');
    refresh();
  }

  function fmtSize(b) {
    if (!b || b <= 0) return '0 B';
    const u = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(b) / Math.log(1024));
    return (b / Math.pow(1024, i)).toFixed(i > 1 ? 2 : 0) + ' ' + u[i];
  }

  async function startAdd() {
    const inp = document.getElementById('urlInput');
    const threads = document.getElementById('threadsSelect').value;
    if (!inp.value.trim()) return;
    const res = await window.pywebview.api.add_download(inp.value, threads);
    if (res.ok) { inp.value = ''; refresh(); }
    else alert(res.msg);
  }

  async function refresh() {
    if (!window.pywebview) return;
    const tasks = await window.pywebview.api.get_all_tasks();
    const box = document.getElementById('taskList');
    const filtered = tasks.filter(t => currentFilter === 'all' || t.status === currentFilter);
    if (!filtered.length) {
      box.innerHTML = '<div class="empty">Chưa có tệp nào trong mục này. Dán link phía trên để bắt đầu!</div>';
      return;
    }
    box.innerHTML = filtered.map(t => {
      const segs = (t.chunk_progress.length ? t.chunk_progress : [t.percent])
        .map(p => `<div class="chunk-seg"><div class="chunk-fill" style="width:${p}%"></div></div>`).join('');
      const statusText = {
        downloading: `⬇️ Đang tải (${fmtSize(t.speed)}/s)`,
        paused: '⏸️ Đã tạm dừng',
        done: '✅ Hoàn tất',
        error: `❌ Lỗi: ${t.error_msg}`
      }[t.status] || t.status;

      return `
        <div class="card ${t.status === 'done' ? 'done' : ''}">
          <div class="card-top">
            <div class="fname">${t.filename || t.url}</div>
            <div style="font-weight:700; font-size:13px; color:#0284c7">${t.percent}%</div>
          </div>
          <div class="meta">
            <span>${fmtSize(t.downloaded)} / ${fmtSize(t.total_size)}</span>
            <span>${t.chunks.length} luồng chia file</span>
            <span>${statusText}</span>
          </div>
          <div class="chunks-bar" title="Tiến độ từng khúc file">${segs}</div>
          <div class="actions">
            ${t.status === 'downloading' ? `<button onclick="window.pywebview.api.pause_download('${t.id}')">Tạm dừng</button>` : ''}
            ${(t.status === 'paused' || t.status === 'error') ? `<button onclick="window.pywebview.api.resume_download('${t.id}')">Tiếp tục</button>` : ''}
            <button onclick="window.pywebview.api.open_folder('${t.id}')">Mở thư mục</button>
            <button onclick="window.pywebview.api.delete_download('${t.id}', false)">Xóa khỏi DS</button>
          </div>
        </div>
      `;
    }).join('');
  }

  setInterval(refresh, 400);
</script>
</body>
</html>
