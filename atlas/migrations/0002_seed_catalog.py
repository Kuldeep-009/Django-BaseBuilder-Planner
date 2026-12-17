import json
from pathlib import Path

from django.db import migrations


def seed_catalog(apps, schema_editor):
    Game = apps.get_model("atlas", "Game")
    Location = apps.get_model("atlas", "Location")
    database = schema_editor.connection.alias
    catalog = Path(__file__).resolve().parents[1] / "data" / "catalog.json"
    with catalog.open(encoding="utf-8") as source:
        data = json.load(source)

    for slug, game_data in data["games"].items():
        profile = data["profiles"][slug]
        game, _ = Game.objects.using(database).get_or_create(
            slug=slug,
            defaults={
                "name": game_data["name"],
                "subtitle": game_data["subtitle"],
                "introduction": profile.get("intro", ""),
                "research_note": profile.get("note", ""),
            },
        )
        for site in profile["sites"]:
            site_id = site["id"]
            reference = data["references"].get(site_id, {})
            photo = data["photos"].get(site_id, {})
            Location.objects.using(database).get_or_create(
                game=game,
                slug=site_id,
                defaults={
                    "name": site["name"],
                    "region": site["region"],
                    "terrain": site["terrain"],
                    "resources": site.get("availability") or site.get("materials") or "",
                    "build_considerations": site.get("watch") or site.get("caution") or "",
                    "evidence": site.get("evidence") or "",
                    "map_label": reference.get("label", ""),
                    "map_source": reference.get("source", ""),
                    "photo_caption": photo.get("label", ""),
                    "photo_credit": photo.get("credit", ""),
                },
            )


class Migration(migrations.Migration):
    dependencies = [("atlas", "0001_initial")]
    operations = [migrations.RunPython(seed_catalog, migrations.RunPython.noop)]
