from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .catalog import load_atlas, media
from .models import Game, Location

admin.site.site_header = "Base Builder Atlas administration"
admin.site.site_title = "Atlas administration"
admin.site.index_title = "Manage the atlas"


class CatalogAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        # Existing entries are tied to versioned map references and planner data.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Game)
class GameAdmin(CatalogAdmin):
    list_display = ("name", "subtitle", "is_visible")
    list_filter = ("is_visible",)
    search_fields = ("name", "subtitle", "slug")
    ordering = ("name",)
    readonly_fields = ("slug",)
    fields = ("slug", "name", "subtitle", "introduction", "research_note", "is_visible")

    def get_view_on_site_url(self, obj=None):
        if obj is None or not obj.is_visible:
            return None
        return reverse("atlas:locations", args=(obj.slug,))


@admin.register(Location)
class LocationAdmin(CatalogAdmin):
    list_display = ("name", "game", "region", "map_label")
    list_filter = ("game",)
    list_select_related = ("game",)
    search_fields = ("name", "region", "map_label", "resources")
    ordering = ("game__name", "name")
    readonly_fields = ("game", "slug", "photo_preview")
    fieldsets = (
        ("Location", {"fields": ("game", "slug", "name", "region")}),
        ("Scout notes", {"fields": ("terrain", "resources", "build_considerations", "evidence")}),
        ("Map and image", {"fields": ("map_label", "map_source", "photo_preview", "photo_caption", "photo_credit")}),
    )

    def get_view_on_site_url(self, obj=None):
        if obj is None or not obj.game.is_visible:
            return None
        return reverse("atlas:location", args=(obj.game.slug, obj.slug))

    @admin.display(description="Location image")
    def photo_preview(self, obj):
        if obj.slug not in load_atlas()["photos"]:
            return "No photo available"
        return format_html(
            '<img src="{}" alt="{}" width="280" style="max-width:100%;height:auto">',
            media(f"location-photos/{obj.slug}.webp"),
            obj.photo_caption or obj.name,
        )
