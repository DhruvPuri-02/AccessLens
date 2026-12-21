"""Program: AccessLens
Topic: User behaviour and permission anomaly detection
Approach: Frozen synthetic profiles, independent calibration, then held-out evaluation.
"""

import math
from collections import Counter, defaultdict
from functools import lru_cache
from random import Random

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

VERSION = "IF-1.0"
ROLES = {
    "Analyst": ("Payments", "Create"),
    "Controller": ("Payments", "Approve"),
    "Developer": ("Repository", "Write"),
    "Recruiter": ("People", "Edit"),
    "Sales rep": ("Pipeline", "Edit"),
}
BASE = [("Mail", "Read"), ("Directory", "Read"), ("Workspace", "Read")]
FEATURES = {
    "Login": ["Hour deviation", "Unfamiliar source", "Recent failures"],
    "Permission": [
        "Role-pair rarity",
        "App rarity in role",
        "Privilege rarity in role",
        "Personal novelty",
    ],
}
SEED = 710
USERS = 500


def role(i):
    return list(ROLES)[(i - 1) % len(ROLES)]


def distance(t, u):
    return abs((t - u + 12) % 24 - 12)


def sample(rng, kind, i, positive=False):
    """Generate a single exercise observation. Labels never enter the feature matrix."""
    if kind == "Login":
        hour = (rng.gauss(10 + (i % 5), 1.15)) % 24
        source = rng.choice(["198.51.100.8", f"branch-{i % 10}"])
        fails = rng.choices([0, 1, 2, 3, 5], [78, 16, 4, 1, 1])[0]
        if rng.random() < 0.055:
            source = "guest-" + str(rng.randrange(100000))
        if rng.random() < 0.035:
            hour = rng.uniform(0, 24)
        if positive:
            pattern = rng.randrange(4)
            if pattern != 1:
                source = "new-" + str(rng.randrange(100000))
            if pattern != 2:
                hour = rng.choice([rng.uniform(0, 6), rng.uniform(17, 23)])
            if pattern != 0:
                fails = rng.randrange(2, 9)
        return hour, source, fails
    assigned = role(i)
    ordinary = BASE + [ROLES[assigned]]
    if positive:
        return rng.choice(
            [
                ("Directory", "Admin"),
                ("Repository", "Admin"),
                ("Mail", "Admin"),
                ("Payments", "Approve"),
                ("Payments", "Create"),
                ("People", "Edit"),
                ("Workspace", "Write"),
                ROLES[assigned],
            ]
        )
    if rng.random() < 0.018:
        return rng.choice(
            [("Repository", "Admin"), ("Directory", "Admin"), *ROLES.values()]
        )
    return rng.choice(ordinary)


def baseline(kind):
    rng = Random(SEED)
    by_user = defaultdict(list)
    counters = defaultdict(Counter)
    for i in range(1, USERS + 1):
        for _ in range(40):
            observation = sample(rng, kind, i)
            by_user[i].append(observation)
            if kind == "Permission":
                for cohort in (role(i), "All"):
                    c = counters[cohort]
                    for key in (observation, observation[0], observation[1], "total"):
                        c[key] += 1
    if kind == "Login":
        return {
            i: (
                float(np.median([o[0] for o in obs])),
                {k for k, v in Counter(o[1] for o in obs).items() if v >= 2},
            )
            for i, obs in by_user.items()
        }
    return counters, {i: set(obs) for i, obs in by_user.items()}


def features(kind, profiles, i, job, observation):
    if kind == "Login":
        hour, source, fails = observation
        usual, known = profiles.get(i, (12.0, {"198.51.100.8"}))
        return [distance(hour, usual), int(source not in known), fails]
    counters, seen = profiles
    app, privilege = observation
    pair = ("Workspace" if app.startswith("Workspace ") else app, privilege)
    c = counters.get(job, counters["All"])
    return [-math.log((c[key] + 1) / (c["total"] + 1)) for key in (pair, *pair)] + [
        int(pair not in seen.get(i, set()))
    ]


