from django.db import models


class Game(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=120, blank=True)
    introduction = models.TextField(blank=True)
    research_note = models.TextField(blank=True)
    is_visible = models.BooleanField(
        default=True,
        help_text="Show this game in the library and allow players to open its pages.",
    )

    def __str__(self):
        return self.name


class Location(models.Model):
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="locations")
    slug = models.SlugField()
    name = models.CharField(max_length=160)
    region = models.CharField(max_length=160)
    terrain = models.TextField()
    resources = models.TextField()
    build_considerations = models.TextField()
    evidence = models.TextField(blank=True)
    map_label = models.CharField(max_length=240, blank=True)
    map_source = models.CharField(max_length=240, blank=True)
    photo_caption = models.CharField(max_length=240, blank=True)
    photo_credit = models.CharField(max_length=240, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("game", "slug"), name="atlas_location_game_slug")]

    def __str__(self):
        return self.name
