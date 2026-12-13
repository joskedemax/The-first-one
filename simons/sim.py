"""SiMons - het Spaanse bergen spel: Monte Carlo simulator.
Usage: python3 sim.py            (runs the standard report)
"""
import random, itertools, sys
from collections import defaultdict

CHARS = ["berggeit", "oma", "kindje", "toerist", "koppeltje", "skier"]
OBJS = ["banaan", "lijm", "klimgerief", "pogostok", "rolschaatsen", "ondersteboven"]

BASE = dict(
    geit_up=1, geit_down=0, geit_uses_gear=False,
    oma_up=-1, oma_down=1,
    skier_up=0, skier_down=1,
    kind_bonus=1, kind_malus=1,
    toerist_min=3, koppel_min=2,
    klim_up=1, klim_down=-1,
    rol_up=-1, rol_down=3,
    banaan_uses=3, banaan_back=2, banaan_self=2,
    lijm_uses=3, lijm_skip=1, lijm_self_bonus=0,   # extra squares when glue is used on yourself uphill
    pogo_jump=1,
    onder_bonus=0,                                 # flat bonus per roll for upside-down
    p1_bulls=2,
    oma_up_cap=None, rol_up_cap=None,              # 'uphill a roll counts as at most N'
    onder_mode='swap', flip_uses=2,                # 'swap' = as written, 'flip' = turn the die over (1<->6, 2<->5, 3<->4)
    toerist_six=0, koppel_six=0,                   # bonus squares on a rolled 6
)

TUNED = dict(BASE, geit_down=-2, oma_up=0, oma_up_cap=4, oma_down=3, klim_down=-1, rol_up=0, rol_up_cap=5,
             rol_down=3, toerist_six=1, koppel_six=1, onder_mode='flip', flip_uses=1, lijm_self_bonus=1)

def play(n, U1, D, U2, R, rng, assign=None):
    L = U1 + D + U2
    V = U1 + D
    def slope(p):
        if p < U1: return 'u'
        if p == U1 or p == V or p == L: return 'f'
        return 'd' if p < V else 'u'
    if assign is None:
        cs = rng.sample(CHARS, n); os_ = rng.sample(OBJS, n)
    else:
        cs, os_ = assign
    P = [dict(c=cs[i], o=os_[i], pos=0, skip=0, done=False, p1=False, pts=0,
              uses=(R['banaan_uses'] if os_[i] == 'banaan' else R['lijm_uses'] if os_[i] == 'lijm' else R['flip_uses'] if os_[i] == 'ondersteboven' else 0),
              rank=None) for i in range(n)]
    order = list(range(n)); rng.shuffle(order)
    for seat, i in enumerate(order): P[i]['seat'] = seat
    traps = {}  # pos -> (kind, owner)
    p1_vals = [2, 1][:R['p1_bulls']] if R['p1_bulls'] <= 2 else [max(1, 2 - i) for i in range(R['p1_bulls'])]
    p2_vals = [max(1, 4 - i) for i in range(n - 1)]
    finished = 0
    rounds = 0
    first_finish = None
    while p2_vals and rounds < 500:
        rounds += 1
        for i in order:
            if not p2_vals: break
            p = P[i]
            if p['done']: continue
            if p['skip'] > 0:
                p['skip'] -= 1; continue
            r = rng.randint(1, 6)
            pos = p['pos']
            others_here = any(q is not p and not q['done'] and q['pos'] == pos for q in P)
            if p['c'] == 'toerist' and others_here and r < R['toerist_min']: continue
            if p['c'] == 'koppeltje' and not others_here and r < R['koppel_min']: continue
            s = slope(pos)
            es = s
            six = (R['toerist_six'] if p['c'] == 'toerist' else R['koppel_six'] if p['c'] == 'koppeltje' else 0) if r == 6 else 0
            if p['o'] == 'ondersteboven' and R['onder_mode'] == 'flip':
                if p['uses'] > 0 and r <= 2:
                    r = 7 - r + (R['kind_bonus'] if p['c'] == 'kindje' else 0); p['uses'] -= 1
            elif p['o'] == 'ondersteboven' and s != 'f':
                es = 'd' if s == 'u' else 'u'
            kind = p['c'] == 'kindje'
            mod = six
            c = p['c']
            if es == 'u':
                cm = R['geit_up'] if c == 'berggeit' else R['oma_up'] if c == 'oma' else R['skier_up'] if c == 'skier' else 0
            elif es == 'd':
                cm = R['geit_down'] if c == 'berggeit' else R['oma_down'] if c == 'oma' else R['skier_down'] if c == 'skier' else 0
            else:
                cm = 0
            cap_r = None
            if c == 'oma' and es == 'u' and R['oma_up_cap']: cap_r = R['oma_up_cap']
            # glue on yourself uphill: cancel character penalty
            if p['o'] == 'lijm' and s == 'u' and p['uses'] > 0 and cap_r and r > cap_r:
                cap_r = None; p['uses'] -= 1
            elif p['o'] == 'lijm' and s == 'u' and p['uses'] > 0 and (cm < 0 or R['lijm_self_bonus'] > 0):
                # keep it simple: use whenever it helps
                if cm < 0: cm = 0
                cm += R['lijm_self_bonus']
                p['uses'] -= 1
            mod += cm
            om = 0
            if p['o'] == 'klimgerief' and not (c == 'berggeit' and not R['geit_uses_gear']):
                om = R['klim_up'] if es == 'u' else R['klim_down'] if es == 'd' else 0
            elif p['o'] == 'rolschaatsen':
                om = R['rol_up'] if es == 'u' else R['rol_down'] if es == 'd' else 0
            elif p['o'] == 'ondersteboven' and s != 'f':
                om = R['onder_bonus']
            if p['o'] == 'rolschaatsen' and es == 'u' and R['rol_up_cap']:
                rc = R['rol_up_cap'] - (R['kind_malus'] if kind else 0)
                cap_r = rc if cap_r is None else min(cap_r, rc)
            if cap_r is not None: r = min(r, cap_r)
            if kind and om > 0: om += R['kind_bonus']
            if kind and om < 0: om -= R['kind_malus']
            mod += om
            behind = any(q is not p and not q['done'] and q['pos'] < pos and pos - q['pos'] <= 8 for q in P)
            if p['o'] == 'banaan' and p['uses'] > 0:
                if s == 'd':
                    mod += R['banaan_self'] + (R['kind_bonus'] if kind else 0); p['uses'] -= 1
                elif s == 'u' and behind and pos not in traps and pos > 0:
                    reserve = 2 if pos < U1 else 0
                    if p['uses'] > reserve:
                        traps[pos] = ('banaan', i); p['uses'] -= 1
            if p['o'] == 'lijm' and p['uses'] > 0 and s == 'd' and behind and pos not in traps:
                traps[pos] = ('lijm', i); p['uses'] -= 1
            move = max(0, r + mod)
            if move == 0: continue
            cap = L  # players walk straight over the first peak
            new = min(pos + move, cap)
            if p['o'] == 'pogostok':
                first = True
                while new < cap and slope(new) != 'f' and any(q is not p and not q['done'] and q['pos'] == new for q in P):
                    new = min(cap, new + R['pogo_jump'] + (R['kind_bonus'] if kind and first else 0)); first = False
            t = traps.get(new)
            if t and t[1] != i:
                if t[0] == 'banaan':
                    if p['o'] == 'klimgerief' and not (c == 'berggeit' and not R['geit_uses_gear']):
                        pass
                    elif p['o'] == 'lijm' and p['uses'] > 0 and slope(new) == 'u':
                        p['uses'] -= 1; del traps[new]
                    else:
                        del traps[new]
                        floor = U1 if p['p1'] else 0
                        new = max(floor, new - R['banaan_back'] - (R['kind_malus'] if kind else 0))
                else:
                    del traps[new]
                    p['skip'] = R['lijm_skip'] + (R['kind_malus'] if kind else 0)
            p['pos'] = new
            if new >= U1 and not p['p1']:
                p['p1'] = True
                if p1_vals: p['pts'] += p1_vals.pop(0)
            if new == L:
                p['done'] = True; finished += 1; p['rank'] = finished
                p['pts'] += p2_vals.pop(0)
                if first_finish is None: first_finish = rounds
    return P, rounds, first_finish

