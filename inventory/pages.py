from django.shortcuts import render
from django.urls import reverse
from django.utils.cache import patch_vary_headers

from .config import option

# Names of the headers that mark and describe a content-only request
PARTIAL_HEADER = "X-Partial"
PARTIAL_VALUE = "1"
TITLE_HEADER = "X-Title"
FULL_LAYOUT = "inventory/base.html"
FRAGMENT_LAYOUT = "inventory/_partial.html"


def is_partial(request):
    return request.headers.get(PARTIAL_HEADER) == PARTIAL_VALUE


def render_page(request, template, context, page_name):
    """Render a full page, or only its content when JavaScript asks for it."""
    site_name = option("SITE_NAME")
    title = f"{page_name} - {site_name}"
    context = {
        **context,
        "page_title": title,
        "site_name": site_name,
        "base_template": FRAGMENT_LAYOUT if is_partial(request) else FULL_LAYOUT,
        "partial_header": PARTIAL_HEADER,
        "partial_value": PARTIAL_VALUE,
        "title_header": TITLE_HEADER,
        "login_url": reverse("admin:login"),
    }
    response = render(request, template, context)
    response[TITLE_HEADER] = title
    patch_vary_headers(response, [PARTIAL_HEADER])
    return response
