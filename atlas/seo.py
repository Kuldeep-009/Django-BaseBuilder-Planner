"""Public crawler discovery endpoints; never advertise private game data."""
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.urls import reverse
from django.views.decorators.http import require_GET

from .catalog import visible_games, visible_profile


@login_not_required
@require_GET
def robots(request):
    if settings.REQUIRE_LOGIN == "1":
        body = "User-agent: *\nDisallow: /\n"
    else:
        sitemap_url = request.build_absolute_uri(reverse("atlas:sitemap"))
        body = ("User-agent: *\nAllow: /\nDisallow: /admin/\n"
                "Disallow: /login/\nDisallow: /logout/\n"
                f"Sitemap: {sitemap_url}\n")
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@login_not_required
@require_GET
def sitemap(request):
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def add(name, *args):
        url = SubElement(root, "url")
        SubElement(url, "loc").text = request.build_absolute_uri(reverse("atlas:" + name, args=args))

    if settings.REQUIRE_LOGIN == "0":
        add("home")
        for game in visible_games():
            slug = game["slug"]
            profile = visible_profile(slug)
            if profile is None:
                continue
            for page in ("locations", "compare", "planner", "layouts", "checklist"):
                add(page, slug)
            for site in profile["sites"]:
                add("location", slug, site["id"])
            if slug == "palworld":
                add("routes", slug)
            if slug == "satisfactory":
                add("calculator", slug)
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True),
                        content_type="application/xml; charset=utf-8")
