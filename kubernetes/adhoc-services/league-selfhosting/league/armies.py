from collections import Counter
import re

ICONS = {
    "Stormcast Eternals": "⚡", "Skaven": "🐀", "Gloomspite Gitz": "🌙",
    "Sylvaneth": "🌿", "Soulblight Gravelords": "🦇", "Seraphon": "🦎",
    "Nighthaunt": "👻", "Ironjawz": "🪓", "Kruleboyz": "🐊", "Ossiarch Bonereapers": "💀",
    "Cities of Sigmar": "🏰", "Daughters of Khaine": "🗡️", "Idoneth Deepkin": "🌊",
    "Lumineth Realm-lords": "☀️", "Kharadron Overlords": "⚙️", "Khazalite Holds": "🔥", "Helsmiths of Hashut": "🐂",
    "Slaves to Darkness": "⛓️", "Blades of Khorne": "🩸", "Maggotkin of Nurgle": "🪰",
    "Disciples of Tzeentch": "👁️", "Hedonites of Slaanesh": "🐍",
    "Flesh-eater Courts": "🧟", "Ogor Mawtribes": "🍖", "Sons of Behemat": "🦶",
}


def units(text):
    for line in text.splitlines():
        name = " ".join(line.split())
        name = re.sub(r"^\d+\s*[x×]\s*", "", name, flags=re.I)
        name = re.sub(r"\s*\(\d+\s*(?:pts?|puntos)?\)$", "", name, flags=re.I)
        if name:
            yield name


def unit_stats(matches):
    stats = {}
    for match in matches:
        for army, result in [(match.army, match.result),
                             (match.rival_army, {"W": "L", "L": "W", "D": "D"}[match.result])]:
            seen = set()
            for name in units(army):
                key = name.casefold()
                row = stats.setdefault(key, Counter())
                row["copies"] += 1
                if key not in seen:
                    row.setdefault("name", name)
                    row["played"] += 1
                    row[result] += 1
                    seen.add(key)
    return [{"name": row["name"], "played": row["played"], "copies": row["copies"],
             "wins": row["W"], "losses": row["L"], "draws": row["D"],
             "rate": round(100 * row["W"] / row["played"])} for row in stats.values()]


FACTIONS = [("", "Selecciona facción")] + [
    (name, f"{icon} {name}") for name, icon in sorted(ICONS.items())
]
