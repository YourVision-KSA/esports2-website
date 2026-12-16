"""Production settings fail CLOSED (audit 2026-11-13, finding 3).

Each case imports esports.settings.production in a fresh Python process with a fully
controlled environment (the settings run at import time, so this cannot be done with
override_settings). Every variable is set explicitly — base.py's read_env() only fills
variables that are NOT set, so the developer's .env cannot leak into these cases.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

GOOD = {
    "SECRET_KEY": "prod-secret-" + "k" * 40,
    "SIGNALS_SALT": "prod-salt-" + "s" * 40,
    "TURNSTILE_SECRET": "0x4AAAAAAA-real-secret",
    "TURNSTILE_SITE_KEY": "0x4AAAAAAA-real-site-key",
    "TURNSTILE_ENABLED": "True",
    "INTERNAL_TOKEN": "prod-internal-" + "i" * 40,
    "SITE_BASE_URL": "https://esports.example.sa",
    "CF_ORIGIN_TOKEN": "shield-secret-" + "c" * 40,
    "ALLOW_NO_ORIGIN_SHIELD": "False",
    "ALLOWED_HOSTS": "esports.example.sa",
    "DATABASE_URL": "postgres://u:p@127.0.0.1:5432/x",
}

PROBE = (
    "import json, django; from django.conf import settings; django.setup(); "
    "print(json.dumps({k: getattr(settings, k) for k in "
    "('TURNSTILE_ENABLED', 'SITE_BASE_URL', 'CF_ORIGIN_TOKEN', 'REQUIRE_2FA', 'MIDDLEWARE', "
    "'CSRF_COOKIE_HTTPONLY', 'SESSION_COOKIE_SECURE', 'CSRF_COOKIE_SECURE')}))"
)


def load(**overrides):
    env = {
        "PATH": os.environ.get("PATH", ""),
        "DJANGO_SETTINGS_MODULE": "esports.settings.production",
        **GOOD,
        **overrides,
    }
    if os.name == "nt":
        # Winsock (asyncio's _overlapped, imported via django.setup()) fails with
        # WinError 10106 unless the subprocess inherits SYSTEMROOT. Not a Django
        # setting, so the "fully controlled environment" guarantee is unaffected.
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return subprocess.run(
        [sys.executable, "-c", PROBE], cwd=ROOT, env=env, capture_output=True, text=True
    )


def test_complete_production_config_starts():
    result = load()
    assert result.returncode == 0, result.stderr
    values = json.loads(result.stdout)
    assert values["TURNSTILE_ENABLED"] is True
    assert values["SITE_BASE_URL"] == "https://esports.example.sa"
    assert values["REQUIRE_2FA"] is True
    assert values["CSRF_COOKIE_HTTPONLY"] is values["SESSION_COOKIE_SECURE"] is True
    assert values["CSRF_COOKIE_SECURE"] is True
    # First, so responses returned by any other middleware carry the CSP too.
    assert values["MIDDLEWARE"][0] == "core.middleware.SecurityHeadersMiddleware"


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"CF_ORIGIN_TOKEN": ""}, "CF_ORIGIN_TOKEN is not set"),
        ({"TURNSTILE_ENABLED": "False"}, "TURNSTILE_ENABLED must not be False"),
        ({"TURNSTILE_SITE_KEY": ""}, "TURNSTILE_SITE_KEY is not set"),
        ({"TURNSTILE_SITE_KEY": "1x00000000000000000000AA"}, "test key"),
        ({"TURNSTILE_SECRET": "1x0000000000000000000000000000000AA"}, "test key"),
        ({"SITE_BASE_URL": ""}, "SITE_BASE_URL is not set"),
        ({"SITE_BASE_URL": "http://esports.example.sa"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://127.0.0.1:8000"}, "SITE_BASE_URL must be"),
        # security review 2026-12-15, finding 5: path/query, local hosts, userinfo
        ({"SITE_BASE_URL": "https://esports.example.sa/en/"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://esports.example.sa?x=1"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://esports.example.sa/#top"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://localhost"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://localhost:8000"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://192.168.1.5"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://[::1]"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://user@esports.example.sa"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://"}, "SITE_BASE_URL must be"),
        ({"SITE_BASE_URL": "https://intranet"}, "SITE_BASE_URL must be"),
        ({"SECRET_KEY": ""}, "SECRET_KEY is not set"),
        ({"SECRET_KEY": "dev-only-change-me"}, "dev default"),
        ({"SIGNALS_SALT": "dev-only-salt"}, "dev default"),
    ],
)
def test_misconfigured_production_refuses_to_start(overrides, message):
    result = load(**overrides)
    assert result.returncode != 0
    assert "Production misconfiguration" in result.stderr and message in result.stderr


WEAK = [
    "build-only",  # printed in the public Dockerfile before this fix
    "dev-only-" + "x" * 40,  # any dev default, even a long one
    "x",
    " ",
    "a" * 31,  # one short of the minimum
    " " * 10 + "a" * 10 + " " * 20,  # long only because of the padding
]


@pytest.mark.parametrize(
    "name", ["SECRET_KEY", "SIGNALS_SALT", "INTERNAL_TOKEN", "CF_ORIGIN_TOKEN"]
)
@pytest.mark.parametrize("weak", WEAK, ids=repr)
def test_weak_or_public_secrets_are_refused(name, weak):
    """Security review 2026-12-15, finding 5. (CF_ORIGIN_TOKEN is checked when it is set.)"""
    result = load(**{name: weak})
    assert result.returncode != 0
    assert "Production misconfiguration" in result.stderr and name in result.stderr


@pytest.mark.parametrize("name", ["TURNSTILE_SECRET", "TURNSTILE_SITE_KEY"])
@pytest.mark.parametrize("weak", ["build-only", "dev-only-anything"])
def test_turnstile_placeholders_are_refused(name, weak):
    result = load(**{name: weak})
    assert result.returncode != 0 and name in result.stderr


def test_32_character_secret_is_accepted_and_trailing_slash_origin_is_fine():
    result = load(SECRET_KEY="a" * 32, SITE_BASE_URL="https://esports.example.sa/")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["SITE_BASE_URL"] == "https://esports.example.sa"


def test_dockerfile_collectstatic_values_pass_the_production_checks():
    """The image build runs collectstatic under the production settings with its own
    throwaway values. They must satisfy the runtime checks (not be weakened), and must not
    be the public "build-only" string."""
    import re

    dockerfile = (ROOT / "Dockerfile").read_text()
    run = re.search(r"RUN BUILD_SECRET=.*?collectstatic --noinput", dockerfile, re.S).group(0)
    assert "build-only" not in dockerfile
    assert "secrets.token_urlsafe(48)" in run  # random per build, 64 characters
    assignments = dict(re.findall(r"\b([A-Z_]+)=(\S+)", run.replace("\\\n", " ")))
    values = {
        k: ("b" * 64 if v.startswith('"$BUILD_SECRET') else v) for k, v in assignments.items()
    }
    for name in ("SECRET_KEY", "SIGNALS_SALT", "INTERNAL_TOKEN", "CF_ORIGIN_TOKEN"):
        assert values[name] == "b" * 64, name  # all take the random value
    values.pop("BUILD_SECRET")
    result = load(**values)
    assert result.returncode == 0, result.stderr


def test_staging_without_cloudflare_must_opt_out_explicitly():
    result = load(CF_ORIGIN_TOKEN="", ALLOW_NO_ORIGIN_SHIELD="True")
    assert result.returncode == 0, result.stderr


LOG_PROBE = """
import json, sys, types, django
from django.conf import settings
django.setup()
from django.test import Client, override_settings
from django.urls import path

