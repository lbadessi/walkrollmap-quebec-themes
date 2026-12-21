"""Baseline (L0): map the platform's drop-down menu values to the 8 themes of
Ferster et al. (2025) and to the 3 PhD flags.

Each rule gives:
  theme  : one of the 8 Ferster themes (single label, like the paper) or None
  flags  : subset of {aide_mobilite, entretien_hiver, conflit_usagers_vulnerables}
  conf   : "sure" when the menu value names the problem directly,
           "guess" when the link to an intervention is plausible but debatable
  why    : the reason, so every choice is documented

Theme codes (French, reused in the codebook):
  vitesse_volume_auto      Volume and speed of cars
  traversees               Issues at crossings
  navigation_connectivite  Navigation / connectivity
  autres_usagers           Other users
  confort_personnel        Personal comfort
  securite_personnelle     Personal safety
  qualite_trottoirs        Sidewalk and path quality
  meteo                    Weather related

Menu values are matched AFTER normalisation (see step2_clean.normalise_label).
"""
from __future__ import annotations

THEMES = [
    "vitesse_volume_auto", "traversees", "navigation_connectivite", "autres_usagers",
    "confort_personnel", "securite_personnelle", "qualite_trottoirs", "meteo",
]
FLAGS = ["aide_mobilite", "entretien_hiver", "conflit_usagers_vulnerables"]

AM, EH, CU = "aide_mobilite", "entretien_hiver", "conflit_usagers_vulnerables"


def R(theme, flags=(), conf="sure", why=""):
    return {"theme": theme, "flags": list(flags), "conf": conf, "why": why}


