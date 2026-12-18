import csv, sys, statistics as st, collections
rows = [r for r in csv.DictReader(open(sys.argv[1])) if not r["error"]]
cols = ["delivery", "energy_j_per_delivered_msg", "latency_s", "retx", "malicious_exposure"]
g = collections.defaultdict(list)
for r in rows: g[(r["scenario"], r["config"])].append(r)
cf = []
for (s, c), rs in g.items():
    if c not in cf: cf.append(c)
print("scenario".ljust(18), *[c.ljust(24) for c in cf])
for s in sorted({k[0] for k in g}):
    cells = []
    for c in cf:
        rs = g[(s, c)]
        f = lambda k: st.fmean(float(r[k]) for r in rs if r[k] not in ("", None))
        try: cells.append(f"{f('delivery'):.3f}/{f('energy_j_per_delivered_msg'):.2f}J".ljust(24))
        except Exception: cells.append("n/a".ljust(24))
    print(s.ljust(18), *cells)
