from html.parser import HTMLParser
import logging
from pathlib import Path
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)
MATCH = {
    "provider": "Example Cloud",
    "cidr": "192.0.2.0/24",
    "service": "Test",
}


def test_app_uses_bundled_provider_data_directory():
    assert main.checker.data_dir == str(main.CHECKER_DATA_DIR)
    assert main.CHECKER_DATA_DIR.is_dir()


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


def test_assets_inherit_public_scheme_behind_tls_proxy():
    class Assets(HTMLParser):
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag in {"link", "script", "img"}:
                paths.append(attrs.get("src") or attrs["href"])

    paths = []
    with TestClient(main.app, base_url="http://internal-backend") as backend:
        response = backend.get("/ip/104.16.0.1")
        assert response.status_code == 200
        Assets().feed(response.text)
        assert {"/static/site.css", "/static/site.js", "/static/providers/cloudflare-icon.svg"} <= set(paths)
        for path in paths:
            assert path.startswith("/") and not path.startswith("//")
            assert backend.get(path).status_code == 200


def test_forwarded_ip_logging_on_not_found(monkeypatch, caplog):
    monkeypatch.setattr(main, "logging_enabled", True)
    caplog.set_level(logging.INFO)

    response = client.get("/unmatched", headers={
        "do-connecting-ip": "2001:db8::1", "x-forwarded-for": "192.0.2.10",
    })

    assert response.status_code == 404
    assert "Forwarded IP do-connecting-ip=2001:db8::1 request_client=" in caplog.text
    assert "GET '/unmatched' status=404" in caplog.text
    assert "x-forwarded-for=" not in caplog.text

    caplog.clear()
    client.get("/unmatched", headers={
        "do-connecting-ip": "invalid", "x-forwarded-for": "192.0.2.10, 198.51.100.2",
    })
    assert "Forwarded IP x-forwarded-for=192.0.2.10, 198.51.100.2" in caplog.text

    caplog.clear()
    client.get("/unmatched", headers={"x-forwarded-for": "invalid"})
    client.get("/unmatched")
    assert "Forwarded IP" not in caplog.text

    monkeypatch.setattr(main, "logging_enabled", False)
    client.get("/unmatched", headers={"do-connecting-ip": "192.0.2.10"})
    assert "Forwarded IP" not in caplog.text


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

    assert '<form action="/" method="get">' in client.get("/").text
    response = client.get("/", params={"ip": " 192.0.2.10 "})

    assert response.history[0].status_code == 303
    assert response.history[0].headers["location"] == "/ip/192.0.2.10"
    assert response.url.path == "/ip/192.0.2.10"
    assert response.status_code == 200
    assert "Example Cloud" in response.text
    assert "192.0.2.0/24" in response.text
    assert 'id="json-response"' in response.text


def test_legacy_post_redirects_to_get(monkeypatch):
    stub_checker(monkeypatch)

    response = client.post("/", data={"ip": "192.0.2.10"})

    assert response.history[0].status_code == 303
    assert response.request.method == "GET"
    assert response.url.path == "/ip/192.0.2.10"
    assert "Example Cloud" in response.text


def test_form_submission_reports_invalid_ip(monkeypatch):
    stub_checker(monkeypatch)

    response = client.get("/", params={"ip": "not-an-ip"})

    assert response.status_code == 400
    assert "not-an-ip is not a valid IP address." in response.text
    assert client.get("/", params={"ip": ""}).status_code == 400


def test_ipv6_spellings_redirect_to_shared_result():
    for original, canonical in (
        ("2606:4700:0000:0000:0000:0000:0000:0001", "2606:4700::1"),
        ("2001:0DB8:0000:0000:0000:0000:192.0.2.123", "2001:db8::c000:27b"),
    ):
        expected = f"/ip/{canonical}"
        form_redirect = client.get("/", params={"ip": original}, follow_redirects=False)
        direct_redirect = client.get(f"/ip/{original}", follow_redirects=False)
        assert form_redirect.headers["location"] == direct_redirect.headers["location"] == expected
        response = client.get(expected)
        assert response.status_code == 200
        assert not response.history


def test_valid_ip_with_no_provider_match_has_shareable_page():
    response = client.get("/ip/192.0.2.10")

    assert response.status_code == 200
    assert 'value="192.0.2.10"' in response.text
    assert "No match for 192.0.2.10 in the provider ranges we track." in response.text
    assert client.get("/api/ip/192.0.2.10").status_code == 404


def test_lookup_redirects_keep_the_public_origin_behind_tls_proxy():
    with TestClient(main.app, base_url="http://internal-backend") as backend:
        for path in ("/?ip=104.16.0.1", "/ip/104.16.0.1/", "/ip/104.16.0.1///"):
            response = backend.get(path, follow_redirects=False)

            assert response.is_redirect
            assert response.headers["location"] == "/ip/104.16.0.1"
            assert response.headers["cache-control"] == "no-store"


def test_lookup_page_rejects_invalid_path_ips():
    for ip in ("not-an-ip", "fe80::1%25eth0", "not-an%0Aip/", "1" * (main.MAX_LOOKUP_IP_LENGTH + 1)):
        response = client.get(f"/ip/{ip}", follow_redirects=False)

        assert response.status_code == 400
        assert "location" not in response.headers
        assert response.headers["cache-control"] == "no-store"

    assert client.get("/ip/104.16.0.1/extra").status_code == 404


def test_template_escapes_provider_data(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: True)
    monkeypatch.setattr(main.checker, "lookup_ip", lambda value: [{
        "provider": '<img src=x onerror="alert(1)">',
        "cidr": "192.0.2.0/24",
        "service": "</pre><script>alert(1)</script>",
    }])

    response = client.get("/ip/192.0.2.10")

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

    response = client.get("/", params={"ip": "1" * (main.MAX_LOOKUP_IP_LENGTH + 1)})
    api_response = client.get("/api/ip/" + "1" * (main.MAX_IP_LENGTH + 1))

    assert response.status_code == 400
    assert "IP address is too long." in response.text
    assert api_response.status_code == 400
    assert api_response.json() == {"error": "IP address is too long."}


def test_invalid_input_cannot_create_a_shell_command(monkeypatch):
    monkeypatch.setattr(main.checker, "is_ip_address", lambda value: False)

    response = client.get("/", params={"ip": "$(touch /tmp/copied-command)"})

    assert response.status_code == 400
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
