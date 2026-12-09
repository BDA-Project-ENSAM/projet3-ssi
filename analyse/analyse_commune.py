#!/usr/bin/env python3
"""Analyse statistique commune des abandons (parties B, C, E) et rejeu des historiques.

Une seule méthode pour tout le projet :
  * moyenne, écart-type et intervalle de confiance à 95 % (loi de Student, n répétitions) ;
  * comparaison de deux configurations par un test t de Welch (variances inégales)
    et une taille d'effet (différence des moyennes, avec son IC à 95 %) ;
  * rejeu des historiques de la partie E : chaque tentative annulée (40001) est
    confrontée aux tentatives concurrentes, pour savoir si un conflit logique
    existait (même service, intervalles qui se chevauchent) ou non (faux positif).

Usage (depuis la racine du dépôt) :
    python analyse/analyse_commune.py
Sorties : analyse/resultats/*.csv, analyse/figures/*.png, analyse/RESULTATS.md
Dépendances : pandas, scipy, matplotlib (pip install -r analyse/requirements.txt)
"""
from __future__ import annotations

import csv
import glob
import math
import os
import re
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "analyse", "resultats")
FIG = os.path.join(RACINE, "analyse", "figures")
os.makedirs(SORTIE, exist_ok=True)
os.makedirs(FIG, exist_ok=True)


# --------------------------------------------------------------------------- outils statistiques
def resume(valeurs):
    """n, moyenne, écart-type, demi-largeur de l'IC à 95 % (Student)."""
    v = [float(x) for x in valeurs]
    n = len(v)
    m = sum(v) / n
    if n < 2:
        return n, m, float("nan"), float("nan")
    s = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    h = stats.t.ppf(0.975, n - 1) * s / math.sqrt(n)
    return n, m, s, h


def welch(a, b):
    """Test t de Welch entre deux échantillons ; renvoie diff, IC95 de la diff, t, ddl, p."""
    a = [float(x) for x in a]
    b = [float(x) for x in b]
    na, nb = len(a), len(b)
    ma, mb = sum(a) / na, sum(b) / nb
    va = sum((x - ma) ** 2 for x in a) / (na - 1)
    vb = sum((x - mb) ** 2 for x in b) / (nb - 1)
    se = math.sqrt(va / na + vb / nb)
    diff = ma - mb
    if se == 0:
        return diff, 0.0, float("nan"), float("nan"), float("nan")
    ddl = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    t = diff / se
    p = 2 * stats.t.sf(abs(t), ddl)
    h = stats.t.ppf(0.975, ddl) * se
    return diff, h, t, ddl, p


def fmt(x, d=2):
    if x != x:  # NaN
        return "n. d."
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def fmt_p(p):
    if p != p:
        return "n. d."
    return "< 0,001" if p < 0.001 else fmt(p, 3)


LIGNES_MD: list[str] = []


def md(ligne=""):
    LIGNES_MD.append(ligne)


