from dataclasses import dataclass


@dataclass
class Standing:
    player: str
    faction: str = ""
    wins: int = 0
    draws: int = 0
    losses: int = 0
    score: int = 0
    tactics: int = 0

    @property
    def points(self):
        return 3 * self.wins + self.draws


def standings(players, matches):
    rows = {}
    for player in players:
        profile = getattr(player, "profile", None)
        rows[player.pk] = Standing(player.username, profile.faction if profile else "")
    for match in matches:
        if not match.confirmed:
            continue
        first = rows[match.reporter_id]
        second = rows[match.opponent_id]
        first.score += match.score
        first.tactics += match.tactics
        second.score += match.rival_score
        second.tactics += match.rival_tactics
        if match.result == "D":
            first.draws += 1
            second.draws += 1
        else:
            winner, loser = (first, second) if match.result == "W" else (second, first)
            winner.wins += 1
            loser.losses += 1
    return sorted(rows.values(), key=lambda row: (-row.points, row.player.casefold()))