# key: (report_type, menu_type, menu_subtype)   menu_subtype is "" when absent
RULES: dict[tuple[str, str, str], dict] = {
    # ---------------- hazard / crossing issue ----------------
    ("hazard", "crossing issue", "conflict with vehicles turning left"): R("traversees", why="Signal phase separation (paper's crossing interventions)."),
    ("hazard", "crossing issue", "conflict with vehicles turning right"): R("traversees", why="Signal phase separation."),
    ("hazard", "crossing issue", "conflict with vehicles turning right on red"): R("traversees", why="Signal phase / right-on-red ban."),
    ("hazard", "crossing issue", "crosswalk markings no longer visible"): R("traversees", [EH], why="Crosswalk; faded paint is a maintenance issue."),
    ("hazard", "crossing issue", "crosswalk needed"): R("traversees", why="Crosswalks."),
    ("hazard", "crossing issue", "drivers don't stop or yield to pedestrians"): R("traversees", why="Behaviour at the crossing; crossing interventions."),
    ("hazard", "crossing issue", "poor visibility of pedestrians"): R("traversees", why="Sight lines at crossings."),
    ("hazard", "crossing issue", "signal - button difficult to access"): R("traversees", why="Signal. aide_mobilite flag removed 2026-12-17: none of the 4 Quebec texts mentions a mobility aid; they are about button placement."),
    ("hazard", "crossing issue", "signal - needs an audible"): R("traversees", [AM], why="Signal; audible signals serve people with visual impairment."),
    ("hazard", "crossing issue", "signal - pedestrian interval too short"): R("traversees", why="Longer crossing time."),
    ("hazard", "crossing issue", "signal - wait time to cross too long"): R("traversees", why="Signal timing."),
    ("hazard", "crossing issue", "other"): R("traversees", conf="guess", why="Subtype 'other' but the type already says crossing (type-level fallback)."),
    # ---------------- hazard / safety-comfort concern ----------------
    ("hazard", "safety/comfort concern", "other users - bicycle"): R("autres_usagers", [CU], why="Mode separation; pedestrian vs cyclist."),
    ("hazard", "safety/comfort concern", "other users - e-scooters"): R("autres_usagers", [CU], why="Pedestrian vs e-scooter."),
    ("hazard", "safety/comfort concern", "other users - mobility scooters/electric wheelchairs"): R("autres_usagers", [CU], conf="guess", why="Conflict with mobility-scooter users; aide_mobilite not set because the reporter is not necessarily the aid user."),
    ("hazard", "safety/comfort concern", "other users - dogs"): R("autres_usagers", why="Dog-park fencing (paper example). Not a vulnerable road user, so no conflict flag."),
    ("hazard", "safety/comfort concern", "personal safety - gathering of unknown people"): R("securite_personnelle"),
    ("hazard", "safety/comfort concern", "personal safety - harassment or unwanted attention"): R("securite_personnelle"),
    ("hazard", "safety/comfort concern", "personal safety - inadequate lighting"): R("securite_personnelle", why="Lighting."),
    ("hazard", "safety/comfort concern", "personal safety - isolated"): R("securite_personnelle", why="Foot traffic."),
    ("hazard", "safety/comfort concern", "vehicles - number makes uncomfortable"): R("vitesse_volume_auto"),
    ("hazard", "safety/comfort concern", "vehicles - speed makes uncomfortable"): R("vitesse_volume_auto"),
    ("hazard", "safety/comfort concern", "other"): R(None, why="Type covers several themes; left unmapped."),
    # ---------------- hazard / sidewalk infrastructure issue ----------------
    ("hazard", "sidewalk infrastructure issue", "missing curb cut"): R("qualite_trottoirs", [AM], why="Curb cuts matter most for wheelchairs, walkers, strollers."),
    ("hazard", "sidewalk infrastructure issue", "uncomfortable surface (for wheelchairs, etc.)"): R("qualite_trottoirs", [EH], why="'service' is a typo of 'surface' (the 5 Quebec texts describe cracks, holes, broken sidewalks). None mentions a mobility aid, so aide_mobilite was replaced by entretien_hiver on 2026-12-17."),
    ("hazard", "sidewalk infrastructure issue", "obstruction - uneven sidewalk (eg. roots, holes, cracks)"): R("qualite_trottoirs", [EH], why="Surface; cracked or lifted surface = maintenance."),
    ("hazard", "sidewalk infrastructure issue", "obstruction - inadequate or lack of safe detour for pedestrians"): R("qualite_trottoirs", [EH], conf="guess", why="Detour usually around works; codebook puts works under entretien."),
    ("hazard", "sidewalk infrastructure issue", "obstruction - vegetation that narrows pathway"): R("qualite_trottoirs", conf="guess", why="Clear obstructions. Vegetation trimming is maintenance but not in the entretien_hiver definition; flag not set (open question)."),
    ("hazard", "sidewalk infrastructure issue", "too narrow"): R("qualite_trottoirs"),
    ("hazard", "sidewalk infrastructure issue", "slope issues (eg. driveways)"): R("qualite_trottoirs"),
    ("hazard", "sidewalk infrastructure issue", "other"): R("qualite_trottoirs", conf="guess", why="Subtype 'other' but type says sidewalk (type-level fallback)."),
    **{("hazard", "sidewalk infrastructure issue", f"obstruction - {o}"): R("qualite_trottoirs", why="Clear obstructions.")
       for o in ["bike rack (including bikeshare)", "bollard", "bus shelter", "garbage or recycling bins", "mailbox",
                 "parked e-scooters/bicycles", "parked vehicles or delivery vans", "pole (hydro, telephone)", "sign blocking path"]},
    # ---------------- hazard / weather ----------------
    # Codebook 1.1 (2026-12-20): snow and ice are meteo only; entretien_hiver = repairs and works.
    ("hazard", "weather related or seasonal", "snow"): R("meteo", why="Snow clearing. entretien_hiver removed 2026-12-20 (codebook 1.1)."),
    ("hazard", "weather related or seasonal", "ice"): R("meteo", why="Ice clearing. entretien_hiver removed 2026-12-20 (codebook 1.1)."),
    ("hazard", "weather related or seasonal", "leaves"): R("meteo", conf="guess", why="Leaves are in the paper's weather theme. Street cleaning, not a repair: entretien_hiver removed 2026-12-20 (codebook 1.1)."),
    ("hazard", "weather related or seasonal", "puddles, flooding, splash zone"): R("meteo", why="Flooding (drainage); not snow/ice, so no entretien flag."),
    ("hazard", "weather related or seasonal", "other"): R("meteo", conf="guess", why="Type-level fallback."),
    # ---------------- amenity (requests for something missing) ----------------
    ("amenity", "access to transit stop", ""): R("navigation_connectivite", why="Connecting paths."),
    ("amenity", "transit", ""): R("navigation_connectivite", conf="guess"),
    ("amenity", "connections (e.g. cut-through needed)", ""): R("navigation_connectivite", why="Connecting paths."),
    ("amenity", "wayfinding signs", ""): R("navigation_connectivite", why="Signs."),
    ("amenity", "benches", ""): R("confort_personnel"),
    ("amenity", "shade in summer", ""): R("confort_personnel"),
    ("amenity", "washroom", ""): R("confort_personnel"),
    ("amenity", "water fountain", ""): R("confort_personnel"),
    ("amenity", "lighting or additional lighting", ""): R("securite_personnelle", why="Lighting."),
    ("amenity", "marked crosswalk", ""): R("traversees"),
    ("amenity", "traffic or pedestrian signal", ""): R("traversees"),
    ("amenity", "stop sign", ""): R("vitesse_volume_auto", conf="guess", why="A stop sign controls cars, not the crossing itself; it works as traffic calming (paper: cars theme). Quebec texts (n=28): 14 mention speed/traffic, 13 crossing, 5 both. Changed from traversees on 2026-12-17 (Salmane)."),
    ("amenity", "audible", ""): R("traversees", [AM], why="Audible signal: visual impairment."),
    ("amenity", "curb cut", ""): R("qualite_trottoirs", [AM]),
    ("amenity", "sidewalk", ""): R("qualite_trottoirs", why="Build sidewalks."),
    ("amenity", "other", ""): R(None),
    # ---------------- incident ----------------
    **{("incident", t, f"vehicle turning {w}"): R("traversees", why="Turning vehicles at intersections: signal phase separation.")
       for t in ["hit by", "near miss"] for w in ["left", "right", "right on red"]},
    **{("incident", t, "vehicle turning head-on"): R("traversees", conf="guess", why="'Head-on' = vehicle coming straight at the pedestrian (Laberee et al. 2023 list 'heading straight' among vehicle directions). Quebec texts (n=121): 83 mention crossing, typically red lights or stop signs run while the pedestrian crosses.")
       for t in ["hit by", "near miss"]},
    **{("incident", t, "vehicle from behind"): R("vitesse_volume_auto", conf="guess", why="No crossing implied; closest is traffic calming / road space. Quebec texts (n=20) are mixed: passing too close, reversing in parking lots, 8 mention a bike (cyclist viewpoint, see point_de_vue).")
       for t in ["hit by", "near miss"]},
    **{("incident", t, "cyclist"): R("autres_usagers", [CU], why="Pedestrian vs cyclist.") for t in ["hit by", "near miss"]},
    **{("incident", t, "animal"): R("autres_usagers", conf="guess") for t in ["hit by", "near miss"]},
    **{("incident", t, "other"): R(None) for t in ["hit by", "near miss"]},
    ("incident", "fall", "tripped"): R("qualite_trottoirs", [EH], conf="guess", why="Tripping usually on a damaged surface."),
    ("incident", "fall", "slipped"): R("meteo", why="entretien_hiver removed 2026-12-20 (codebook 1.1: ice is meteo only). All 3 Quebec texts describe ice (icy sidewalk, frozen car-wash water, unde-iced street)."),
    ("incident", "fall", "other"): R(None),
}


def map_menu(report_type: str, menu_type: str, menu_subtype: str) -> dict:
    """Return the rule for one report, or an 'unmapped' rule if none exists."""
    return RULES.get((report_type, menu_type, menu_subtype or ""),
                     {"theme": None, "flags": [], "conf": "no rule", "why": "No rule for this menu value."})
