import json
import logging
import os
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from cloud_ip_checker import CloudIPChecker


APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
CHECKER_DATA_DIR = APP_DIR.parent / "cloud_ip_checker" / "cloud_ip_data"
MAX_IP_LENGTH = 39
MAX_REQUEST_BODY = 8 * 1024

PROVIDERS = {
    "AWS": {"name": "AWS", "url": "https://aws.amazon.com/", "logo": "aws.svg"},
    "Azure": {"name": "Azure", "url": "https://azure.microsoft.com/", "logo": "microsoft-azure.svg"},
    "Cloudflare": {"name": "Cloudflare", "url": "https://www.cloudflare.com/", "logo": "cloudflare-icon.svg"},
    "Digital Ocean": {"name": "DigitalOcean", "url": "https://www.digitalocean.com/", "logo": "digital-ocean-icon.svg"},
    "Fastly": {"name": "Fastly", "url": "https://www.fastly.com/", "logo": "fastly.svg"},
    "Google": {"name": "Google", "url": "https://www.google.com/", "logo": "google-icon.svg"},
    "GCP": {"name": "Google Cloud", "url": "https://cloud.google.com/", "logo": "google-cloud.svg"},
    "Linode": {"name": "Linode", "url": "https://www.linode.com/", "logo": "linode.svg"},
    "M365": {"name": "Microsoft 365", "url": "https://www.microsoft.com/microsoft-365", "logo": "microsoft-icon.svg"},
    "OCI": {"name": "Oracle Cloud", "url": "https://www.oracle.com/cloud/", "logo": "oracle.svg"},
}

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; connect-src 'self'; "
        "font-src 'self'; form-action 'self'; frame-ancestors 'none'; "
        "img-src 'self' data:; object-src 'none'; script-src 'self'; style-src 'self'"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


class RequestBodyLimitMiddleware:
    """Reject oversized bodies even when Content-Length is absent or incorrect."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        try:
            content_length = int(headers.get(b"content-length", b"0"))
        except ValueError:
            await PlainTextResponse("Invalid Content-Length.", status_code=400)(scope, receive, send)
            return
        if content_length < 0:
            await PlainTextResponse("Invalid Content-Length.", status_code=400)(scope, receive, send)
            return
        if content_length > self.max_bytes:
            await PlainTextResponse("Request body too large.", status_code=413)(scope, receive, send)
            return

        if scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        messages = []
        received = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    await PlainTextResponse("Request body too large.", status_code=413)(scope, receive, send)
                    return
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                break

        async def replay_receive():
            if messages:
                return messages.pop(0)
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, send)


logging_enabled = os.getenv("ENABLE_LOGGING", "false").lower() == "true"
if logging_enabled:
    logging.basicConfig(level=logging.INFO)

app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(RequestBodyLimitMiddleware, max_bytes=MAX_REQUEST_BODY)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")

checker = CloudIPChecker(data_dir=str(CHECKER_DATA_DIR))
checker.download_files(force=False)
checker.load_data()


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if not request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def client_host(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def page_context(*, ip="", results=None, error=None, command_ip="104.16.0.1"):
    return {
        "ip": ip,
        "results": results,
        "error": error,
        "command_ip": command_ip if "%" not in command_ip else "104.16.0.1",
        "providers": PROVIDERS,
        "provider_list": sorted(PROVIDERS.values(), key=lambda provider: provider["name"].casefold()),
        "json_response": json.dumps({"ip": ip, "matches": results}, indent=2, ensure_ascii=False) if results else "",
    }


def validated_ip(value: str):
    value = value.strip()
    if not value or len(value) > MAX_IP_LENGTH:
        return value, False
    return value, checker.is_ip_address(value)


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/vnd.microsoft.icon")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    logging.info("GET request from client IP: %s", client_host(request))
    return templates.TemplateResponse(request, "index.html", page_context())


@app.post("/", response_class=HTMLResponse)
async def submit(request: Request, ip: str = Form(..., max_length=MAX_REQUEST_BODY)):
    ip, is_valid = validated_ip(ip)
    logging.info("POST from client IP %s querying %r", client_host(request), ip)
    if not is_valid:
        error = "IP address is too long." if len(ip) > MAX_IP_LENGTH else f"{ip} is not a valid IP address."
        return templates.TemplateResponse(request, "index.html", page_context(ip=ip[:MAX_IP_LENGTH], error=error))

    results = checker.lookup_ip(ip)
    if not results:
        return templates.TemplateResponse(
            request,
            "index.html",
            page_context(ip=ip, error=f"{ip} not found.", command_ip=ip),
        )

    logging.info("UI IP lookup: %s", ip)
    return templates.TemplateResponse(request, "index.html", page_context(ip=ip, results=results, command_ip=ip))


@app.get("/api/ip/{ip}")
async def api_lookup(ip: str, request: Request):
    ip, is_valid = validated_ip(ip)
    logging.info("API request from %s querying %r", client_host(request), ip)
    if not is_valid:
        error = "IP address is too long." if len(ip) > MAX_IP_LENGTH else f"{ip} is not a valid IP address."
        return JSONResponse(status_code=400, content={"error": error})

    results = checker.lookup_ip(ip)
    if not results:
        return JSONResponse(status_code=404, content={"error": f"{ip} not found."})

    logging.info("API IP lookup: %s", ip)
    return JSONResponse(content={"ip": ip, "matches": results})
