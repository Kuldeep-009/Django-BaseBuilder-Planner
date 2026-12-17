import json
from functools import lru_cache
from pathlib import Path

from django.templatetags.static import static

from .models import Game

DATA_PATH = Path(__file__).parent / "data" / "catalog.json"


def media(relative_path):
    return static("atlas/media/" + relative_path)


@lru_cache(maxsize=1)
def load_atlas():
    with DATA_PATH.open(encoding="utf-8") as source:
        data = json.load(source)

    for slug, profile in data["profiles"].items():
        profile["slug"] = slug
        profile["game"] = data["games"][slug]
        profile["game"]["slug"] = slug
        photo_index = data["photos"]
        references = data["references"]
        for site in profile["sites"]:
            site["photo"] = photo_index.get(site["id"])
            site["reference"] = references.get(site["id"])
            site["resources"] = site.get("availability") or site.get("materials")
            site["caveat"] = site.get("watch") or site.get("caution")
            source_index = site.get("source")
            site["citations"] = (
                [profile["sources"][key] for key in site["links"]]
                if slug == "palworld" else
                [profile["sources"][source_index]] if isinstance(source_index, int) else []
            )
        profile["by_id"] = {site["id"]: site for site in profile["sites"]}
    return data


def visible_games():
    atlas = load_atlas()
    records = Game.objects.filter(is_visible=True).in_bulk(field_name="slug")
    for slug, game in atlas["games"].items():
        record = records.get(slug)
        if record is not None:
            yield {
                **game,
                "name": record.name,
                "subtitle": record.subtitle,
                "site_count": len(atlas["profiles"][slug]["sites"]),
            }


def visible_profile(slug):
    template = load_atlas()["profiles"].get(slug)
    if template is None:
        return None

    record = Game.objects.filter(slug=slug, is_visible=True).prefetch_related("locations").first()
    if record is None:
        return None

    edits = {location.slug: location for location in record.locations.all()}
    sites = [apply_location_edits(site, edits.get(site["id"])) for site in template["sites"]]
    return {
        **template,
        "game": {**template["game"], "name": record.name, "subtitle": record.subtitle},
        "intro": record.introduction,
        "note": record.research_note,
        "sites": sites,
        "by_id": {site["id"]: site for site in sites},
    }


def apply_location_edits(site, record):
    if record is None:
        return site

    reference = None
    if record.map_label:
        reference = {
            "kind": (site["reference"] or {}).get("kind", "landmark"),
            "label": record.map_label,
            "source": record.map_source,
        }
    photo = site["photo"]
    if photo:
        photo = {
            **photo,
            "label": record.photo_caption or photo["label"],
            "credit": record.photo_credit or photo["credit"],
        }
    return {
        **site,
        "name": record.name,
        "region": record.region,
        "terrain": record.terrain,
        "resources": record.resources,
        "caveat": record.build_considerations,
        "evidence": record.evidence,
        "reference": reference,
        "photo": photo,
    }


def site_detail(site):
    site = site.copy()
    if site["photo"]:
        site["photo_url"] = media("location-photos/" + site["id"] + ".webp")
    return site
