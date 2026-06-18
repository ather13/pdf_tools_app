import sys, os, urllib.request
sys.path.insert(0, r"c:\repo\pdf_tools_app")

from tools.viewer_server import start_viewer_server
from reportlab.pdfgen import canvas as rl_canvas

ROOT = r"c:\repo\pdf_tools_app\vendor\pdfjs"
UPLOADS = os.path.join(ROOT, "uploads")
os.makedirs(UPLOADS, exist_ok=True)

# Make a tiny test PDF in the served uploads dir
test_pdf = os.path.join(UPLOADS, "_smoketest.pdf")
c = rl_canvas.Canvas(test_pdf)
c.drawString(72, 72 * 10 - 72, "hello viewer")
c.save()

port = start_viewer_server(ROOT)
print("server port:", port)

def check(path):
    url = f"http://127.0.0.1:{port}{path}"
    with urllib.request.urlopen(url, timeout=10) as r:
        body = r.read()
        print(f"GET {path} -> {r.status} {r.headers.get('Content-Type')} ({len(body)} bytes)")
        return r.status, body

s1, _ = check("/web/viewer.html")
s2, b2 = check("/build/pdf.js")
s3, _ = check("/build/pdf.worker.js")
s4, _ = check("/web/viewer.js")
s5, b5 = check("/uploads/_smoketest.pdf")

assert s1 == 200 and s2 == 200 and s3 == 200 and s4 == 200 and s5 == 200
assert b5[:4] == b"%PDF", "uploaded file not served as PDF bytes"
assert b"PDFViewerApplication" in b2 or b"pdfjsLib" in b2 or len(b2) > 100000, "pdf.js looks wrong"
print("ALL CHECKS PASSED")

os.remove(test_pdf)
