from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

from app import main
from cloud_ip_checker.cloud_ip_checker import CloudIPChecker, DownloadError


client = TestClient(main.app)
MATCH = {
    "provider": "Example Cloud",
    "cidr": "192.0.2.0/24",
    "service": "Test",
}


def stub_checker(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: value == "192.0.2.10")
    monkeypatch.setattr(main.checker, "lookup_ip", lambda value: [MATCH])


def test_home_page_renders():
    response = client.get("/")

    assert response.status_code == 200
    assert "Find the cloud service" in response.text
    assert '<body class="air">' in response.text
    assert response.text.index('class="api"') < response.text.index('class="coverage"')


def test_security_headers_are_applied():
    response = client.get("/")

    assert response.headers["content-security-policy"] == main.SECURITY_HEADERS["Content-Security-Policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["permissions-policy"] == "camera=(), geolocation=(), microphone=()"
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"
    assert "'unsafe-inline'" not in response.headers["content-security-policy"]
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404

    with TestClient(main.app, base_url="https://testserver") as https_client:
        assert https_client.get("/").headers["strict-transport-security"] == "max-age=31536000"


def test_template_has_no_inline_script_or_style_and_secures_external_links():
    class MarkupParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.inline_scripts = 0
            self.inline_styles = 0
            self.external_links = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "script" and not attrs.get("src"):
                self.inline_scripts += 1
            if "style" in attrs or any(name.startswith("on") for name in attrs):
                self.inline_styles += 1
            if tag == "a" and attrs.get("target") == "_blank":
                self.external_links.append(attrs)

    parser = MarkupParser()
    parser.feed(client.get("/").text)

    assert parser.inline_scripts == 0
    assert parser.inline_styles == 0
    assert parser.external_links
    assert all({"noopener", "noreferrer"} <= set(link.get("rel", "").split()) for link in parser.external_links)


def test_api_returns_matches(monkeypatch):
    stub_checker(monkeypatch)

    response = client.get("/api/ip/192.0.2.10")

    assert response.status_code == 200
    assert response.json() == {"ip": "192.0.2.10", "matches": [MATCH]}


def test_api_rejects_invalid_ip(monkeypatch):
    stub_checker(monkeypatch)

    response = client.get("/api/ip/not-an-ip")

    assert response.status_code == 400
    assert response.json() == {"error": "not-an-ip is not a valid IP address."}


def test_form_submission_renders_matches(monkeypatch):
    stub_checker(monkeypatch)

    response = client.post("/", data={"ip": "192.0.2.10"})

    assert response.status_code == 200
    assert "Example Cloud" in response.text
    assert "192.0.2.0/24" in response.text
    assert 'id="json-response"' in response.text


def test_form_submission_reports_invalid_ip(monkeypatch):
    stub_checker(monkeypatch)

    response = client.post("/", data={"ip": "not-an-ip"})

    assert response.status_code == 200
    assert "not-an-ip is not a valid IP address." in response.text


def test_template_escapes_provider_data(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: True)
    monkeypatch.setattr(main.checker, "lookup_ip", lambda value: [{
        "provider": '<img src=x onerror="alert(1)">',
        "cidr": "192.0.2.0/24",
        "service": "</pre><script>alert(1)</script>",
    }])

    response = client.post("/", data={"ip": "192.0.2.10"})

    assert response.status_code == 200
    assert "<script>alert(1)</script>" not in response.text
    assert "<img src=x" not in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "&lt;img src=x onerror=&#34;alert(1)&#34;&gt;" in response.text


def test_rejects_oversized_request_bodies():
    response = client.post(
        "/",
        content=b"ip=" + b"1" * main.MAX_REQUEST_BODY,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 413
    assert response.text == "Request body too large."
    assert response.headers["x-content-type-options"] == "nosniff"

    chunked_response = client.post(
        "/",
        content=iter((b"ip=", b"1" * main.MAX_REQUEST_BODY)),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert chunked_response.status_code == 413
    assert chunked_response.text == "Request body too large."


def test_rejects_overlong_ip_without_silent_truncation(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: True)

    response = client.post("/", data={"ip": "1" * (main.MAX_IP_LENGTH + 1)})
    api_response = client.get("/api/ip/" + "1" * (main.MAX_IP_LENGTH + 1))

    assert response.status_code == 200
    assert "IP address is too long." in response.text
    assert api_response.status_code == 400
    assert api_response.json() == {"error": "IP address is too long."}


def test_invalid_input_cannot_create_a_shell_command(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: False)

    response = client.post("/", data={"ip": "$(touch /tmp/copied-command)"})

    assert response.status_code == 200
    assert "curl -sS https://checkip.cloud/api/ip/104.16.0.1" in response.text
    assert "curl -sS https://checkip.cloud/api/ip/$(touch" not in response.text


def test_provider_logos_are_local_and_contain_no_active_content():
    logo_dir = Path(main.STATIC_DIR) / "providers"
    forbidden_tags = {"script", "foreignObject", "iframe", "object", "embed"}

    for provider in main.PROVIDERS.values():
        logo_path = logo_dir / provider["logo"]
        assert logo_path.is_file()
        root = ET.parse(logo_path).getroot()
        for element in root.iter():
            assert element.tag.rsplit("}", 1)[-1] not in forbidden_tags
            assert not any(name.lower().startswith("on") for name in element.attrib)
            for name, value in element.attrib.items():
                if name.rsplit("}", 1)[-1] == "href":
                    assert not value.lower().startswith(("http:", "https:", "javascript:", "data:"))


def test_provider_downloads_have_a_hard_size_limit(monkeypatch):
    class OversizedResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size):
            assert size == 17
            return b"x" * size

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: OversizedResponse())
    checker = CloudIPChecker(max_download_bytes=16, max_retries=0)

    try:
        checker._fetch_url("test", "https://example.com/data")
    except DownloadError as error:
        assert "exceeds 16 bytes" in str(error)
    else:
        raise AssertionError("oversized provider response was accepted")


def test_provider_downloads_reject_non_https_urls():
    checker = CloudIPChecker(max_retries=0)

    try:
        checker._fetch_url("test", "file:///etc/passwd")
    except DownloadError as error:
        assert "Refusing non-HTTPS" in str(error)
    else:
        raise AssertionError("non-HTTPS provider URL was accepted")