# --------------------------------------------------------------------------- partie B
def partie_b():
    df = pd.read_csv(os.path.join(RACINE, "partie_B_ikram/resultats/ikram_benchmark.csv"))
    df["tps"] = df["commits"] / df["duree_s"]
    df["echec_pct"] = 100 * df["echecs_finaux"] / df["transactions_finalisees"]
    lignes = []
    for (conf, cl), g in df.groupby(["configuration", "clients"]):
        for mesure in ("tps", "echec_pct", "latence_ms"):
            n, m, s, h = resume(g[mesure])
            lignes.append(dict(partie="B", configuration=conf, clients=cl, mesure=mesure, n=n,
                               moyenne=round(m, 3), ecart_type=round(s, 3), ic95=round(h, 3)))
    pd.DataFrame(lignes).to_csv(os.path.join(SORTIE, "B_resume.csv"), index=False)

    md("## Partie B : SERIALIZABLE face à REPEATABLE READ + FOR UPDATE")
    md()
    md("3 essais de 10 s par point. Écart TPS = RR+FU − SSI ; écart d'échecs = SSI − RR+FU ; test t de Welch.")
    md()
    md("| Clients | TPS SSI (± IC95) | TPS RR+FU (± IC95) | Écart TPS [IC95] | p | Échecs SSI % | Échecs RR+FU % | Écart [IC95] | p |")
    md("|---|---|---|---|---|---|---|---|---|")
    tests = []
    for cl in sorted(df.clients.unique()):
        a = df[(df.configuration == "RR_FOR_UPDATE") & (df.clients == cl)]
        b = df[(df.configuration == "SERIALIZABLE") & (df.clients == cl)]
        _, ma, _, ha = resume(a.tps)
        _, mb, _, hb = resume(b.tps)
        d, hd, t, ddl, p = welch(a.tps, b.tps)
        _, ea, _, hea = resume(a.echec_pct)
        _, eb, _, heb = resume(b.echec_pct)
        de, hde, te, ddle, pe = welch(b.echec_pct, a.echec_pct)
        tests.append(dict(clients=cl, diff_tps=d, ic_tps=hd, p_tps=p, diff_echec=de, ic_echec=hde, p_echec=pe))
        md(f"| {cl} | {fmt(mb,1)} ± {fmt(hb,1)} | {fmt(ma,1)} ± {fmt(ha,1)} | {fmt(d,1)} [± {fmt(hd,1)}] | {fmt_p(p)} "
           f"| {fmt(eb,2)} | {fmt(ea,2)} | {fmt(de,2)} [± {fmt(hde,2)}] | {fmt_p(pe)} |")
    pd.DataFrame(tests).to_csv(os.path.join(SORTIE, "B_tests.csv"), index=False)
    md()
    t32 = [x for x in tests if x["clients"] == 32][0]
    md(f"À 32 clients, l'écart de débit vaut {fmt(t32['diff_tps'],0)} TPS, mais son IC à 95 % "
       f"(± {fmt(t32['ic_tps'],0)}) est large : la dispersion de RR+FU à 32 clients domine. "
       f"L'écart de taux d'échec (+{fmt(t32['diff_echec'],1)} points pour SSI) est, lui, très net (p {fmt_p(t32['p_echec'])}).")
    md()

    # figure
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for conf, coul, nom in (("SERIALIZABLE", "#B8540F", "SERIALIZABLE"), ("RR_FOR_UPDATE", "#1C3D6B", "RR + FOR UPDATE")):
        xs, ys, es, xs2, ys2, es2 = [], [], [], [], [], []
        for cl in sorted(df.clients.unique()):
            g = df[(df.configuration == conf) & (df.clients == cl)]
            _, m, _, h = resume(g.tps)
            xs.append(cl); ys.append(m); es.append(h)
            _, m2, _, h2 = resume(g.echec_pct)
            ys2.append(m2); es2.append(h2)
        ax[0].errorbar(xs, ys, yerr=es, marker="o", capsize=3, color=coul, label=nom)
        ax[1].errorbar(xs, ys2, yerr=es2, marker="o", capsize=3, color=coul, label=nom)
    for a_, t_ in zip(ax, ("Transactions validées / s", "Échecs (%)")):
        a_.set_xscale("log", base=2); a_.set_xticks([1, 4, 8, 16, 32]); a_.set_xticklabels(["1", "4", "8", "16", "32"])
        a_.set_xlabel("Clients"); a_.set_ylabel(t_); a_.grid(alpha=.3)
    ax[0].legend(frameon=False)
    fig.suptitle("Partie B — moyennes et IC à 95 % (3 essais)")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "B_debit_echecs_ic95.png"), dpi=200); plt.close(fig)
    return tests


# --------------------------------------------------------------------------- partie C
def lire_serie(chemin):
    blocs, courant = defaultdict(list), None
    for ligne in open(chemin, encoding="utf-8"):
        m = re.match(r"=== (.+)", ligne.strip())
        if m:
            courant = m.group(1).strip()
            continue
        m = re.search(r"failed\s*:?\s*(\d+)\s*\(([\d.]+)%\)\s*tps\s*=?\s*([\d.]+)", ligne)
        if m and courant:
            blocs[courant].append((float(m.group(2)), float(m.group(3))))
    return blocs


