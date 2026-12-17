from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .catalog import media, site_detail, visible_games, visible_profile
from .forms import NoteForm, PlannerForm, RateForm
from .planning import default_state, entries, is_eligible, layout_for, recommend, sections


def profile_for(game):
    profile = visible_profile(game)
    if profile is None:
        raise Http404("Game not in the atlas")
    return profile


def read_state(request, profile):
    return request.session.get("atlas:" + profile["slug"], default_state(profile))


def save_state(request, profile, state):
    request.session["atlas:" + profile["slug"]] = state


def game_page(request, profile, page, template, **context):
    slug = profile["slug"]
    tabs = [
        ("locations", "Locations"), ("compare", "Compare"), ("planner", "Planner"),
        ("layouts", "Layouts"), ("checklist", "Checklist"),
    ]
    if slug == "palworld":
        tabs.append(("routes", "Resource routes"))
    if slug == "satisfactory":
        tabs.append(("calculator", "Rate calculator"))
    return render(request, f"atlas/{template}.html", {
        "profile": profile, "game": profile["game"], "page": page,
        "tabs": [{"label": label, "url": reverse("atlas:" + tab, args=[slug]), "active": tab == page}
                 for tab, label in tabs],
        **context,
    })


@require_GET
def home(request):
    query = request.GET.get("q", "").strip()[:100]
    library = list(visible_games())
    games = [
        {**game, "cover_url": media(f"site-{game['cover']}.webp")}
        for game in library
        if query.casefold() in f"{game['name']} {game['subtitle']}".casefold()
    ]
    return render(request, "atlas/home.html", {
        "games": games, "query": query, "total_games": len(library),
        "hero_url": media("atlas-hero.webp"),
    })


@require_GET
def game_entry(request, game):
    profile_for(game)
    return redirect("atlas:locations", game=game)


@require_GET
def locations(request, game):
    profile = profile_for(game)
    state = read_state(request, profile)
    query = request.GET.get("q", "").strip()[:100]
    sites = []
    for site in profile["sites"]:
        terms = f"{site['name']} {site['region']} {site['resources']} {site['terrain']}"
        if query.casefold() in terms.casefold():
            sites.append({**site_detail(site), "locked": not is_eligible(site, state)})
    return game_page(request, profile, "locations", "locations", sites=sites, query=query)


@require_http_methods(["GET", "POST"])
def location(request, game, site_id):
    profile = profile_for(game)
    site = profile["by_id"].get(site_id)
    if site is None:
        raise Http404("Location not in this game")
    state = read_state(request, profile)
    form = NoteForm(request.POST if request.method == "POST" else None, initial={
        "note": state["notes"].get(site_id, ""),
    })
    if request.method == "POST" and form.is_valid():
        state["notes"][site_id] = form.cleaned_data["note"]
        save_state(request, profile, state)
        messages.success(request, "Waypoint saved.")
        return redirect("atlas:location", game, site_id)
    fits = [{"name": role["name"], "value": site["fit"][key]} for key, role in profile["roles"].items()]
    return game_page(request, profile, "locations", "location", site=site_detail(site),
                     locked=not is_eligible(site, state), fits=fits, form=form)


@require_GET
def compare(request, game):
    profile = profile_for(game)
    state = read_state(request, profile)
    candidates = list(dict.fromkeys(request.GET.getlist("site")))
    selected = [key for key in candidates if key in profile["by_id"]][:3]
    if not candidates and "submitted" not in request.GET:
        selected = profile.get("compare", list(profile["by_id"])[:3])
    sites = [site_detail(profile["by_id"][key]) for key in selected]
    columns = [{"id": site["id"], "name": site["name"], "selected": site["id"] in selected} for site in profile["sites"]]
    rows = [
        ("Region", [site["region"] for site in sites]),
        ("Coordinates or landmark", [(site["reference"] or {}).get("label") or site.get("waypoint") or site["region"] for site in sites]),
        ("Your waypoint", [state["notes"].get(site["id"], "—") for site in sites]),
        ("Evidence", [site.get("evidence") or "Named scouting area" for site in sites]),
        ("Terrain", [site["terrain"] for site in sites]),
        ("Resources and availability", [site["resources"] for site in sites]),
        ("Build considerations", [site["caveat"] for site in sites]),
    ]
    rows.extend((role["name"] + " · estimated fit", [f"{site['fit'][key]}/5" for site in sites])
                for key, role in profile["roles"].items())
    return game_page(request, profile, "compare", "compare", sites=sites, rows=rows, columns=columns)


