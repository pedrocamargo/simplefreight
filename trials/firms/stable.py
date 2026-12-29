"""20% more jobs in one industry of one zone: which other zones' firms change?"""

import direct
from prep import published, truth

d = truth("abc")
z, b = published(d)
k = z.loc["manufacturing"].jobs.idxmax()
z2 = z.copy()
z2.loc[("manufacturing", k), "jobs"] = round(z.loc[("manufacturing", k), "jobs"] * 1.2)


def key(f):
    return f.sort_values("jobs").groupby(["industry", "zone_id"]).jobs.agg(tuple)


a, c = key(direct.synthesise(z, b)), key(direct.synthesise(z2, b))
ch = a != c
same = ch.index.get_level_values(0) == "manufacturing"
print(
    "direct: zone",
    k,
    "zone-industries changed",
    int(ch.sum()),
    "of",
    len(ch),
    "; in the same industry",
    int(ch[same].sum()),
    "of",
    int(same.sum()),
    "; other industries",
    int(ch[~same].sum()),
)
