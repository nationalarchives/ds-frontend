import math
import re
from urllib.parse import quote, unquote, urlparse

from bs4 import BeautifulSoup
from flask import (
    current_app,
    g,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from markdownify import markdownify
from pydash import objects
from tna_utilities.api import ResourceForbiddenError, ResourceNotFoundError
from tna_utilities.flask import (
    cacheable_duration,
    cacheable_duration_cloudfront,
    do_not_cache,
)
from tna_utilities.url import QueryStringTransformer

from app.error_pages.routes import (
    bad_gateway_error,
    bad_request_error,
    forbidden_error,
    page_not_found_error,
)
from app.lib.content_negotiation import get_requested_accept
from app.lib.og_images import (
    generate_blank_og_image,
    generate_external_og_image,
    generate_og_image_from_page_data,
)
from app.lib.pagination import pagination
from app.wagtail import bp
from app.wagtail.api import global_alerts, search
from app.wagtail.render import render_content_page

from .api import (
    image,
    media,
    page_details,
    page_details_by_uri,
    page_preview,
    redirect_by_uri,
)


@bp.route("/preview/")
@do_not_cache()
def preview_page():
    content_type = request.args.get("content_type")
    token = request.args.get("token")
    if not content_type or not token:
        return page_not_found_error(True)
    try:
        page_data = page_preview(content_type, token)
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except ResourceForbiddenError:
        return forbidden_error()
    except Exception:
        current_app.logger.exception("Failed to get page preview data")
        return bad_gateway_error()
    try:
        return render_content_page(
            page_data | {"page_preview": True, "id": objects.get(page_data, "id", 0)}
        )
    except Exception:
        current_app.logger.exception("Failed to render page preview")
        return bad_gateway_error()


@bp.route("/preview/<int:page_id>/", methods=["GET", "POST"])
@do_not_cache()
def preview_protected_page(page_id: int):
    """
    Renders a preview of a Wagtail page that is password protected.
    """

    try:
        # Get the page details from Wagtail by its and include the provided password
        password = objects.get(request.form, "password", "")
        params = {"password": password}
        page_data = page_details(
            page_id=page_id,
            params=params,
        )
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except ResourceForbiddenError:
        return forbidden_error()
    except Exception:
        current_app.logger.exception("Failed to render page preview")
        return bad_gateway_error()

    # Check if the page is password protected
    if objects.get(page_data, "meta.privacy") == "password":
        # If meta.locked is True then the page is still locked which means the password
        # is not correct
        if objects.get(page_data, "meta.locked"):
            if request.method == "POST" and "password" in request.form:
                if request.form["password"] == "":
                    page_data["error"] = "Enter a password"
                else:
                    page_data["error"] = "Incorrect password"

            # Render the password protected page template
            return render_template(
                "errors/password_protected.html",
                page_data=page_data,
            )

        # If the page is not password protected, render the protected page
        return render_content_page(page_data)

    # If the page is no longer password protected, redirect to the main page URL
    if url := objects.get(page_data, "meta.url"):
        return redirect(url, code=302)

    return bad_gateway_error()


@bp.route("/page/<int:page_id>/")
def page_permalink(page_id: int):
    """
    Redirects to the Wagtail page by its ID, if it exists, acting as a permalink.
    """

    try:
        # Get the page details from Wagtail by its ID
        page_data = page_details(page_id)
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except ResourceForbiddenError:
        return forbidden_error()
    except Exception:
        current_app.logger.exception("Failed to get page details")
        return bad_gateway_error()

    # If the page has a URL, redirect to it
    if url := objects.get(page_data, "meta.url"):
        return redirect(url, code=302)

    # If the page does not have a URL, log an error and return a 502 error page
    current_app.logger.error(f"Cannot generate permalink for page: {page_id}")
    return bad_gateway_error()


@bp.route("/", defaults={"path": "/"})
@bp.route("/<path:path>/")
@get_requested_accept(["text/html", "text/markdown"])
def page(path: str, preferred_content_type: str | None):
    return html_markdown_page(path, preferred_content_type)


@bp.route("/md/", defaults={"path": "/"})
@bp.route("/md/<path:path>/")
def markdown_page(path: str):
    return html_markdown_page(path, preferred_content_type="text/markdown")


@bp.route("/index.md", defaults={"path": "/"})
@bp.route("/<path:path>/index.md")
def markdown_page_index(path: str):
    return html_markdown_page(path, preferred_content_type="text/markdown")


def html_markdown_page(path: str, preferred_content_type: str | None):
    """
    This function handles the majority of Wagtail page requests.

    Renders a Wagtail page by its path, or tries to redirect to an external redirection
    if the page does not exist. If the page is password protected, it redirects to the
    preview page where the user can enter the password.

    If the page has a URL that is different from the requested path, it redirects to
    the canonical URL, which covers internal redirects added in Wagtail and if the
    page is an alias of another page, it redirects to the canonical page.
    """

    try:
        # Get the page details from Wagtail by the requested URI
        page_data = page_details_by_uri(unquote(f"/{path}/"))
    except ResourceNotFoundError:
        # If no page is found, try to match the requested path with any of the external
        # redirects added in Wagtail
        if current_app.config["SERVE_WAGTAIL_EXTERNAL_REDIRECTIONS"]:
            return try_external_redirect(path)
        return page_not_found_error(True)
    except Exception:
        # If any other error occurs, log it and return a generic API error page
        # with a 502 status code
        current_app.logger.exception("Failed to render page")
        return bad_gateway_error()

    # If the page data does not contain meta information, return a 502 error
    # as it is not possible to render the page without it
    if "meta" not in page_data:
        current_app.logger.error("Page meta not available")
        return bad_gateway_error()

    # If the page is password protected, redirect to the preview page
    if objects.get(page_data, "meta.privacy") == "password":
        return redirect(
            url_for(
                "wagtail.preview_protected_page",
                page_id=page_data["id"],
            ),
            code=302,
        )

    # We can redirect to an alias page to its canonical page if
    # REDIRECT_WAGTAIL_ALIAS_PAGES is set to True
    rediect_url = objects.get(page_data, "meta.alias_of.url")
    if rediect_url and current_app.config["REDIRECT_WAGTAIL_ALIAS_PAGES"]:
        return redirect(rediect_url, code=302)

    # If the page has a URL that is different from the requested path, redirect to it
    # which covers internal redirects added in Wagtail
    if current_app.config["SERVE_WAGTAIL_PAGE_REDIRECTIONS"] and (
        urlparse(objects.get(page_data, "meta.url")).path
        != urlparse(f"/{quote(path)}/").path
    ):
        rediect_url = objects.get(page_data, "meta.url")
        return redirect(quote(rediect_url), code=302)

    # Render the page content
    page_content = render_content_page(page_data)

    # If the preferred content type is Markdown and Markdown is not disabled, convert the HTML page content to Markdown
    if preferred_content_type == "text/markdown" and not g.get(
        "markdown_disabled", False
    ):
        markdown_response = make_response(page_content)
        if not 200 <= markdown_response.status_code < 300:
            return markdown_response
        document = BeautifulSoup(markdown_response.get_data(), "html.parser")
        content = document.find("main") or document
        hide_classes = [
            r"tna-\!--hide-on-print",
            "tna-cookie-banner",
            "tna-footer",
            "tna-global-header",
            "tna-skip-link",
        ]
        for hide_class in hide_classes:
            for block in content.select(f".{hide_class}"):
                block.decompose()
        markdown_content = markdownify(
            str(content),
            heading_style="ATX",
            wrap=True,
        ).strip()
        markdown_content = re.sub(
            r"#heading-(.+)-[a-f0-9-]{36}", r"#\1", markdown_content
        )
        markdown_content = re.sub(r"(\n\s*){3,}", "\n\n", markdown_content)
        # markdown_content = re.sub(
        #     rf"https://{request.host}/(?!md/|og/|media/)([^ \n]*)",
        #     rf"https://{request.host}/md/\1",
        #     markdown_content,
        # )
        markdown_response.set_data(markdown_content)
        markdown_response.mimetype = "text/markdown"
        for header in (
            "ETag",
            "Content-MD5",
            "Digest",
            "Content-Digest",
            "Repr-Digest",
        ):
            markdown_response.headers.pop(header, None)
        return markdown_response

    # Prepare the HTML response with a link to the Markdown version of the page
    html_response = make_response(page_content)
    html_response.headers.update(
        {
            "Link": f'<{url_for("wagtail.markdown_page", path=None if request.path == "/" else request.path.strip("/"), _external=True, _scheme="https")}>; rel=alternate; type=text/markdown; title="Markdown version", <{url_for("main.llms_txt", _external=True, _scheme="https")}>; rel="describedby"'
        }
    )

    # Return the final page content
    return html_response


def try_external_redirect(path: str):
    """
    Renders a video details page.
    """

    # Normalise the path to ensure it starts with a slash and does not end with one
    if not path.startswith("/"):
        path = "/" + path
    if path.endswith("/") and len(path) > 1:
        path = path[:-1]

    # Build a query string from the request arguments
    query_string_keys = request.args.keys()
    query_string = "&".join(
        [f"{key}={request.args.get(key)}" for key in sorted(query_string_keys)]
    )
    if query_string:
        path = f"{path}?{query_string}"

    try:
        # Attempt to get the redirect data by the requested path
        redirect_data = redirect_by_uri(path)
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except Exception:
        current_app.logger.exception("Failed to get redirect")
        return bad_gateway_error()

    # Get the redirect destination and whether it is permanent
    rediect_destination = redirect_data.get("location", "/")
    is_permanent = redirect_data.get("is_permanent", False)

    # Return the redirect to the user
    return redirect(
        rediect_destination,
        code=(301 if is_permanent else 302),
    )


@bp.route("/<any(video,audio):media_type>/<uuid:media_uuid>/")
@cacheable_duration_cloudfront(3600, 86400, 60, 86400)
def audio_video_page(media_type: str, media_uuid: str):
    """
    Renders a video details page.
    """

    try:
        media_data = media(media_uuid=media_uuid)
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except ResourceForbiddenError:
        return forbidden_error()
    except Exception:
        current_app.logger.exception("Failed to get video")
        return bad_gateway_error()
    if media_data["media_type"] != media_type:
        return redirect(
            url_for(
                "wagtail.audio_video_page",
                media_type=media_data["media_type"],
                media_uuid=media_uuid,
            ),
            code=302,
        )
    return render_template(
        "media/audio_video.html", media_data=media_data, global_alert=global_alerts()
    )


@bp.route("/image/<uuid:image_uuid>/")
@cacheable_duration_cloudfront(3600, 86400, 60, 86400)
def image_page(image_uuid: str):
    """
    Renders an image details page.
    """

    try:
        image_data = image(image_uuid=image_uuid)
    except ResourceNotFoundError:
        return page_not_found_error(True)
    except ResourceForbiddenError:
        return forbidden_error()
    except Exception:
        current_app.logger.exception("Failed to get image")
        return bad_gateway_error()
    return render_template(
        "media/image.html", image_data=image_data, global_alert=global_alerts()
    )


@bp.route("/og/", defaults={"page_path": ""})
@bp.route("/og/<path:page_path>/")
@cacheable_duration(86400)
def og_image(page_path: str):
    try:
        page_data = page_details_by_uri(unquote(f"/{page_path}/"))
        return generate_og_image_from_page_data(page_data)
    except ResourceNotFoundError:
        return generate_external_og_image(page_path)
    return generate_blank_og_image()


@bp.route("/explore-the-collection/search/")
def search_explore_the_collection():
    """
    Show a search page for the Explore the collection section with a fixed URL.

    In the future, this might be added to Wagtail as a customisable search page
    """

    children_per_page = 12
    page = 1
    if request.args.get("page"):
        try:
            page = int(request.args.get("page", 1))
        except ValueError:
            current_app.logger.warning(
                f"Invalid page number '{request.args.get('page')}' for Explore the collection search"
            )
            return bad_request_error()
    if page < 1:
        current_app.logger.warning(
            f"Page number {page} is less than 1 for Explore the collection search"
        )
        return bad_request_error()
    query = unquote(request.args.get("q", "")).strip(" ")
    params = {"descendant_of_path": "/explore-the-collection/"}
    order = request.args.get("order", "relevance")
    if order == "date":
        params = params | {"order": "-first_published_at"}
    elif order != "relevance":
        params = params | {"order": order}
    results = search(
        query=query,
        page=page,
        limit=children_per_page,
        params=params,
    )

    total_results = objects.get(results, "meta.total_count", 0)
    pages = math.ceil(total_results / children_per_page)

    if pages > 0 and page > pages:
        return page_not_found_error(True)

    qs = QueryStringTransformer(list(request.args.lists()), tolerant=True)

    return render_template(
        "explore_the_collection/search.html",
        q=query,
        global_alert=global_alerts(),
        results=results,
        page=page,
        pages=pages,
        children_per_page=children_per_page,
        total_results=total_results,
        pagination=pagination(qs, pages, page),
    )