@require_http_methods(["GET", "POST"])
def planner(request, game):
    profile = profile_for(game)
    state = read_state(request, profile)
    form = PlannerForm(profile, state, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        save_state(request, profile, form.updated_state())
        messages.success(request, "Plan saved.")
        return redirect("atlas:planner", game)
    result = recommend(profile, state)
    rows = entries(profile, state, result)
    for row in rows:
        row["site"] = site_detail(row["site"])
    coverage = [
        {"name": label, "value": result["coverage"][key], "weight": state["weights"][key]}
        for key, label in profile["priorities"].items()
    ] if result else []
    return game_page(request, profile, "planner", "planner", form=form, entries=rows,
                     result=result, coverage=coverage, presets=profile.get("presets", {}))


@require_GET
def layouts(request, game, slot=None):
    profile = profile_for(game)
    state = read_state(request, profile)
    rows = entries(profile, state, recommend(profile, state))
    if slot is None:
        return game_page(request, profile, "layouts", "layouts", entries=rows)
    if slot not in range(1, 4) or not rows:
        raise Http404("Layout unavailable")
    row = rows[slot - 1]
    layout = layout_for(profile, row["site"], row["role"])
    citations = [profile["sources"][key] for key in layout.get("links", [])]
    return game_page(request, profile, "layouts", "layout", entry=row, layout=layout,
                     entries=rows, layout_citations=citations)


@require_http_methods(["GET", "POST"])
def checklist(request, game):
    profile = profile_for(game)
    state = read_state(request, profile)
    groups = sections(profile, state, recommend(profile, state))
    tasks = [task for group in groups for task in group["tasks"]]
    if request.method == "POST":
        checked = set(request.POST.getlist("done"))
        for task in tasks:
            key = task["id"]
            if key in checked:
                state["checks"][key] = True
            else:
                state["checks"].pop(key, None)
        save_state(request, profile, state)
        messages.success(request, "Checklist progress saved.")
        return redirect("atlas:checklist", game)
    return game_page(request, profile, "checklist", "checklist", groups=groups,
                     completed=sum(task["checked"] for task in tasks), total=len(tasks))


@require_GET
def export(request, game):
    profile = profile_for(game)
    state = read_state(request, profile)
    result = recommend(profile, state)
    if not result:
        raise Http404("Build a plan before exporting")
    lines = [f"Base Builder Atlas · {profile['game']['name']}", ""]
    for row in entries(profile, state, result):
        site = row["site"]
        layout = layout_for(profile, site, row["role"])
        lines.append(f"{row['label']} · {site['name']} · {row['role_name']}")
        if site["reference"]:
            lines.append(site["reference"]["label"])
        if note := state["notes"].get(site["id"]):
            lines.append(f"Your waypoint: {note}")
        lines.append(layout["placement"])
        for zone in layout["zones"]:
            facilities = [item["name"] + (f" ({item['qty']})" if item.get("qty") else "") for item in zone["items"]]
            lines.append(f"  {zone['name']}: {', '.join(facilities)}")
            if zone.get("upgrades"):
                lines.append("    Upgrades: " + ", ".join(item["name"] for item in zone["upgrades"]))
        if layout.get("siteFacilities"):
            lines.append("  Site facilities: " + ", ".join(item["name"] for item in layout["siteFacilities"]))
        lines.append("")
    for group in sections(profile, state, result):
        lines.append(group["title"])
        lines.extend(f" [{'x' if task['checked'] else ' '}] {task['text']}" for task in group["tasks"])
        lines.append("")
    response = HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
    if request.GET.get("download") == "1":
        response["Content-Disposition"] = f'attachment; filename="{game}-base-plan.txt"'
    return response


@require_GET
def routes(request, game):
    profile = profile_for(game)
    if game != "palworld":
        raise Http404()
    routes_data = [
        {**route, "name": profile["priorities"][route["key"]],
         "citations": [profile["sources"][key] for key in route["links"]]}
        for route in profile["routeNotes"]
    ]
    return game_page(request, profile, "routes", "routes", routes=routes_data)


@require_GET
def calculator(request, game):
    profile = profile_for(game)
    if game != "satisfactory":
        raise Http404()
    form = RateForm(request.GET or None)
    result = form.calculate() if form.is_valid() else None
    return game_page(request, profile, "calculator", "calculator", form=form, result=result)
