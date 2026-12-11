r"""Compares how far red spreads under two recorded episodes (made by record_episode.py).

    python scripts\compare_episodes.py gui\episodes\sleep-seed1234.json gui\episodes\rules-seed1234.json

Prints the number of hosts holding a red session every 50 steps, the average over the episode,
and the average per subnet. Any Python works; no CybORG needed.
"""

import json
import sys
from collections import Counter


def load(path):
    data = json.load(open(path, encoding="utf-8"))
    sub = {h["name"]: h["subnet"] for h in data["hosts"]}
    return data, sub


def main(a, b):
    (da, sa), (db, _) = load(a), load(b)
    if not (da.get("state_available") and db.get("state_available")):
        sys.exit("One file has no red positions (state_available is false). Paste the recorder output.")
    na, nb = f"{da['policy']} seed {da['seed']}", f"{db['policy']} seed {db['seed']}"
    print(f"Hosts holding a red session      {na:>18}  {nb:>18}")
    for t in list(range(0, len(da["frames"]), 50)) + [len(da["frames"]) - 1]:
        print(f"  step {t:>3}                        {len(da['frames'][t]['red']):>18}  {len(db['frames'][t]['red']):>18}")
    avg = lambda d: sum(len(f["red"]) for f in d["frames"]) / len(d["frames"])
    print(f"  average over the episode         {avg(da):>18.1f}  {avg(db):>18.1f}")
    print(f"  team total                       {da['team_total']:>18.0f}  {db['team_total']:>18.0f}")
    print("\nAverage red-held hosts per subnet:")
    per = lambda d: Counter(sa.get(h, "?") for f in d["frames"] for h in f["red"])
    pa, pb = per(da), per(db)
    for s in sorted(set(pa) | set(pb)):
        print(f"  {s:<32} {pa[s] / len(da['frames']):>18.1f}  {pb[s] / len(db['frames']):>18.1f}")
    acted = Counter((b["agent"], sa.get(b["target"], "?")) for f in db["frames"] for b in f["blue"] if b["target"])
    print(f"\nWhere each defender acted in {nb} (agent, subnet: actions):")
    for (agent, s), n in sorted(acted.items()):
        print(f"  {agent}, {s}: {n}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
