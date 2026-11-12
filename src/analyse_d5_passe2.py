#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
D5-2 — analyse sur invariants_scrub.csv (107 sujets scrubés)
=============================================================
Protocole = réplication verbatim de la passe D5-1 (NOTE-D5-MOUVEMENT §1) :
  appariement exact FD (glouton 1:1, caliper 0,05 mm) -> Z apparié par
  invariant -> nul sign-flip N = 10 000 (graine 20261028) ;
  secondaire : Spearman FD <-> invariants par groupe.
Sortie : data/ucla-cnp/analyse_d5_passe2.json
"""
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

SEED = 20261028
N_NULL = 10_000
CALIPER = 0.05
INVARIANTS = ["gamma", "s_ent", "d_eff", "c26", "m34"]
NOMS = {"gamma": "Γ", "s_ent": "S_ent", "d_eff": "d_eff", "c26": "C_26",
        "m34": "M_34"}
RACINE = Path(__file__).resolve().parent


def charge():
    lignes = list(csv.DictReader(open(RACINE / "invariants_scrub.csv")))
    donnees = []
    for l in lignes:
        donnees.append({
            "sub": l["sub"], "groupe": l["group"],
            "fd": float(l["fd_mm"]),
            "excessif": l["scrub_excessif"] == "True",
            **{k: float(l[k]) for k in INVARIANTS}})
    return donnees


def apparie(donnees):
    """Glouton 1:1 sur |ΔFD| minimal, caliper 0,05. SZ vers CTRL."""
    sz = sorted([d for d in donnees if d["groupe"] == "SCHZ"],
                key=lambda d: d["fd"])
    ctrl = sorted([d for d in donnees if d["groupe"] == "CONTROL"],
                  key=lambda d: d["fd"])
    paires = []
    ctrl_restants = list(ctrl)
    for s in sz:
        meilleur, j_best = None, -1
        for j, c in enumerate(ctrl_restants):
            ecart = abs(s["fd"] - c["fd"])
            if ecart <= CALIPER and (meilleur is None or ecart < meilleur):
                meilleur, j_best = ecart, j
        if j_best >= 0:
            paires.append((s, ctrl_restants.pop(j_best)))
    return paires


def z_apparie(paires, cle):
    diffs = np.array([p[0][cle] - p[1][cle] for p in paires])
    if np.std(diffs, ddof=1) == 0:
        return 0.0, diffs
    return float(np.mean(diffs) / (np.std(diffs, ddof=1)
                                   / math.sqrt(len(diffs)))), diffs


def nul_sign_flip(diffs):
    rng = np.random.default_rng(SEED)
    z_obs = float(np.mean(diffs) / (np.std(diffs, ddof=1)
                                    / math.sqrt(len(diffs))))
    compte = 0
    for _ in range(N_NULL):
        signes = rng.choice([-1.0, 1.0], size=len(diffs))
        d = diffs * signes
        z = np.mean(d) / (np.std(d, ddof=1) / math.sqrt(len(d)))
        if abs(z) >= abs(z_obs):
            compte += 1
    return compte / N_NULL


def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    denom = math.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    return float((rx * ry).sum() / denom) if denom else 0.0


def p_spearman_approx(rho, n):
    if n < 4 or abs(rho) >= 1:
        return 0.0 if abs(rho) >= 1 else 1.0
    t = abs(rho) * math.sqrt((n - 2) / max(1e-15, 1 - rho ** 2))
    # approximation normale, df = n-2
    z = t
    return float(math.erfc(z / math.sqrt(2)))


def main():
    t0 = time.time()
    donnees = charge()
    paires = apparie(donnees)
    print(f"D5-2 — analyse sur invariants_scrub.csv ({len(donnees)} sujets)")
    print(f"Appariement exact FD (glouton 1:1, caliper {CALIPER}) : "
          f"{len(paires)} paires")
    fd_sz = np.mean([p[0]["fd"] for p in paires])
    fd_ct = np.mean([p[1]["fd"] for p in paires])
    print(f"FD moyens appariés : {fd_sz:.3f} (SZ) vs {fd_ct:.3f} (CTRL)")
    exc = [d for d in donnees if d["excessif"]]
    print(f"Sujets scrub_excessif : {len(exc)} "
          f"({[d['sub'] for d in exc]})")

    resultats = {}
    print("\n| Invariant | Z apparié | p (nul sign-flip N = 10 000) |")
    print("|---|---|---|")
    for cle in INVARIANTS:
        z, diffs = z_apparie(paires, cle)
        p = nul_sign_flip(diffs)
        resultats[cle] = {"Z": z, "p": p}
        print(f"| {NOMS[cle]} | {z:+.2f} | {p:.4f} |")

    print("\nSpearman FD <-> invariants par groupe :")
    spearmans = {}
    for g, etiquete in [("SCHZ", "SZ"), ("CONTROL", "CTRL")]:
        sous = [d for d in donnees if d["groupe"] == g]
        fds = np.array([d["fd"] for d in sous])
        spearmans[etiquete] = {}
        for cle in INVARIANTS:
            vals = np.array([d[cle] for d in sous])
            rho = spearman(fds, vals)
            p = p_spearman_approx(rho, len(sous))
            spearmans[etiquete][cle] = {"rho": rho, "p": p}
            print(f"  {etiquete} ρ(FD, {NOMS[cle]}) = {rho:+.2f} (p = {p:.3f})")

    out = {
        "chantier": "D5-PASSE-2-SCRUB",
        "protocole": "replication verbatim D5-1 (NOTE-D5-MOUVEMENT §1)",
        "n_sujets": len(donnees), "n_paires": len(paires),
        "fd_moyens": {"SZ": fd_sz, "CTRL": fd_ct},
        "scrub_excessif": [d["sub"] for d in exc],
        "caliper": CALIPER, "n_null": N_NULL, "graine": SEED,
        "apparie": {cle: resultats[cle] for cle in INVARIANTS},
        "spearman": spearmans,
        "duree_s": round(time.time() - t0, 2),
    }
    out["sha256_script"] = hashlib.sha256(
        Path(__file__).read_bytes()).hexdigest()
    dest = RACINE / "analyse_d5_passe2.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print(f"\n→ {dest}")


if __name__ == "__main__":
    main()