def partie_c():
    s2 = lire_serie(os.path.join(RACINE, "partie_C_fati/resultats/serie2_trois_repetitions.txt"))
    s3 = lire_serie(os.path.join(RACINE, "partie_C_fati/resultats/serie3_cinq_repetitions_table_neuve.txt"))
    lignes = []
    md("## Partie C : abandons 40001 sans reprise (8 clients, 10 s, une tentative)")
    md()
    md("| Série | Configuration | n | Abandons % (± IC95) | TPS (± IC95) |")
    md("|---|---|---|---|---|")
    for nom_serie, serie in (("2 (3 essais, table conservée)", s2), ("3 (5 essais, table recréée)", s3)):
        for conf, vals in serie.items():
            n, m, s, h = resume([v[0] for v in vals])
            _, mt, _, ht = resume([v[1] for v in vals])
            lignes.append(dict(serie=nom_serie, configuration=conf, n=n, abandons_moy=round(m, 2), abandons_ic95=round(h, 2),
                               tps_moy=round(mt, 1), tps_ic95=round(ht, 1)))
            md(f"| {nom_serie} | {conf} | {n} | {fmt(m,2)} ± {fmt(h,2)} | {fmt(mt,1)} ± {fmt(ht,1)} |")
    pd.DataFrame(lignes).to_csv(os.path.join(SORTIE, "C_resume.csv"), index=False)
    md()
    a = s2["sans index, 1 service par client"]
    b = s2["avec index, 1 service par client"]
    d, h, t, ddl, p = welch([x[0] for x in a], [x[0] for x in b])
    dt, ht, tt, ddlt, pt = welch([x[1] for x in b], [x[1] for x in a])
    ratio = (sum(x[1] for x in b) / len(b)) / (sum(x[1] for x in a) / len(a))
    md(f"Effet de l'index, service privé (série 2) : −{fmt(d,2)} points d'abandons [IC95 ± {fmt(h,2)}], p {fmt_p(p)} ; "
       f"débit +{fmt(dt,0)} TPS [± {fmt(ht,0)}], soit ×{fmt(ratio,2)}, p {fmt_p(pt)}.")
    md()
    md("Les valeurs 82,9 % et 62,8 % citées dans une version antérieure ne figurent dans aucun relevé : elles ne sont pas utilisées.")
    md()
    return dict(diff_idx=d, ic_idx=h, p_idx=p, ratio_tps=ratio, p_tps=pt)


# --------------------------------------------------------------------------- partie E : statistiques
def partie_e():
    res = {}
    md("## Partie E : stratégies de reprise (8 clients, 10 s, 3 répétitions)")
    md()
    md("Comparaisons deux à deux (écart = première − seconde), test t de Welch.")
    md()
    md("| Charge | Calcul | Comparaison | Mesure | Première | Seconde | Écart [IC95] | p |")
    md("|---|---|---|---|---|---|---|---|")
    noms = {"immediate": "Immédiate", "aleatoire": "Aléatoire", "reordonnancement": "Ré-ordonnancement"}
    paires = (("immediate", "aleatoire"), ("reordonnancement", "immediate"), ("reordonnancement", "aleatoire"))
    for dossier, charge in (("q3", "50 services"), ("q3_forte_contention", "1 service")):
        rec = defaultdict(list)
        for f in sorted(glob.glob(os.path.join(RACINE, f"partie_E_meryem/resultats/{dossier}/brut/*.csv"))):
            nom = os.path.basename(f)[:-4]
            strat, calc, rep = nom.split("_")
            rows = list(csv.DictReader(open(f, encoding="utf-8")))
            debut = min(float(r["debut"]) for r in rows)
            fin = max(float(r["fin"]) for r in rows)
            duree = max(fin - debut, 1e-9)
            tx = defaultdict(list)
            for r in rows:
                tx[(r["client"], r["tx"])].append(r)
            commits = sum(1 for k, v in tx.items() if any(x["issue"] == "commit" for x in v))
            echecs = len(tx) - commits
            rec[(strat, calc)].append(dict(tps=commits / 10.0, echec=100 * echecs / len(tx),
                                           annul=100 * sum(1 for r in rows if r["issue"] == "40001") / len(rows)))
        for calc in sorted({c for _, c in rec}, key=lambda c: int(c.replace("ms", ""))):
            for sa, sb in paires:
                a, b = rec.get((sa, calc)), rec.get((sb, calc))
                if not a or not b:
                    continue
                for mesure, nom in (("tps", "TPS"), ("echec", "Échecs finaux %")):
                    d, h, t, ddl, p = welch([x[mesure] for x in a], [x[mesure] for x in b])
                    _, mi, _, hi = resume([x[mesure] for x in a])
                    _, ma, _, ha = resume([x[mesure] for x in b])
                    cle = (charge, calc, mesure) if (sa, sb) == ("immediate", "aleatoire") else (charge, calc, mesure, sa, sb)
                    res[cle] = dict(premiere=sa, seconde=sb, moy_premiere=mi, moy_seconde=ma, diff=d, ic=h, p=p)
                    if (sa, sb) == ("immediate", "aleatoire"):           # clés attendues par le reste du script
                        res[cle].update(imm=mi, ale=ma)
                    md(f"| {charge} | {calc} | {noms[sa]} − {noms[sb]} | {nom} | {fmt(mi,2)} ± {fmt(hi,2)} | "
                       f"{fmt(ma,2)} ± {fmt(ha,2)} | {fmt(d,2)} [± {fmt(h,2)}] | {fmt_p(p)} |")
    md()
    md("Remarque : le TPS est recalculé ici sur 10 s à partir des journaux bruts ; il peut différer légèrement "
       "du récapitulatif de la partie E, qui divise par la durée mesurée.")
    md()
    pd.DataFrame([dict(charge=k[0], calcul=k[1], mesure=k[2], **{x: y for x, y in v.items() if x not in ("imm", "ale")})
                  for k, v in res.items()]).to_csv(
        os.path.join(SORTIE, "E_tests.csv"), index=False)
    return res