def boom(request):
    raise RuntimeError("kaboom-marker")

urls = types.ModuleType("probe_urls")
urls.urlpatterns = [path("boom/", boom)]
sys.modules["probe_urls"] = urls
with override_settings(ROOT_URLCONF="probe_urls"):
    response = Client(raise_request_exception=False).post(
        "/boom/", {"phone": "0551234567-secret-form-value"}, secure=True,
        HTTP_HOST="esports.example.sa", HTTP_X_ORIGIN_TOKEN=settings.CF_ORIGIN_TOKEN,
    )
print(json.dumps({"status": response.status_code, "admins": settings.ADMINS}))
"""


def test_unhandled_exception_logs_an_error_with_traceback_in_production():
    """Security review 2026-12-15, finding 2: with DEBUG=False, no LOGGING and empty
    ADMINS a 500 left nothing on stderr, so Cloud Error Reporting never saw it."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "DJANGO_SETTINGS_MODULE": "esports.settings.production",
        **GOOD,
    }
    result = subprocess.run(
        [sys.executable, "-c", LOG_PROBE], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout.strip().splitlines()[-1])
    assert out == {"status": 500, "admins": []}  # ADMINS stays empty: no form data by mail
    assert "ERROR django.request Internal Server Error: /boom/" in result.stderr
    assert "Traceback (most recent call last)" in result.stderr
    assert "RuntimeError: kaboom-marker" in result.stderr
    # request bodies / personal data are not part of the log output
    assert "secret-form-value" not in result.stderr
    assert "0551234567" not in result.stderr


def test_production_never_mails_error_reports():
    source = (ROOT / "esports" / "settings" / "production.py").read_text()
    assert "AdminEmailHandler" not in source and "mail_admins" not in source


def test_permissions_policy_is_set_with_the_csp_and_allows_only_the_door_camera(rf):
    from django.http import HttpResponse

    from core.middleware import PERMISSIONS_POLICY, SecurityHeadersMiddleware

    response = SecurityHeadersMiddleware(lambda request: HttpResponse())(rf.get("/"))
    assert response["Permissions-Policy"] == PERMISSIONS_POLICY
    features = dict(item.split("=", 1) for item in PERMISSIONS_POLICY.split(", "))
    assert features["camera"] == "(self)"  # /staff/checkin/ scanner, own origin only
    assert features["microphone"] == features["geolocation"] == features["payment"] == "()"
    assert [k for k, v in features.items() if v != "()"] == ["camera"]  # nothing else allowed

    def preset(request):
        r = HttpResponse()
        r["Permissions-Policy"] = "camera=()"
        return r

    assert SecurityHeadersMiddleware(preset)(rf.get("/"))["Permissions-Policy"] == "camera=()"