def length_report(R, games=4000, seed=1):
    rng = random.Random(seed)
    print("Track (up-down-up)   players  rounds to end (avg / 10%-90%)   rounds to first finisher")
    for (U1, D, U2) in [(8, 6, 10), (10, 8, 12), (12, 10, 14), (15, 12, 18), (20, 11, 17)]:
        for n in (3, 4, 5, 6):
            rs = []; ff = []
            for _ in range(games):
                _, r, f = play(n, U1, D, U2, R, rng); rs.append(r); ff.append(f)
            rs.sort()
            print(f"  {U1:>2}-{D:>2}-{U2:>2} ({U1+D+U2:>2} sq)     {n}      {sum(rs)/len(rs):5.1f}  / {rs[len(rs)//10]:>2}-{rs[9*len(rs)//10]:>2}"
                  f"                  {sum(ff)/len(ff):5.1f}")

def fairness(R, n=4, track=(12, 8, 15), games=150000, seed=2, show=True):
    rng = random.Random(seed)
    pts = defaultdict(float); cnt = defaultdict(int); win = defaultdict(int)
    for _ in range(games):
        P, _, _ = play(n, *track, R, rng)
        for p in P:
            k = (p['c'], p['o']); pts[k] += p['pts']; cnt[k] += 1
            if p['rank'] == 1: win[k] += 1
    tot = sum(pts.values()) / sum(cnt.values())
    idx = {k: pts[k] / cnt[k] / tot * 100 for k in cnt}
    if show:
        print(f"Points index (100 = average), {n} players, track {track}; first-to-top % in brackets (fair = {100//n}%)")
        print(" " * 11 + "".join(f"{o[:10]:>12}" for o in OBJS) + "     | avg")
        for c in CHARS:
            row = "".join(f"{idx[(c,o)]:>6.0f} ({100*win[(c,o)]/cnt[(c,o)]:>2.0f}%)" for o in OBJS)
            print(f"{c:>10} {row}     | {sum(idx[(c,o)] for o in OBJS)/6:.0f}")
        print(f"{'avg':>10} " + "".join(f"{sum(idx[(c,o)] for c in CHARS)/6:>12.0f}" for o in OBJS))
        v = sorted(idx.values())
        print(f"  spread: worst combo {v[0]:.0f}, best combo {v[-1]:.0f}\n")
    return idx

if __name__ == "__main__":
    print("=== GAME LENGTH (rules as written) ===")
    length_report(BASE)
    print("\n=== FAIRNESS (rules as written) ===")
    fairness(BASE, 4, (12, 10, 14))
    print("=== FAIRNESS (adjusted rules) ===")
    fairness(TUNED, 4, (12, 10, 14))