# --------------------------------------------------------------------------- rejeu des historiques
def classer(tau_ms=0.0):
    """Classe chaque tentative annulée (40001) d'après les tentatives concurrentes du même service.

    Chaque transaction lit le prédicat « service = s AND de_garde » puis modifie un médecin du service s.
    Deux transactions réellement concurrentes sur le même service ont des dépendances rw dans les deux
    sens : un cycle, que l'une des deux doit rompre. Deux transactions de services différents n'ont aucune
    dépendance logique : aucun ordre série n'est menacé.
      - « conflit réel »   : chevauchement avec une tentative VALIDÉE du même service ;
      - « conflit avorté » : chevauchement seulement avec des tentatives annulées du même service ;
      - « faux positif »   : aucune tentative concurrente du même service.
    Les instants sont pris côté client (avant BEGIN, après COMMIT/ROLLBACK) : ils élargissent la fenêtre
    réelle de chaque transaction. Deux tentatives ne sont comptées concurrentes que si leur chevauchement
    dépasse tau_ms. Avec tau_ms = 0, la part de faux positifs est un minorant.
    Contrôle : les paires de transactions VALIDÉES « concurrentes » d'un même service mesurent l'élargissement
    dû aux horodatages client (0 attendu avec des instants exacts).
    """
    lignes, chevauchements = [], []
    for dossier, charge in (("q3", "50 services"), ("q3_forte_contention", "1 service")):
        for f in sorted(glob.glob(os.path.join(RACINE, f"partie_E_meryem/resultats/{dossier}/brut/*.csv"))):
            nom = os.path.basename(f)[:-4]
            strat, calc, rep = nom.split("_")
            rows = [dict(client=r["client"], service=int(r["service"]), d=float(r["debut"]), f=float(r["fin"]),
                         issue=r["issue"]) for r in csv.DictReader(open(f, encoding="utf-8"))]
            par_service = defaultdict(list)
            for r in rows:
                par_service[r["service"]].append(r)
            cat = defaultdict(int)
            paires_validees = 0
            for r in rows:
                if r["issue"] not in ("40001", "commit"):
                    continue
                autres = []
                for o in par_service[r["service"]]:
                    if o is r or o["client"] == r["client"]:
                        continue
                    ov = (min(o["f"], r["f"]) - max(o["d"], r["d"])) * 1000
                    if ov > tau_ms:
                        autres.append(o)
                        if r["issue"] == "commit" and o["issue"] == "commit" and r["client"] < o["client"] and charge == "50 services":
                            chevauchements.append(ov)
                if r["issue"] == "commit":
                    paires_validees += sum(1 for o in autres if o["issue"] == "commit")
                    continue
                if any(o["issue"] == "commit" for o in autres):
                    cat["reel"] += 1
                elif autres:
                    cat["avorte"] += 1
                else:
                    cat["faux_positif"] += 1
            tot = sum(cat.values())
            lignes.append(dict(tau_ms=tau_ms, charge=charge, strategie=strat, calcul=calc, repetition=rep, abandons=tot,
                               conflit_reel=cat["reel"], conflit_avorte=cat["avorte"], faux_positif=cat["faux_positif"],
                               pct_faux_positif=round(100 * cat["faux_positif"] / tot, 2) if tot else float("nan"),
                               paires_validees_concurrentes=paires_validees // 2))
    return pd.DataFrame(lignes), sorted(chevauchements)


def rejeu():
    df, chev = classer(0.0)
    df.to_csv(os.path.join(SORTIE, "E_rejeu_classement.csv"), index=False)
    md("## Rejeu des historiques : quelle part des 40001 était nécessaire ?")
    md()
    md("Chaque tentative annulée est confrontée aux tentatives concurrentes d'un autre client (intervalles horodatés "
       "qui se chevauchent). Même service et partenaire validé = conflit réel ; même service mais partenaire annulé = "
       "conflit avorté ; aucun partenaire du même service = faux positif. Les horodatages sont pris côté client et "
       "élargissent les intervalles : la part de faux positifs ci-dessous est un **minorant**.")
    md()
    md("| Charge | Calcul | Stratégie | Abandons (3 essais) | Conflit réel | Conflit avorté | Faux positifs | % faux positifs (moy. ± IC95) |")
    md("|---|---|---|---|---|---|---|---|")
    syn = []
    ordre = {"0ms": 0, "5ms": 1, "20ms": 2, "aucune": 0, "immediate": 1, "aleatoire": 2, "reordonnancement": 3, "exponentielle": 4, "50 services": 0, "1 service": 1}
    groupes = sorted(df.groupby(["charge", "calcul", "strategie"]), key=lambda kv: tuple(ordre[x] for x in kv[0]))
    for (charge, calc, strat), g in groupes:
        n, m, s, h = resume(g.pct_faux_positif)
        syn.append(dict(charge=charge, calcul=calc, strategie=strat, abandons=int(g.abandons.sum()), reel=int(g.conflit_reel.sum()),
                        avorte=int(g.conflit_avorte.sum()), fp=int(g.faux_positif.sum()), pct=m, ic=h))
        md(f"| {charge} | {calc} | {strat} | {g.abandons.sum()} | {g.conflit_reel.sum()} | {g.conflit_avorte.sum()} | "
           f"{g.faux_positif.sum()} | {fmt(m,1)} ± {fmt(h,1)} |")
    md()
    tot50 = df[df.charge == "50 services"]
    pct_glob = 100 * tot50.faux_positif.sum() / tot50.abandons.sum()
    tot1 = df[df.charge == "1 service"]
    pct1 = 100 * tot1.faux_positif.sum() / tot1.abandons.sum() if tot1.abandons.sum() else float("nan")
    md(f"Sur les {len(tot50)} essais à 50 services, **au moins {fmt(pct_glob,1)} %** des {tot50.abandons.sum()} abandons 40001 "
       f"n'avaient aucune tentative concurrente du même service : ce sont des faux positifs. "
       f"En contention maximale (1 service), la part est de {fmt(pct1,1)} %, comme attendu.")
    md()
    q = lambda p: chev[min(len(chev) - 1, int(p * len(chev)))]
    md(f"Élargissement des horodatages : {len(chev)} paires de transactions validées d'un même service se chevauchent "
       f"en apparence (50 services), alors que SSI interdit leur concurrence réelle. Leur chevauchement est court : "
       f"médiane {fmt(q(.5),1)} ms, 90e centile {fmt(q(.9),1)} ms, 99e centile {fmt(q(.99),1)} ms, pour des transactions "
       f"d'environ 10 ms. C'est l'ordre de grandeur des allers-retours BEGIN et COMMIT, mesurés côté client.")
    md()
    md("Sensibilité : en ne comptant comme concurrentes que les tentatives dont le chevauchement dépasse τ :")
    md()
    md("| τ (ms) | Paires validées « concurrentes » restantes | % faux positifs, 50 services | % faux positifs, 1 service |")
    md("|---|---|---|---|")
    sens = []
    for tau in (0.0, 2.0, 4.0):
        d2, _ = classer(tau) if tau else (df, None)
        t50 = d2[d2.charge == "50 services"]
        t1 = d2[d2.charge == "1 service"]
        p50 = 100 * t50.faux_positif.sum() / t50.abandons.sum()
        p1 = 100 * t1.faux_positif.sum() / t1.abandons.sum()
        sens.append(dict(tau=tau, paires=int(t50.paires_validees_concurrentes.sum()), p50=p50, p1=p1))
        md(f"| {fmt(tau,0)} | {int(t50.paires_validees_concurrentes.sum())} | {fmt(p50,1)} | {fmt(p1,1)} |")
    md()
    pd.DataFrame(syn).to_csv(os.path.join(SORTIE, "E_rejeu_synthese.csv"), index=False)

    # figure : part des faux positifs par condition (50 services)
    sub = [x for x in syn if x["charge"] == "50 services"]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    noms = {"aucune": "Sans reprise", "immediate": "Immédiate", "aleatoire": "Aléatoire", "reordonnancement": "Ré-ordonnancement"}
    coul = {"aucune": "#9AA5B8", "immediate": "#1C3D6B", "aleatoire": "#F29340", "reordonnancement": "#2A9D8F"}
    calcs = ["0ms", "5ms", "20ms"]
    strats = [st for st in ("aucune", "immediate", "aleatoire", "reordonnancement") if any(x["strategie"] == st for x in sub)]
    larg = 0.8 / len(strats)
    for k, st in enumerate(strats):
        xs = [i + (k - (len(strats) - 1) / 2) * larg for i in range(3)]
        vals = [next(x for x in sub if x["calcul"] == c and x["strategie"] == st) for c in calcs]
        ax.bar(xs, [v["pct"] for v in vals], width=larg * 0.92, yerr=[v["ic"] for v in vals], capsize=3, color=coul[st], label=noms[st])
    ax.set_xticks(range(3)); ax.set_xticklabels(["0 ms", "5 ms", "20 ms"]); ax.set_xlabel("Temps de calcul dans la transaction")
    ax.set_ylabel("Abandons sans conflit logique (%)"); ax.set_ylim(0, 100); ax.grid(axis="y", alpha=.3)
    ax.legend(frameon=False, ncol=len(strats), loc="upper center", bbox_to_anchor=(0.5, 1.18))
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "E_faux_positifs_rejeu.png"), dpi=200); plt.close(fig)
    return dict(pct_50=pct_glob, n_50=int(tot50.abandons.sum()), pct_1=pct1, n_1=int(tot1.abandons.sum()),
                sens=sens, synthese=syn, chev=(q(.5), q(.9), q(.99)))