def policy_flag(kind, job, o):
    if kind == "Login":
        return o[0] < 6 or o[0] >= 22 or o[2] >= 5
    return o not in BASE + [ROLES[job]]


def dataset(kind, profiles, split, n):
    rng = Random(SEED + split)
    x = []
    labels = []
    rules = []
    for _ in range(n):
        i = rng.randint(1, USERS)
        positive = split == 3 and rng.random() < 0.10
        o = sample(rng, kind, i, positive)
        x.append(features(kind, profiles, i, role(i), o))
        labels.append(positive)
        rules.append(policy_flag(kind, role(i), o))
    return np.asarray(x), np.asarray(labels), np.asarray(rules)


def metrics(labels, predicted):
    tn, fp, fn, tp = (
        confusion_matrix(labels, predicted, labels=[False, True]).ravel().tolist()
    )
    p, r, f, _ = precision_recall_fscore_support(
        labels, predicted, average="binary", zero_division=0
    )
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(float(p), 4),
        "recall": round(float(r), 4),
        "f1": round(float(f), 4),
    }


class Detector:
    def __init__(self, kind):
        self.kind = kind
        self.profiles = baseline(kind)
        train, _, _ = dataset(kind, self.profiles, 1, 6000)
        calibration, _, _ = dataset(kind, self.profiles, 2, 2000)
        self.model = IsolationForest(
            n_estimators=120, max_samples=256, random_state=SEED, n_jobs=1
        ).fit(train)
        self.reference = np.median(train, axis=0)
        normal = -self.model.score_samples(calibration)
        self.cutoff = float(np.quantile(normal, 0.98))
        test, y, rules = dataset(kind, self.profiles, 3, 2500)
        scores = -self.model.score_samples(test)
        ml = scores > self.cutoff
        self.report = {
            "kind": kind,
            "version": VERSION,
            "profiles": 20000,
            "training": len(train),
            "calibration": len(calibration),
            "testing": len(test),
            "positives": int(y.sum()),
            "threshold": self.cutoff,
            "calibration_flags": int((normal > self.cutoff).sum()),
            "measures": {
                k: metrics(y, v)
                for k, v in [
                    ("Rules", rules),
                    ("Isolation Forest", ml),
                    ("Either", rules | ml),
                ]
            },
            "extra_true": int((ml & ~rules & y).sum()),
            "extra_false": int((ml & ~rules & ~y).sum()),
        }
        self.predictions = [
            dict(
                sample_id=n + 1,
                label=int(y[n]),
                rule=int(rules[n]),
                model=int(ml[n]),
                score=float(score),
                **dict(zip(FEATURES[kind], test[n].tolist())),
            )
            for n, score in enumerate(scores)
        ]

    def evaluate(self, items):
        if not items:
            return []
        x = np.array(
            [features(self.kind, self.profiles, i, job, o) for i, job, o in items],
            dtype=float,
        )
        scores = -self.model.score_samples(x)
        # Replace one input at a time with the training median, holding all other values fixed.
        blocks = []
        for k, median in enumerate(self.reference):
            changed = x.copy()
            changed[:, k] = median
            blocks.append(changed)
        effects = scores[None, :] + self.model.score_samples(np.vstack(blocks)).reshape(
            len(blocks), -1
        )
        result = []
        for n, score in enumerate(scores):
            details = [
                {
                    "feature": name,
                    "value": round(float(x[n, k]), 4),
                    "median": round(float(self.reference[k]), 4),
                    "delta": round(float(effects[k, n]), 5),
                }
                for k, name in enumerate(FEATURES[self.kind])
            ]
            result.append(
                {
                    "kind": self.kind,
                    "score": float(score),
                    "flagged": bool(score > self.cutoff),
                    "threshold": self.cutoff,
                    "details": sorted(details, key=lambda f: -f["delta"]),
                }
            )
        return result


@lru_cache(maxsize=2)
def detector(kind):
    return Detector(kind)
