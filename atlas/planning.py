from itertools import product


def is_eligible(site, state):
    return not site.get("gate") or state.get(site["gate"], False)


def default_state(profile):
    return {
        "weights": profile["weights"].copy(),
        "roles": list(profile["defaults"]),
        "pins": ["", "", ""],
        "mode": "pve",
        "sunreach": False,
        "worldtree": False,
        "checks": {},
        "notes": {},
    }


def recommend(profile, state):
    is_palworld = profile["slug"] == "palworld"
    pool = [site for site in profile["sites"] if is_eligible(site, state)]
    minimum_fit = 3 if is_palworld else 0
    choices = [
        [site for site in pool if site["id"] == pin] if pin else
        [site for site in pool if site["id"] not in state["pins"] and site["fit"].get(role, 0) >= minimum_fit]
        for role, pin in zip(state["roles"], state["pins"])
    ]
    weights = state["weights"]
    pvp_access = {"footpaw": 2, "hiddenlake": 5, "southhaven": 1, "volcano": 2}

    def support(site, resource):
        if profile["slug"] == "ark" and state["mode"] == "pvp" and resource == "access":
            return pvp_access[site["id"]]
        return site["support"].get(resource, 0)

    best = None
    for trio in product(*choices):
        if len({site["id"] for site in trio}) != len(trio):
            continue
        role_fit = sum(site["fit"][role] for site, role in zip(trio, state["roles"]))
        coverage = {
            key: max(support(site, key) for site in trio)
            for key in weights
        }
        if profile.get("alternatives"):
            resource_fit = sum(
                weight * support(site, key)
                for site in trio for key, weight in weights.items()
            )
        else:
            resource_fit = sum(weights[key] * value for key, value in coverage.items())
        total = 20 * role_fit + 6 * resource_fit
        if best is None or total > best["total"]:
            best = {"trio": trio, "total": total, "coverage": coverage, "role_fit": role_fit}
    return best


def entries(profile, state, plan):
    if not plan:
        return []
    label = "Option" if profile.get("alternatives") else "Base"
    return [{
        "slot": index, "label": f"{label} {index}", "site": site,
        "role": role, "role_name": profile["roles"][role]["name"],
        "role_fit": site["fit"][role], "pinned": bool(state["pins"][index - 1]),
    } for index, (site, role) in enumerate(zip(plan["trio"], state["roles"]), start=1)]


def layout_for(profile, site, role):
    if profile["slug"] == "palworld":
        return profile["layouts"][site["id"]][role]
    job = profile["roles"][role]
    first, second, third = job["zones"]
    arrival, shelter = profile["common"]
    return {
        "placement": site.get("placement") or site["caveat"],
        "flow": job["setup"],
        "zones": [first, second, arrival, third, shelter],
    }


def sections(profile, state, plan):
    if not plan:
        return []
    setups = []
    palworld = profile["slug"] == "palworld"
    if palworld:
        setups.append(("setup", "Unlock and supply the network", [
            "Confirm guild level and world settings allow three Palboxes. By default, the third slot opens at base level 15.",
            "Place a Palbox (8 Wood, 3 Stone, 1 Paldium Fragment). Add a workbench, chest, Feed Box, beds and a Hot Spring.",
            "Complete Palbox upgrade missions. Base level 8 opens slot two by default. Build toward level 15 with the required facilities.",
            "Place a Guild Chest at each site when affordable. Keep local drop-off chests beside workstations.",
        ]))
    selected = entries(profile, state, plan)
    if palworld:
        selected.sort(key=lambda row: (row["role"] != "production", row["role"] == "mining"))
    for row in selected:
        site = row["site"]
        role = row["role"]
        role_data = profile["roles"][role]
        if palworld:
            tasks = [
                site["build"],
                "Place a Palbox, beds, Feed Box, basic storage and a Hot Spring. Test worker access to every station.",
                *role_data["tasks"],
            ]
            if site.get("oil"):
                tasks.append("Budget 125 Pal Metal Ingots and 25 Circuit Boards per Crude Oil Extractor. Start with one and check the power under load.")
            if site["id"] == "farcry":
                tasks.append("Stockpile 100 Soralite for the Lv. 72 Soralite Quarry.")
        else:
            zones = layout_for(profile, site, role)["zones"]
            tasks = [
                f"Scout {site['name']}. {site['caveat']}",
                role_data["setup"],
                *[f"Set up {zone['name'].lower()} with {', '.join(item['name'] for item in zone['items'])}." for zone in zones],
                f"Walk the route from {profile['common'][0]['name'].lower()} through each work area and test your bottleneck.",
            ]
        setups.append((f"{site['id']}-{role}", f"{row['label']} · {site['name']}", tasks))

    result = [{
        "title": title,
        "tasks": [{"id": f"{key}:{i}", "text": task} for i, task in enumerate(tasks)],
    } for key, title, tasks in setups]
    if palworld:
        paloxite = (
            "Run Remnant Riverside with a Plasma Multicutter and Holy Water or a compatible mutation passive."
            if state["worldtree"] else
            "Unlock the World Tree in the story. Stage a Plasma Multicutter and stock Soralite for Paloxite Ingots."
        )
        tasks = [
            ("paloxite", paloxite),
            ("chromite", "Run Shield Dragon Tunnel with a Metal Detector or active Smokie. Mark safe exits around Alpha Silvegis."),
            ("coralum", "Gather starter Coralum from Feybreak Rank 2 salvage or Whalaska drops. Smelt it with coal and consider a Large Fishing Pond with Deluxe Bait."),
        ]
        tasks.sort(key=lambda task: state["weights"][task[0]], reverse=True)
        tasks.append(("synth", "After collecting 50 Paloxite Ingots and 10 Ancient Civilization Cores, consider the Lv. 78 Ancient Material Synthesizer."))
        result.append({"title": "Bootstrap rare materials", "tasks": [
            {"id": f"field:{key}{'-route' if key == 'paloxite' and state['worldtree'] else ''}", "text": task}
            for key, task in tasks
        ]})
    for section in result:
        for task in section["tasks"]:
            task["checked"] = state["checks"].get(task["id"], False)
    return result
