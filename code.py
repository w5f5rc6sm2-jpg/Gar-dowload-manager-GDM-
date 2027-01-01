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

    def show_window(icon=None, item=None):
        window.show()

    def quit_app(icon=None, item=None):
        if icon:
            icon.stop()
        window.destroy()
        os._exit(0)

    def setup_tray():
        try:
            menu = pystray.Menu(
                pystray.MenuItem("⚡ Mở Gar Download Manager", show_window, default=True),
                pystray.MenuItem("❌ Thoát hoàn toàn", quit_app),
            )
            tray = pystray.Icon("GDM", create_tray_icon(), "Gar Download Manager", menu)
            tray.run()
        except Exception:
            pass

    if sys.platform != "darwin":
        threading.Thread(target=setup_tray, daemon=True).start()

    webview.start()
