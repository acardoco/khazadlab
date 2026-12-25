from collections import Counter, defaultdict


def summarize(games):
    count = len(games)
    results = Counter(game["result"] for game in games)
    score = sum(game["score"] for game in games)
    return {
        "count": count, "wins": results["W"], "draws": results["D"],
        "losses": results["L"], "score": score,
        "points": 3 * results["W"] + results["D"],
        "tactics": sum(game["tactics"] for game in games),
        "average": round(score / count, 1) if count else 0,
        "rate": round(100 * results["W"] / count) if count else 0,
    }


def comparisons(games, group, metric):
    groups = defaultdict(list)
    for game in games:
        groups[game[group]].append(game)
    rows = []
    for label, matches in groups.items():
        stats = summarize(matches)
        rows.append(dict(stats, label=label, value=stats[metric]))
    rows.sort(key=lambda row: (-row["value"], -row["count"], row["label"].casefold()))
    maximum = 100 if metric == "rate" else max([1] + [row["value"] for row in rows])
    for row in rows:
        row["width"] = round(100 * row["value"] / maximum)
    return rows


def radar_axes(player_games, selected):
    summaries = {name: summarize(games) for name, games in player_games.items() if games}
    if not summaries or (selected and selected not in summaries):
        return []
    axes = []
    for key, label in [
        ("rate", "% victorias"), ("average", "PV / partida"), ("tactics", "Tácticas"),
        ("points", "Pts de liga"), ("score", "PV totales"), ("wins", "Victorias"),
    ]:
        values = [stats[key] for stats in summaries.values()]
        mean = round(sum(values) / len(values), 1)
        axes.append({"key": key, "label": label, "mean": mean, "max": max(values),
                     "value": summaries[selected][key] if selected else mean})
    return axes
