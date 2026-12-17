import json
import os
import tomllib
from typing import ClassVar

from flask import current_app
from pydash import objects
from tna_utilities import strtobool
from tna_utilities.security import CspGenerator


class Features:
    FEATURE_PHASE_BANNER: bool = strtobool(os.getenv("FEATURE_PHASE_BANNER", "True"))


class Production(Features):
    ENVIRONMENT_NAME: str = os.environ.get("ENVIRONMENT_NAME", "production")
    BUILD_VERSION: str = os.environ.get("BUILD_VERSION", "")
    CONTAINER_IMAGE: str = os.environ.get("CONTAINER_IMAGE", "")

    PROXY_DEPTH: int = int(os.environ.get("PROXY_DEPTH", "0"))
    TRUSTED_HOSTS: list[str] | None = [
        host.strip()
        for host in os.environ.get("TRUSTED_HOSTS", "").split(",")
        if host.strip()
    ] or None

    TNA_FRONTEND_VERSION: str = ""
    try:
        package_lock_json_path = os.path.join(
            os.path.realpath(os.path.dirname(__file__)),
            "package-lock.json",
        )
        with open(package_lock_json_path) as package_json:
            data = json.load(package_json)
            TNA_FRONTEND_VERSION: str = objects.get(
                data, "packages.node_modules/@nationalarchives/frontend.version", ""
            )
    except Exception:
        current_app.logger.exception("Error reading the version of TNA Frontend")
    TNA_FRONTEND_JINJA_VERSION = ""
    try:
        poetry_lock_toml_path = os.path.join(
            os.path.realpath(os.path.dirname(__file__)),
            "poetry.lock",
        )
        with open(poetry_lock_toml_path, "rb") as poetry_lock_toml:
            data = tomllib.load(poetry_lock_toml)
            for package in data.get("package", []):
                if package.get("name") == "tna-frontend-jinja":
                    TNA_FRONTEND_JINJA_VERSION = package.get("version", "")
                    break
    except Exception:
        current_app.logger.exception("Error reading the version of TNA Frontend Jinja")

    SECRET_KEY: str = os.environ.get("SECRET_KEY")
    if not SECRET_KEY:
        raise ValueError("SECRET_KEY environment variable is not set")

    DEBUG: bool = False

    SENTRY_DSN: str = os.getenv("SENTRY_DSN", "")
    SENTRY_JS_ID: str = os.getenv("SENTRY_JS_ID", "")
    SENTRY_SAMPLE_RATE: float = float(os.getenv("SENTRY_SAMPLE_RATE", "0.1"))

    WAGTAIL_API_URL: str = os.environ.get("WAGTAIL_API_URL", "").rstrip("/")
    WAGTAIL_API_KEY: str = os.environ.get("WAGTAIL_API_KEY", "")
    WAGTAIL_SITE_HOSTNAME: str = os.environ.get("WAGTAIL_SITE_HOSTNAME", "")
    WAGTAILAPI_LIMIT_MAX: int = int(os.environ.get("WAGTAILAPI_LIMIT_MAX", "20"))
    ITEMS_PER_SITEMAP: int = int(os.environ.get("ITEMS_PER_SITEMAP", "500"))
    ITEMS_PER_BLOG_FEED: int = int(os.environ.get("ITEMS_PER_BLOG_FEED", "50"))

    COOKIE_DOMAIN: str = os.environ.get("COOKIE_DOMAIN", ".nationalarchives.gov.uk")
    COOKIE_PREFERENCES_URL: str = os.environ.get("COOKIE_PREFERENCES_URL", "/cookies/")
    COOKIE_PREFERENCES_KEY: str = "cookie_preferences"
    COOKIE_PREFERENCES_SET_KEY: str = os.environ.get(
        "COOKIE_PREFERENCES_SET_KEY", "cookie_preferences_set"
    )

    CSP_REPORT_URI: str = os.environ.get("CSP_REPORT_URI", "")
    if CSP_REPORT_URI and BUILD_VERSION:
        CSP_REPORT_URI += f"&sentry_release={BUILD_VERSION}" if BUILD_VERSION else ""
    CONTENT_SECURITY_POLICY: ClassVar[dict] = {
        "default-src": os.environ.get("CSP_DEFAULT_SRC", CspGenerator.NONE).split(","),
        "base-uri": os.environ.get("CSP_BASE_URI", CspGenerator.NONE).split(","),
        "form-action": os.environ.get("CSP_FORM_ACTION", CspGenerator.SELF).split(","),
        "connect-src": os.environ.get("CSP_CONNECT_SRC", "").split(","),
        "font-src": os.environ.get("CSP_FONT_SRC", "").split(","),
        "frame-ancestors": os.environ.get("CSP_FRAME_ANCESTORS", "").split(","),
        "frame-src": os.environ.get("CSP_FRAME_SRC", "").split(","),
        "img-src": os.environ.get("CSP_IMG_SRC", "").split(","),
        "media-src": os.environ.get("CSP_MEDIA_SRC", "").split(","),
        "report-uri": CSP_REPORT_URI,
        "script-src": os.environ.get("CSP_SCRIPT_SRC", "").split(","),
        "style-src": os.environ.get("CSP_STYLE_SRC", "").split(","),
        "worker-src": os.environ.get("CSP_WORKER_SRC", "").split(","),
    }
    FORCE_HTTPS: bool = strtobool(os.getenv("FORCE_HTTPS", "True"))
    PREFERRED_URL_SCHEME: str = os.getenv("PREFERRED_URL_SCHEME", "https")

    GA4_ID: str = os.environ.get("GA4_ID", "")

    REDIRECT_WAGTAIL_ALIAS_PAGES: bool = strtobool(
        os.getenv("REDIRECT_WAGTAIL_ALIAS_PAGES", "True")
    )
    SERVE_WAGTAIL_PAGE_REDIRECTIONS: bool = strtobool(
        os.getenv("SERVE_WAGTAIL_PAGE_REDIRECTIONS", "True")
    )
    SERVE_WAGTAIL_EXTERNAL_REDIRECTIONS: bool = strtobool(
        os.getenv("SERVE_WAGTAIL_EXTERNAL_REDIRECTIONS", "True")
    )

    SHOW_PHASE_BANNER_ON_HOMEPAGE: bool = True
    SHOW_PHASE_BANNER_ON_URIS: ClassVar[list[str]] = [
        "/about-us/",
        "/accessibility-statement/",
        "/audio/",
        "/annual-report-and-accounts-2024-25/",
        "/blogs/",
        "/cookies/",
        "/education/",
        "/explore-the-collection/",
        "/freedom-of-information/",
        "/help/",
        "/image/",
        "/information-management/",
        "/maintenance/",
        "/mi5-official-secrets/",
        "/news/",
        "/people/",
        "/professional-guidance-and-services/",
        "/strategy-2025-2030/",
        "/terms-and-conditions/",
        "/whats-on/",
        "/video/",
        "/visit/",
    ]

    WEBARCHIVE_BASE_URL: str = os.environ.get(
        "WEBARCHIVE_BASE_URL", "https://webarchive.nationalarchives.gov.uk/ukgwa/+"
    ).rstrip("/")
    WEBARCHIVE_CDXJ_API_URL: str = os.environ.get(
        "WEBARCHIVE_CDXJ_API_URL", "https://webarchive.nationalarchives.gov.uk/ukgwa"
    ).rstrip("/")
    WEBARCHIVE_CDXJ_API_PATH: str = os.environ.get(
        "WEBARCHIVE_CDXJ_API_PATH", "cdx"
    ).strip("/")

    OG_DEFAULT_IMAGE: str = os.environ.get(
        "OG_DEFAULT_IMAGE",
        "https://www.nationalarchives.gov.uk/media/images/dz-grounds-of-the-n_JJQjRgA.976d85da.fill-900x600.format-webp.webpquality-70.bgcolor-fff.webp",
    )
    OG_CONTENT_BASE_URL: str = os.environ.get(
        "OG_CONTENT_BASE_URL", "https://www.nationalarchives.gov.uk"
    ).rstrip("/")
    OG_EXTERNAL_CONTENT_MAX_TITLE_LENGTH: int = int(
        os.environ.get("OG_EXTERNAL_CONTENT_MAX_TITLE_LENGTH", "60")
    )
    OG_EXTERNAL_CONTENT_MAX_BODY_LENGTH: int = int(
        os.environ.get("OG_EXTERNAL_CONTENT_MAX_BODY_LENGTH", "160")
    )

    SIDEBAR_SCROLL_TOP_THRESHOLD: int = int(
        os.getenv("SIDEBAR_SCROLL_TOP_THRESHOLD", "16")
    )


class Develop(Production):
    DEBUG: bool = strtobool(os.getenv("DEBUG", "True"))
    EXPLAIN_TEMPLATE_LOADING: bool = strtobool(
        os.getenv("EXPLAIN_TEMPLATE_LOADING", "True")
    )

    SENTRY_SAMPLE_RATE = float(os.getenv("SENTRY_SAMPLE_RATE", "0"))


class Test(Production):
    ENVIRONMENT_NAME = "test"
    BUILD_VERSION = "test"

    DEBUG = True
    TESTING = True
    EXPLAIN_TEMPLATE_LOADING = True

    SENTRY_DSN = ""
    SENTRY_SAMPLE_RATE = 0

    WAGTAIL_API_URL = "http://wagtail.test/api/v2"

    FORCE_HTTPS = False
    PREFERRED_URL_SCHEME = "http"

    REDIRECT_WAGTAIL_ALIAS_PAGES = True
    SERVE_WAGTAIL_PAGE_REDIRECTIONS = True
    SERVE_WAGTAIL_EXTERNAL_REDIRECTIONS = True
