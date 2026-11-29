from fastapi import FastAPI, Request, Form
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from cloud_ip_checker import CloudIPChecker
import uvicorn
import logging
import os

logging_enabled = os.getenv("ENABLE_LOGGING", "false").lower() == "true"
if logging_enabled:
    logging.basicConfig(level=logging.INFO)

app = FastAPI()
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory="app/templates")

checker = CloudIPChecker()
checker.download_files(force=False)
checker.load_data()

def get_real_client_ip(request: Request) -> str:
    if request.client:
        return request.client.host
    return "unknown"

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse(os.path.join(static_dir, "favicon.ico"), media_type="image/vnd.microsoft.icon")

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    logging.info(f"request.client.host = {request.client.host}")
    logging.info(f"x-forwarded-for = {request.headers.get('x-forwarded-for')}")

    client_ip = get_real_client_ip(request)
    logging.info(f"GET request from client IP: {client_ip}")

    return templates.TemplateResponse(
        request,
        "index.html",
        {"results": None, "error": None}
    )

@app.post("/", response_class=HTMLResponse)
async def submit(request: Request, ip: str = Form(...)):
    client_ip = get_real_client_ip(request)

    ip = ip[:39].strip()
    logging.info(f"POST from client IP: {client_ip} querying {ip}")
    if not checker.is_ip_address(ip.strip()):
        return templates.TemplateResponse(request, "index.html", {
            "results": None,
            "error": f"{ip} is not a valid IP address."
        })
    results = checker.lookup_ip(ip.strip())
    if not results:
        return templates.TemplateResponse(request, "index.html", {
            "ip": ip,
            "results": None,
            "error": f"{ip} not found."
        })
    if logging_enabled:
        logging.info(f"UI IP lookup: {ip}")
    return templates.TemplateResponse(request, "index.html", {"ip": ip, "results": results, "error": None})

@app.get("/api/ip/{ip}")
# async def api_lookup(ip: str):
async def api_lookup(ip: str, request: Request):
    logging.info(f"API request from {request.client.host}")
    logging.info(f"[API] x-forwarded-for = {request.headers.get('x-forwarded-for')}")
    
    ip = ip[:39].strip()
    if not checker.is_ip_address(ip.strip()):
        return JSONResponse(status_code=400, content={"error": f"{ip} is not a valid IP address."})
    results = checker.lookup_ip(ip.strip())
    if not results:
        return JSONResponse(status_code=404, content={"error": f"{ip} not found."})
    if logging_enabled:
        logging.info(f"API IP lookup: {ip}")
    return JSONResponse(content={"ip": ip, "matches": results})

