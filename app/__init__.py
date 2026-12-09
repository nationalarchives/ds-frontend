import logging
import os

import sentry_sdk
from flask import Flask, request
from jinja2 import ChoiceLoader, PackageLoader
from sentry_sdk.types import Event, Hint
from tna_utilities.currency import pretty_price, pretty_price_range
from tna_utilities.datetime import (
    is_today_in_date_range,
    pretty_date,
    pretty_date_range,
    pretty_datetime,
    pretty_datetime_range,
    seconds_to_duration,
    seconds_to_iso_8601_duration,
)
from tna_utilities.string import slugify, unslugify
from tna_utilities.url import QueryStringTransformer

from app.lib.context_processor import (
    cookie_preference,
    display_phase_banner,
    icon,
    icon_brand,
    icon_brand_fw,
    icon_fw,
    now_iso_8601,
    now_iso_8601_date,
    now_rfc_822,
)
from app.lib.talisman import talisman
from app.lib.template_filters import (
    domain_from_url,
    file_type_icon,
    format_date_string_as_rfc_822,
    headings_list,
    html_to_text,
    is_today_or_future,
    key_stage_ranges,
    month_year,
    multiline_address_to_single_line,
    parse_json,
    pretty_date_with_day,
    pretty_datetime_with_day,
    sidebar_items_from_wagtail_streamfield,
    streamfield_contains_code_block,
    streamfield_contains_media,
    strip_day_from_date,
    strip_time_from_date,
    supertitle_from_domain,
    tna_html,
    url_encode,
    wagtail_table_parser,
)


def create_app(config_class):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if proxy_depth := app.config["PROXY_DEPTH"]:
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=proxy_depth,
            x_proto=proxy_depth,
            x_host=proxy_depth,
        )

    if app.config["SENTRY_DSN"]:

        def before_send(event: Event, hint: Hint) -> Event | None:
            # Filter out preview page errors
            if event.get("transaction") == "wagtail.preview_page":
                return None
            return event

        sentry_sdk.init(
            dsn=app.config["SENTRY_DSN"],
            environment=app.config["ENVIRONMENT_NAME"],
            release=(
                f"ds-frontend@{app.config['BUILD_VERSION']}"
                if app.config["BUILD_VERSION"]
                else ""
            ),
            sample_rate=app.config["SENTRY_SAMPLE_RATE"],
            traces_sample_rate=app.config["SENTRY_SAMPLE_RATE"],
            profiles_sample_rate=app.config["SENTRY_SAMPLE_RATE"],
            before_send=before_send,
        )

    gunicorn_error_logger = logging.getLogger("gunicorn.error")
    app.logger.handlers.extend(gunicorn_error_logger.handlers)
    app.logger.setLevel(
        gunicorn_error_logger.level or os.getenv("LOG_LEVEL", "warning").upper()
    )

    talisman.init_app(
        app,
        content_security_policy=app.config["CONTENT_SECURITY_POLICY"],
        allow_google_content_security_policy=True,
        allow_typekit_content_security_policy=True,
        force_https=app.config["FORCE_HTTPS"],
    )

    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True
    app.jinja_env.autoescape = True
    app.jinja_env.loader = ChoiceLoader(
        [
            PackageLoader("app"),
            PackageLoader("tna_frontend_jinja"),
        ]
    )
    app.jinja_env.add_extension("jinja2.ext.do")
    app.jinja_env.globals.update(
        {
            "icon": icon,
            "icon_fw": icon_fw,
            "icon_brand": icon_brand,
            "icon_brand_fw": icon_brand_fw,
        }
    )

    filter_functions = [
        domain_from_url,
        file_type_icon,
        format_date_string_as_rfc_822,
        headings_list,
        html_to_text,
        is_today_or_future,
        key_stage_ranges,
        parse_json,
        pretty_date,
        pretty_date_with_day,
        pretty_datetime_with_day,
        pretty_datetime,
        strip_day_from_date,
        strip_time_from_date,
        month_year,
        multiline_address_to_single_line,
        pretty_price,
        seconds_to_iso_8601_duration,
        seconds_to_duration,
        sidebar_items_from_wagtail_streamfield,
        slugify,
        supertitle_from_domain,
        tna_html,
        unslugify,
        url_encode,
        streamfield_contains_code_block,
        streamfield_contains_media,
        wagtail_table_parser,
    ]

    for filter_function in filter_functions:
        app.add_template_filter(filter_function)

    @app.context_processor
    def context_processor():
        qs = QueryStringTransformer(
            list(request.args.lists()) if request else [], tolerant=True
        )
        return {
            "cookie_preference": cookie_preference,
            "display_phase_banner": display_phase_banner,
            "now_iso_8601": now_iso_8601,
            "now_iso_8601_date": now_iso_8601_date,
            "now_rfc_822": now_rfc_822,
            "pretty_date_range": pretty_date_range,
            "pretty_datetime_range": pretty_datetime_range,
            "pretty_price_range": pretty_price_range,
            "is_today_in_date_range": is_today_in_date_range,
            "qs_parameter_values": lambda parameter: qs.parameter_values(parameter),
            "qs_is_value_in_parameter": lambda parameter, value: (
                qs.is_value_in_parameter(parameter, value)
            ),
            "qs_update_parameter": lambda parameter, value: (
                qs.new().update_parameter(parameter, value).get_query_string()
            ),
            "app_config": {
                "ENVIRONMENT_NAME": app.config["ENVIRONMENT_NAME"],
                "CONTAINER_IMAGE": app.config["CONTAINER_IMAGE"],
                "BUILD_VERSION": app.config["BUILD_VERSION"],
                "TNA_FRONTEND_VERSION": app.config["TNA_FRONTEND_VERSION"],
                "TNA_FRONTEND_JINJA_VERSION": app.config["TNA_FRONTEND_JINJA_VERSION"],
                "COOKIE_DOMAIN": app.config["COOKIE_DOMAIN"],
                "COOKIE_PREFERENCES_URL": app.config["COOKIE_PREFERENCES_URL"],
                "COOKIE_PREFERENCES_SET_KEY": app.config["COOKIE_PREFERENCES_SET_KEY"],
                "GA4_ID": app.config["GA4_ID"],
                "SENTRY_JS_ID": app.config["SENTRY_JS_ID"],
                "SENTRY_SAMPLE_RATE": app.config["SENTRY_SAMPLE_RATE"],
                "SIDEBAR_SCROLL_TOP_THRESHOLD": app.config[
                    "SIDEBAR_SCROLL_TOP_THRESHOLD"
                ],
            },
            "feature": {
                "PHASE_BANNER": app.config["FEATURE_PHASE_BANNER"],
            },
        }

    from .error_pages import bp as error_pages_bp
    from .feeds import bp as feeds_bp
    from .main import bp as main_bp
    from .search import bp as search_bp
    from .sitemaps import bp as sitemaps_bp
    from .wagtail import bp as wagtail_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(sitemaps_bp)
    app.register_blueprint(error_pages_bp, url_prefix="/error")
    app.register_blueprint(feeds_bp, url_prefix="/feeds")
    app.register_blueprint(search_bp, url_prefix="/search")
    app.register_blueprint(wagtail_bp)

    return app
