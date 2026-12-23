from django.shortcuts import render
from django.utils.cache import patch_vary_headers


def render_page(request, template, context, title):
    """Render a full page, or only its content when JavaScript asks for it.

    Partial requests send the header X-Partial: 1. The same URL then returns a
    fragment, so every page also works with a normal browser request.
    """
    partial = request.headers.get("X-Partial") == "1"
    context = {
        **context,
        "page_title": title,
        "base_template": "inventory/_partial.html"
        if partial
        else "inventory/base.html",
    }
    response = render(request, template, context)
    response["X-Title"] = title  # plain ASCII, so it is safe in a header
    patch_vary_headers(response, ["X-Partial"])
    return response