def test_scanner_page_uses_the_camera_and_nothing_else_the_policy_blocks():
    """If the scanner ever needs another feature, the policy has to change with it."""
    source = (ROOT / "frontend" / "src" / "scanner.js").read_text()
    assert "getUserMedia" in source
    for other in ("geolocation", "getDisplayMedia", "navigator.bluetooth", "navigator.usb"):
        assert other not in source


def test_login_redirect_goes_to_the_staff_home(settings):
    from django.urls import resolve

    assert settings.LOGIN_REDIRECT_URL == "/staff/"
    assert resolve(settings.LOGIN_REDIRECT_URL).url_name == "index"  # the admin index


def test_deploy_credentials_file_stays_out_of_the_image_and_the_repo():
    for name in (".dockerignore", ".gitignore"):
        lines = (ROOT / name).read_text().splitlines()
        assert any(line.endswith("gha-creds-*.json") for line in lines), name


def test_csp_header_added_unless_already_present(rf):
    from django.http import HttpResponse

    from core.middleware import CONTENT_SECURITY_POLICY, SecurityHeadersMiddleware

    response = SecurityHeadersMiddleware(lambda request: HttpResponse())(rf.get("/"))
    assert response["Content-Security-Policy"] == CONTENT_SECURITY_POLICY
    assert "frame-ancestors 'none'" in CONTENT_SECURITY_POLICY
    assert "https://challenges.cloudflare.com" in CONTENT_SECURITY_POLICY  # Turnstile

    def preset(request):
        r = HttpResponse()
        r["Content-Security-Policy"] = "default-src 'none'"
        return r

    assert (
        SecurityHeadersMiddleware(preset)(rf.get("/"))["Content-Security-Policy"]
        == "default-src 'none'"
    )


def _directives(policy: str) -> dict[str, list[str]]:
    return {part.split()[0]: part.split()[1:] for part in policy.split(";") if part.strip()}


def test_csp_allows_what_the_3d_hero_needs():
    """Pre-merge review: the hero scene loads a meshopt-compressed .glb. The decoder is
    WebAssembly ('wasm-unsafe-eval'), and the model's embedded textures reach the browser
    as blob: URLs (fetched → connect-src, decoded as images → img-src). Without these the
    scene silently falls back to the poster for every visitor."""
    from core.middleware import CONTENT_SECURITY_POLICY

    csp = _directives(CONTENT_SECURITY_POLICY)
    assert "'wasm-unsafe-eval'" in csp["script-src"]
    assert "blob:" in csp["connect-src"]
    assert "blob:" in csp["img-src"]
    # ...and nothing broader than that
    assert "'unsafe-eval'" not in csp["script-src"]
    assert "'unsafe-inline'" not in csp["script-src"]


def test_documented_edge_rule_matches_the_app_policy():
    """docs/operations.md tells staff which CSP to paste into the Cloudflare rule; the
    edge rule overrides the app's header, so the two must not drift apart."""
    import re
    from pathlib import Path

    from core.middleware import CONTENT_SECURITY_POLICY

    doc = (Path(__file__).resolve().parents[2] / "docs" / "operations.md").read_text()
    documented = re.search(r"`Content-Security-Policy: ([^`]+)`", doc).group(1)
    assert _directives(documented) == _directives(CONTENT_SECURITY_POLICY)


@pytest.fixture
def production_middleware(settings):
    """The same order production.py builds: the CSP middleware in front of base's list."""
    settings.MIDDLEWARE = ["core.middleware.SecurityHeadersMiddleware", *settings.MIDDLEWARE]


@pytest.mark.django_db
def test_responses_from_earlier_middleware_carry_the_csp(production_middleware, settings):
    from django.test import Client

    from core.middleware import CONTENT_SECURITY_POLICY

    # the https redirect (SecurityMiddleware)
    settings.SECURE_SSL_REDIRECT = True
    redirect = Client().get("/")
    assert redirect.status_code == 301
    assert redirect["Content-Security-Policy"] == CONTENT_SECURITY_POLICY
    settings.SECURE_SSL_REDIRECT = False

    # the origin-shield 403 (CloudflareOriginMiddleware)
    settings.CF_ORIGIN_TOKEN = "shield"
    blocked = Client().get("/")
    assert blocked.status_code == 403
    assert blocked["Content-Security-Policy"] == CONTENT_SECURITY_POLICY
    settings.CF_ORIGIN_TOKEN = ""

    # the CSRF failure page (CsrfViewMiddleware)
    csrf = Client(enforce_csrf_checks=True).post("/staff/login/", {"username": "x"})
    assert csrf.status_code == 403
    assert csrf["Content-Security-Policy"] == CONTENT_SECURITY_POLICY
