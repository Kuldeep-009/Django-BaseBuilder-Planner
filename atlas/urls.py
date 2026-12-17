from django.urls import path
from . import views
from . import seo

app_name = "atlas"
urlpatterns = [
    path("robots.txt", seo.robots, name="robots"),
    path("sitemap.xml", seo.sitemap, name="sitemap"),
    path("", views.home, name="home"),
    path("games/<slug:game>/", views.game_entry, name="game"),
    path("games/<slug:game>/locations/", views.locations, name="locations"),
    path("games/<slug:game>/locations/<slug:site_id>/", views.location, name="location"),
    path("games/<slug:game>/compare/", views.compare, name="compare"),
    path("games/<slug:game>/planner/", views.planner, name="planner"),
    path("games/<slug:game>/layouts/", views.layouts, name="layouts"),
    path("games/<slug:game>/layouts/<int:slot>/", views.layouts, name="layout"),
    path("games/<slug:game>/checklist/", views.checklist, name="checklist"),
    path("games/<slug:game>/plan.txt", views.export, name="export"),
    path("games/<slug:game>/resource-routes/", views.routes, name="routes"),
    path("games/<slug:game>/rate-calculator/", views.calculator, name="calculator"),
]
