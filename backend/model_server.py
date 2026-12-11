"""MedAssist model server: mlx_vlm.server plus a status page at "/".

`python -m mlx_vlm.server` answers `{"detail":"Not Found"}` at the root URL,
which reads as a failure when someone opens http://127.0.0.1:8081 in a browser.
This launcher registers a small status page on the very same FastAPI app and
then hands over to mlx_vlm's own CLI unchanged — arguments, model pre-load and
every /v1/* endpoint are mlx_vlm's. uvicorn is started by that CLI with the
import string "mlx_vlm.server:app" in this same process, so the route added
here is present on the served app.

Run via ./start_server.sh (loopback only).
"""
import importlib
from html import escape

from fastapi.responses import HTMLResponse, Response
from mlx_vlm.server.cli import main as mlx_main

# `mlx_vlm.server` re-exports the FastAPI instance under the name `app`, which
# shadows the submodule of the same name on attribute access — importlib
# returns the real module.
_server_module = importlib.import_module("mlx_vlm.server.app")
app = _server_module.app

_PAGE = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MedAssist model server</title>
<style>
  body {{ margin: 0; padding: 48px 24px; font: 15px/1.5 Inter, system-ui, sans-serif;
         background: #f8fafc; color: #334155; }}
  main {{ max-width: 560px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0;
          border-radius: 12px; padding: 28px 32px; }}
  h1 {{ margin: 0 0 4px; font-size: 18px; color: #0f172a; }}
  .ok {{ color: #15803d; font-weight: 600; }}
  p {{ margin: 12px 0; }}
  a {{ color: #2563eb; }}
  code {{ background: #f1f5f9; padding: 1px 6px; border-radius: 4px; font-size: 13px; }}
  ul {{ padding-left: 20px; }}
  .note {{ color: #475569; font-size: 14px; }}
</style>
<main>
  <h1>MedAssist model server</h1>
  <p><span class="ok">Running</span> · {model}</p>
  <p>This address is the AI model's <strong>API</strong>, not the MedAssist app.
     There is nothing to click here.</p>
  <p><strong>Open the app:</strong> <a href="http://localhost:3000">http://localhost:3000</a>
     <span class="note">(needs the backend on :8000 and the frontend on :3000 — see README)</span></p>
  <p class="note">For checking this server:</p>
  <ul class="note">
    <li><a href="/health">/health</a> — loaded model and settings</li>
    <li><a href="/v1/models">/v1/models</a> — model list the backend uses</li>
    <li><a href="/docs">/docs</a> — API reference</li>
  </ul>
</main>
"""


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
async def root() -> HTMLResponse:
    try:
        loaded = _server_module._server_runtime_snapshot().get("loaded_model")
    except Exception:  # snapshot is internal API; never let it break the page
        loaded = None
    model = f"model <code>{escape(str(loaded))}</code> loaded" if loaded else "no model loaded yet"
    return HTMLResponse(_PAGE.format(model=model))


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> Response:
    """Browsers request this automatically; answer 204 so DevTools stays clean."""
    return Response(status_code=204)


if __name__ == "__main__":
    mlx_main()