def main():
    md("# Analyse statistique commune des abandons")
    md()
    md("Généré par `analyse/analyse_commune.py` à partir des relevés bruts du dépôt. IC à 95 % selon Student ; "
       "comparaisons par test t de Welch. Avec 3 à 5 répétitions, les IC sont larges : une absence de différence "
       "significative n'est pas une preuve d'équivalence.")
    md()
    b = partie_b()
    c = partie_c()
    e = partie_e()
    r = rejeu()
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rejeu_graphe
    md("## Rejeu par graphe de précédence (`analyse/rejeu_graphe.py`)")
    md()
    md("Chaque tentative annulée est rejouée « comme si elle avait validé » parmi les transactions validées. "
       "L'abandon est nécessaire si un cycle passe par elle dans le graphe de sérialisation (arcs ww, wr, rw). "
       "Les intervalles client sont rétrécis de τ/2 à chaque bout pour corriger l'élargissement des horodatages.")
    md()
    md("| τ (ms) | Historiques validés acycliques | Abandons rejoués | Nécessaires | Faux positifs | % faux positifs |")
    md("|---|---|---|---|---|---|")
    graphe = {}
    for tau in (0.0, 4.0):
        t = rejeu_graphe.meryem(tau, silencieux=True)
        graphe[tau] = t
        md(f"| {fmt(tau,0)} | {t['historiques_acycliques']} / {t['historiques']} | {t['abandons']} | {t['necessaires']} | "
           f"{t['faux_positifs']} | {fmt(100 * t['faux_positifs'] / t['abandons'],1)} |")
    md()
    md("Avec τ = 0, les intervalles sont trop larges (aucun historique validé n'apparaît acyclique) : la part de faux "
       "positifs est un minorant. Avec τ = 4 ms, 19 historiques validés sur 27 redeviennent acycliques, comme SSI le "
       "garantit ; l'estimation est alors d'environ trois abandons sur quatre sans nécessité. "
       "Estimation retenue : entre 65 % et 75 % des 40001 à 50 services sont des faux positifs.")
    md()
    r["graphe"] = graphe
    with open(os.path.join(RACINE, "analyse", "RESULTATS.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LIGNES_MD) + "\n")
    print("\n".join(LIGNES_MD[-12:]))
    return b, c, e, r


if __name__ == "__main__":
    main()
