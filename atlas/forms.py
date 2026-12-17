from django import forms


class PlannerForm(forms.Form):
    def __init__(self, profile, state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile
        self.state = state
        self.priority_fields = []
        self.slot_fields = []
        self.setting_fields = []
        if profile["slug"] == "palworld":
            self.fields["sunreach"] = forms.BooleanField(label="Sunreach placement unlocked", initial=state["sunreach"], required=False)
            self.fields["worldtree"] = forms.BooleanField(label="World Tree story unlocked", initial=state["worldtree"], required=False)
            self.setting_fields = [self["sunreach"], self["worldtree"]]
        if profile["slug"] == "ark":
            self.fields["mode"] = forms.ChoiceField(label="Server mode", choices=[("pve", "PvE"), ("pvp", "PvP")], initial=state["mode"])
            self.setting_fields = [self["mode"]]

        for key, name in profile["priorities"].items():
            field = f"weight_{key}"
            self.fields[field] = forms.IntegerField(
                label=name, min_value=0, max_value=5, initial=state["weights"][key],
                widget=forms.NumberInput(attrs={"data-priority": key}),
            )
            self.priority_fields.append(self[field])

        roles = [(key, role["name"]) for key, role in profile["roles"].items()]
        sites = [("", "Auto-select"), *[(site["id"], site["name"]) for site in profile["sites"]]]
        for i, (role, pin) in enumerate(zip(state["roles"], state["pins"])):
            role_field, pin_field = f"role_{i}", f"pin_{i}"
            self.fields[role_field] = forms.ChoiceField(label="Purpose", choices=roles, initial=role)
            self.fields[pin_field] = forms.ChoiceField(label="Location", choices=sites, initial=pin, required=False)
            self.slot_fields.append((self[role_field], self[pin_field]))

    def clean(self):
        cleaned = super().clean()
        used = set()
        for index in range(3):
            field = f"pin_{index}"
            pin = cleaned.get(field)
            if not pin:
                continue
            gate = self.profile["by_id"][pin].get("gate")
            if pin in used:
                self.add_error(field, "Choose a different location for each slot.")
            elif gate and not cleaned.get(gate):
                self.add_error(field, "Enable this location’s access setting first.")
            used.add(pin)
        return cleaned

    def updated_state(self):
        values = self.cleaned_data
        return {
            **self.state,
            "weights": {key: values[f"weight_{key}"] for key in self.profile["priorities"]},
            "roles": [values[f"role_{i}"] for i in range(3)],
            "pins": [values[f"pin_{i}"] for i in range(3)],
            **{key: values[key] for key in ("worldtree", "sunreach", "mode") if key in values},
        }


class NoteForm(forms.Form):
    note = forms.CharField(
        label="Your waypoint or scouting note", max_length=100, required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g. West edge, beyond the ridge"}),
    )


class RateForm(forms.Form):
    machine = forms.ChoiceField(label="Extractor", choices=[
        ("1", "Miner Mk.1"), ("2", "Miner Mk.2"), ("3", "Miner Mk.3"), ("oil", "Oil Extractor"),
    ])
    purity = forms.ChoiceField(choices=[("0.5", "Impure"), ("1", "Normal"), ("2", "Pure")], initial="1")
    clock = forms.FloatField(label="Clock speed (%)", min_value=1, max_value=250, initial=100)
    capacity = forms.FloatField(label="Belt or pipe capacity per minute", min_value=0, max_value=1200, initial=60)

    def calculate(self):
        values = self.cleaned_data
        oil = values["machine"] == "oil"
        speed, power = {"1": (60, 5), "2": (120, 15), "3": (240, 45), "oil": (120, 40)}[values["machine"]]
        clock = values["clock"] / 100
        rate = speed * float(values["purity"]) * clock
        return {
            "raw": rate, "delivered": min(rate, values["capacity"]),
            "power": power * clock ** 1.321928, "limited": rate > values["capacity"],
            "units": "m³/min" if oil else "items/min",
        }
