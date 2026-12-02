#!/usr/bin/env python3
"""
Moteur statistique déterministe v2 pour l'analyse pré-test / post-test appariée
en didactique des sciences (PFEQ / Inventaires de concepts).
100 % bibliothèque standard Python — conforme Loi 25 (anonymisation bloquante).

Améliorations majeures par rapport à la v1 RÉCIT-MST :
1. Gain normalisé de Hake <g> = (%post - %pré) / (100 - %pré) (Hake, 1998) et changement
   normalisé c de Marx & Cummings (2007) en cas de régression (%post < %pré).
2. Test exact binomial bilatéral de McNemar sur les paires discordantes (progrès vs régression)
   pour chaque item QCM dichotomique (beaucoup plus rigoureux qu'un test t sur 0/1 à petit N).
3. Score global par élève (sur K questions) évalué par test t de Student pairé, d de Cohen
   apparié et gain normalisé global <g>.
4. Liaison directe des distracteurs (--distracteurs "Q1:A=QCM010,C=QCM011;Q2:B=PTM010")
   à l'entrepôt CSV data/conceptions_unifiees_fr.csv et data/partenariat_uqam_fiches.csv :
   diagnostic automatique des conceptions résistantes avec l'idée scientifique visée PFEQ !
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = SCRIPT_DIR.parent / "data"

FORBIDDEN_HEADERS = {
    "nom", "prenom", "name", "firstname", "lastname", "nom de famille",
    "matricule", "courriel", "email", "e-mail", "adresse", "fiche",
    "code permanent", "telephone", "eleve_nom",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.strip().lower()


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def sd(xs: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def _betacf(a: float, b: float, x: float, maxit: int = 300, eps: float = 3e-14) -> float:
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = tiny if abs(d) < tiny else d
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    bt = math.exp(ln_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def p_value_paired_t(diffs: list[float]) -> float | None:
    n = len(diffs)
    if n < 2:
        return None
    s = sd(diffs)
    m = mean(diffs)
    if s is None or s == 0.0:
        return 1.0 if m == 0.0 else 0.0
    t = m / (s / math.sqrt(n))
    df = n - 1
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def cohen_d_paired(diffs: list[float]) -> float | None:
    s = sd(diffs)
    if s is None or s == 0.0:
        return None
    return mean(diffs) / s


def hake_normalized_change(pct_pre: float, pct_post: float) -> tuple[float | None, str]:
    """
    Calcule le gain normalisé de Hake (1998) si post >= pré, ou le changement normalisé
    symétrique de Marx & Cummings (2007) si post < pré.
    Retourne (valeur, libellé d'interprétation).
    """
    if pct_pre == 100.0 and pct_post == 100.0:
        return None, "Effet plafond (100 % → 100 %)"
    if pct_pre == 0.0 and pct_post == 0.0:
        return 0.0, "Plancher nul (0 % → 0 %)"
    if pct_post > pct_pre:
        if pct_pre >= 100.0:
            return None, "Plafond au pré-test"
        g = (pct_post - pct_pre) / (100.0 - pct_pre)
        if g >= 0.70:
            lab = "Gain Hake élevé (≥ 0,70)"
        elif g >= 0.30:
            lab = "Gain Hake modéré (0,30–0,69)"
        else:
            lab = "Gain Hake faible (< 0,30)"
        return g, lab
    if pct_post < pct_pre:
        c = (pct_post - pct_pre) / pct_pre
        return c, "Perte normalisée (régression)"
    return 0.0, "Aucun changement (<g> = 0)"


def mcnemar_exact_pvalue(n_inc_to_cor: int, n_cor_to_inc: int) -> float:
    """
    Test exact binomial bilatéral de McNemar sur les paires discordantes (b, c).
    Sous H0 : B ~ Binomial(b + c, 0.5).
    """
    total_disc = n_inc_to_cor + n_cor_to_inc
    if total_disc == 0:
        return 1.0
    k = min(n_inc_to_cor, n_cor_to_inc)
    # Somme des probabilités exactes <= k en espace logarithmique pour éviter tout dépassement
    ln2_n = total_disc * math.log(2.0)
    tail = 0.0
    for i in range(0, k + 1):
        ln_comb = math.lgamma(total_disc + 1) - math.lgamma(i + 1) - math.lgamma(total_disc - i + 1)
        tail += math.exp(ln_comb - ln2_n)
    return min(1.0, 2.0 * tail)


def fmt(x: float | None, nd: int = 2) -> str:
    if x is None:
        return "—"
    return f"{x:.{nd}f}".replace(".", ",")


def fmt_p(p: float | None) -> str:
    if p is None:
        return "—"
    return "< 0,001" if p < 0.001 else fmt(p, 3)


def check_anonymisation(header: list[str], rows: list[list[str]], id_idx: int | None) -> None:
    problems = []
    for h in header:
        if norm(h) in FORBIDDEN_HEADERS:
            problems.append(f"colonne interdite « {h} »")
    suspects = []
    if id_idx is not None:
        for r in rows:
            v = r[id_idx] if id_idx < len(r) else ""
            if (
                "@" in v
                or re.search(r"\s", v)
                or re.fullmatch(r"\d{7,10}", v)  # Matricule typique à 7-10 chiffres
                or (len(v) >= 9 and re.fullmatch(r"[A-Za-zÀ-ÿ'\-]+", v))
            ):
                suspects.append(v)
    if suspects:
        problems.append(f"identifiants nominatifs ou matricules suspects ({len(set(suspects))} valeur(s))")
    if problems:
        raise ValueError(
            "ARRÊT LOI 25 — Anonymisation requise avant traitement : "
            + "; ".join(problems)
            + ". Utiliser uniquement un code d'appariement alphanumérique court (ex. AB14)."
        )


def read_csv_auto(path: Path) -> tuple[list[str], list[list[str]]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = [r for r in csv.reader(f, dialect) if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("Le fichier CSV doit contenir un en-tête et au moins une ligne de données.")
    return [c.strip() for c in rows[0]], [[c.strip() for c in r] for r in rows[1:]]


def parse_key_map(s: str) -> dict[str, str]:
    out = {}
    if not s:
        return out
    for part in s.split(","):
        if "=" not in part:
            raise ValueError(f"Clé invalide « {part} » (attendu Q1=B).")
        q, a = part.split("=", 1)
        out[q.strip()] = a.strip().upper()
    return out


def parse_distractor_map(s: str) -> dict[str, dict[str, str]]:
    """Format : 'Q1:A=QCM010,C=QCM011;Q2:B=PTM010,D=PTM119'"""
    out: dict[str, dict[str, str]] = {}
    if not s:
        return out
    for block in s.split(";"):
        block = block.strip()
        if not block:
            continue
        if ":" not in block:
            raise ValueError(f"Mapping distracteur invalide « {block} » (attendu Q1:A=CODE,C=CODE).")
        q, pairs_str = block.split(":", 1)
        q = q.strip()
        out.setdefault(q, {})
        for pair in pairs_str.split(","):
            if "=" not in pair:
                continue
            opt, code = pair.split("=", 1)
            out[q][opt.strip().upper()] = code.strip().upper()
    return out


def load_conceptions_warehouse(data_dir: Path) -> dict[str, dict]:
    p = data_dir / "conceptions_unifiees_fr.csv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8-sig", newline="") as f:
        return {r["misconception_code"].upper(): r for r in csv.DictReader(f, delimiter=";")}


def analyze_dataset(
    csv_path: Path,
    mode: str = "qcm",
    cle_str: str = "",
    negatives_str: str = "",
    distracteurs_str: str = "",
    data_dir: Path = DEFAULT_DATA_DIR,
) -> dict:
    header, rows = read_csv_auto(csv_path)
    id_idx = next((i for i, h in enumerate(header) if norm(h) in {"id", "code", "identifiant"}), None)
    t_idx = next((i for i, h in enumerate(header) if norm(h) in {"test", "passation", "moment"}), None)

    check_anonymisation(header, rows, id_idx)

    if id_idx is None or t_idx is None:
        raise ValueError("Colonnes obligatoires « ID » et « test » introuvables dans l'en-tête.")

    qcols = [i for i in range(len(header)) if i not in (id_idx, t_idx)]
    qnames = [header[i] for i in qcols]
    key = parse_key_map(cle_str)
    if mode == "qcm":
        missing = [q for q in qnames if q not in key]
        if missing:
            raise ValueError(f"Bonne réponse manquante pour : {', '.join(missing)}. Utiliser --cle.")

    negatives = {q.strip() for q in negatives_str.split(",") if q.strip()}
    dist_map = parse_distractor_map(distracteurs_str)
    warehouse = load_conceptions_warehouse(data_dir)

    data: dict[str, dict[str, dict[str, str]]] = {"pre": {}, "post": {}}
    for r in rows:
        m_raw = norm(r[t_idx])
        if m_raw in ("pre", "avant", "pretest", "pre-test"):
            m = "pre"
        elif m_raw in ("post", "apres", "posttest", "post-test"):
            m = "post"
        else:
            raise ValueError(f"Valeur inconnue dans la colonne test : « {r[t_idx]} » (attendu pré ou post).")
        pid = r[id_idx]
        if pid in data[m]:
            raise ValueError(f"Doublon d'identifiant « {pid} » au {m}-test.")
        data[m][pid] = {header[i]: (r[i] if i < len(r) else "") for i in qcols}

    paired = sorted(set(data["pre"]) & set(data["post"]))
    only_pre = len(set(data["pre"]) - set(data["post"]))
    only_post = len(set(data["post"]) - set(data["pre"]))
    if not paired:
        raise ValueError("Aucun répondant apparié (mêmes codes ID présents au pré-test et au post-test).")

    questions_report = []
    resistant_alerts = []

    # Scores totaux par élève pour le mode QCM
    student_pre_totals = {pid: 0.0 for pid in paired}
    student_post_totals = {pid: 0.0 for pid in paired}
    student_valid_q = {pid: 0 for pid in paired}

    for q in qnames:
        pairs = []
        for pid in paired:
            a, b = data["pre"][pid][q], data["post"][pid][q]
            if a != "" and b != "":
                pairs.append((pid, a, b))
        n = len(pairs)
        if n == 0:
            continue

        if mode == "qcm":
            ans = key[q]
            pre_bin = [1.0 if a.upper() == ans else 0.0 for _, a, _ in pairs]
            post_bin = [1.0 if b.upper() == ans else 0.0 for _, _, b in pairs]
            for pid, a, b in pairs:
                student_pre_totals[pid] += 1.0 if a.upper() == ans else 0.0
                student_post_totals[pid] += 1.0 if b.upper() == ans else 0.0
                student_valid_q[pid] += 1

            pct_pre = 100.0 * mean(pre_bin)
            pct_post = 100.0 * mean(post_bin)
            gain_pts = pct_post - pct_pre
            hake_g, hake_label = hake_normalized_change(pct_pre, pct_post)

            tr = Counter()
            opt_pre = Counter(a.upper() for _, a, _ in pairs)
            opt_post = Counter(b.upper() for _, _, b in pairs)
            all_opts = sorted(set(opt_pre) | set(opt_post))

            for _, a, b in pairs:
                au, bu = a.upper(), b.upper()
                ok_a, ok_b = (au == ans), (bu == ans)
                if not ok_a and ok_b:
                    tr["progres"] += 1
                elif ok_a and ok_b:
                    tr["acquis_stable"] += 1
                elif not ok_a and not ok_b and au == bu:
                    tr["conception_resistante"] += 1
                elif not ok_a and not ok_b:
                    tr["conception_deplacee"] += 1
                else:
                    tr["regression"] += 1

            p_mcnemar = mcnemar_exact_pvalue(tr["progres"], tr["regression"])
            diffs = [b - a for a, b in zip(pre_bin, post_bin)]
            d_item = cohen_d_paired(diffs)

            # Analyse des distracteurs mappés aux conceptions CSV
            q_dist_info = []
            for opt in all_opts:
                mc_code = dist_map.get(q, {}).get(opt, "")
                mc_row = warehouse.get(mc_code, {}) if mc_code else {}
                pct_opt_pre = 100.0 * opt_pre[opt] / n
                pct_opt_post = 100.0 * opt_post[opt] / n
                q_dist_info.append({
                    "option": opt,
                    "is_correct": opt == ans,
                    "pre_n": opt_pre[opt],
                    "pre_pct": round(pct_opt_pre, 1),
                    "post_n": opt_post[opt],
                    "post_pct": round(pct_opt_post, 1),
                    "misconception_code": mc_code,
                    "misconception_text": mc_row.get("misconception_text", ""),
                    "scientific_idea": mc_row.get("scientific_idea", ""),
                    "pda_ids": mc_row.get("pda_ids", ""),
                    "uqam_fiche_ids": mc_row.get("uqam_fiche_ids", ""),
                })
                if opt != ans and pct_opt_post >= 20.0:
                    resistant_alerts.append({
                        "question": q,
                        "option": opt,
                        "post_pct": round(pct_opt_post, 1),
                        "misconception_code": mc_code or "HORS_MAPPING",
                        "misconception_text": mc_row.get("misconception_text", "Distracteur non mappé à un code CSV"),
                        "scientific_idea": mc_row.get("scientific_idea", ""),
                        "pda_ids": mc_row.get("pda_ids", ""),
                        "uqam_fiche_ids": mc_row.get("uqam_fiche_ids", ""),
                    })

            questions_report.append({
                "question": q,
                "n": n,
                "correct_option": ans,
                "pre_pct": round(pct_pre, 2),
                "post_pct": round(pct_post, 2),
                "gain_pts": round(gain_pts, 2),
                "hake_g": round(hake_g, 3) if hake_g is not None else None,
                "hake_label": hake_label,
                "p_mcnemar": p_mcnemar,
                "cohen_d_item": round(d_item, 3) if d_item is not None else None,
                "transitions": dict(tr),
                "options": q_dist_info,
            })
        else:
            pre_v = [float(a.replace(",", ".")) for _, a, _ in pairs]
            post_v = [float(b.replace(",", ".")) for _, _, b in pairs]
            expected = -1 if q in negatives else 1
            diffs = [b - a for a, b in zip(pre_v, post_v)]
            m_pre = mean(pre_v)
            m_post = mean(post_v)
            g_raw = m_post - m_pre
            d_val = cohen_d_paired(diffs)
            p_t = p_value_paired_t(diffs)
            questions_report.append({
                "question": q,
                "n": n,
                "negative_wording": expected == -1,
                "mean_pre": round(m_pre, 3),
                "mean_post": round(m_post, 3),
                "gain_raw": round(g_raw, 3),
                "favorable_direction": (g_raw * expected) > 0,
                "cohen_d": round(d_val, 3) if d_val is not None else None,
                "p_student_paired": p_t,
            })

    global_stats = {}
    if mode == "qcm" and qnames:
        valid_pids = [pid for pid in paired if student_valid_q[pid] == len(qnames)]
        if valid_pids:
            k_items = len(qnames)
            pre_pcts = [100.0 * student_pre_totals[pid] / k_items for pid in valid_pids]
            post_pcts = [100.0 * student_post_totals[pid] / k_items for pid in valid_pids]
            diffs_pct = [b - a for a, b in zip(pre_pcts, post_pcts)]
            mp_pre = mean(pre_pcts)
            mp_post = mean(post_pcts)
            g_global, g_lab = hake_normalized_change(mp_pre, mp_post)
            global_stats = {
                "n_complete": len(valid_pids),
                "k_items": k_items,
                "mean_pre_pct": round(mp_pre, 2),
                "mean_post_pct": round(mp_post, 2),
                "gain_pts": round(mp_post - mp_pre, 2),
                "hake_g_global": round(g_global, 3) if g_global is not None else None,
                "hake_label_global": g_lab,
                "cohen_d_total_score": round(cohen_d_paired(diffs_pct), 3) if cohen_d_paired(diffs_pct) is not None else None,
                "p_student_total_score": p_value_paired_t(diffs_pct),
            }

    return {
        "n_paired": len(paired),
        "excluded_only_pre": only_pre,
        "excluded_only_post": only_post,
        "mode": mode,
        "global": global_stats,
        "questions": questions_report,
        "resistant_conceptions": resistant_alerts,
    }


def format_markdown_report(res: dict) -> str:
    out = ["# Rapport d'analyse diagnostique pré/post (v2 — Hake, McNemar & Référentiel CSV)", ""]
    out.append(f"- **Répondants appariés (anonymisés Loi 25)** : **{res['n_paired']}**")
    out.append(f"- **Exclus (passation unique)** : {res['excluded_only_pre']} pré seul, {res['excluded_only_post']} post seul")
    if res["n_paired"] <= 30:
        out.append("- **Note petit échantillon (N ≤ 30)** : Privilégier le gain normalisé de Hake `<g>`, le *d* de Cohen sur le score global et la matrice des transitions par distracteur.")
    out.append("")

    if res["mode"] == "qcm":
        gl = res["global"]
        if gl:
            out.append("## 1. Bilan global du questionnaire")
            out.append(f"- **Moyenne pré-test** : {fmt(gl['mean_pre_pct'], 1)} % → **Moyenne post-test** : {fmt(gl['mean_post_pct'], 1)} % (**{fmt(gl['gain_pts'], 1)} pts**)")
            out.append(f"- **Gain normalisé de Hake `<g>`** : **{fmt(gl['hake_g_global'], 3)}** (*{gl['hake_label_global']}*)")
            out.append(f"- **Taille d'effet sur score total (*d* de Cohen apparié)** : **{fmt(gl['cohen_d_total_score'], 2)}** | **Test *t* pairé (score total)** : *p* = {fmt_p(gl['p_student_total_score'])}")
            out.append("")

        out.append("## 2. Synthèse par question (QCM dichotomique)")
        out.append("| Question | n | Pré (%) | Post (%) | Gain (pts) | Hake `<g>` | McNemar exact (*p*) | Résistance même distracteur |")
        out.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for q in res["questions"]:
            tr = q["transitions"]
            res_n = tr.get("conception_resistante", 0)
            out.append(
                f"| **{q['question']}** (cl. {q['correct_option']}) | {q['n']} | {fmt(q['pre_pct'], 1)} % | "
                f"{fmt(q['post_pct'], 1)} % | {fmt(q['gain_pts'], 1)} | **{fmt(q['hake_g'], 2)}** ({q['hake_label']}) | "
                f"{fmt_p(q['p_mcnemar'])} | {res_n} élève(s) |"
            )
        out.append("")

        if res["resistant_conceptions"]:
            out.append("## 3. Conceptions persistantes détectées au post-test (≥ 20 % sur un distracteur)")
            for al in res["resistant_conceptions"]:
                out.append(f"- **{al['question']} — Distracteur {al['option']} ({fmt(al['post_pct'], 1)} % au post-test)** → Code **`{al['misconception_code']}`**")
                out.append(f"  - *Conception identifiée* : {al['misconception_text']}")
                if al["scientific_idea"]:
                    out.append(f"  - *Modèle scientifique cible (PFEQ)* : {al['scientific_idea']}")
                if al["pda_ids"]:
                    out.append(f"  - *Manifestations PDA liées* : `{al['pda_ids']}` | *Études UQAM liées* : `{al['uqam_fiche_ids'] or 'Aucune'}`")
            out.append("")

        out.append("## 4. Détail des distributions et des 5 transitions par question")
        for q in res["questions"]:
            out.append(f"### {q['question']} (Bonne réponse : {q['correct_option']})")
            out.append("| Option | Code conception | Pré (n / %) | Post (n / %) |")
            out.append("|---|---|---:|---:|")
            for op in q["options"]:
                mk = " ✔" if op["is_correct"] else ""
                code_lbl = f"`{op['misconception_code']}`" if op["misconception_code"] else ("*(Cible)*" if op["is_correct"] else "—")
                out.append(f"| **{op['option']}{mk}** | {code_lbl} | {op['pre_n']} ({fmt(op['pre_pct'], 1)} %) | {op['post_n']} ({fmt(op['post_pct'], 1)} %) |")
            tr = q["transitions"]
            out.append("")
            out.append(
                f"- **Transitions individuelles** : Progrès = **{tr.get('progres', 0)}** · "
                f"Acquis stable = **{tr.get('acquis_stable', 0)}** · "
                f"Conception résistante (même distracteur) = **{tr.get('conception_resistante', 0)}** · "
                f"Conception déplacée (autre distracteur) = **{tr.get('conception_deplacee', 0)}** · "
                f"Régression = **{tr.get('regression', 0)}**"
            )
            out.append("")
    else:
        out.append("## Synthèse par énoncé (Échelle Likert)")
        out.append("| Question | n | Moy. pré | Moy. post | Écart | *d* de Cohen | Test *t* pairé (*p*) | Sens favorable ? |")
        out.append("|---|---:|---:|---:|---:|---:|---:|---|")
        for q in res["questions"]:
            neg = " (nég.)" if q["negative_wording"] else ""
            fav = "Oui" if q["favorable_direction"] else "Non / Contraire"
            out.append(
                f"| **{q['question']}**{neg} | {q['n']} | {fmt(q['mean_pre'], 2)} | {fmt(q['mean_post'], 2)} | "
                f"{fmt(q['gain_raw'], 2)} | {fmt(q['cohen_d'], 2)} | {fmt_p(q['p_student_paired'])} | {fav} |"
            )
        out.append("")

    out.append("---")
    out.append("*Rappel méthodologique : Un gain de score sans justification ni transfert ne garantit pas une restructuration conceptuelle durable. Absence de groupe témoin = indice pédagogique, non preuve causale.*")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyse pré/post appariée v2 (Hake, McNemar, Loi 25, CSV).")
    ap.add_argument("csv", type=Path, help="Fichier CSV anonymisé des passations pré/post")
    ap.add_argument("--mode", choices=["qcm", "likert"], default="qcm")
    ap.add_argument("--cle", default="", help='Clé QCM, ex. "Q1=B,Q2=A,Q3=D"')
    ap.add_argument("--distracteurs", default="", help='Mapping distracteurs->codes CSV, ex. "Q1:A=QCM010,C=QCM011;Q2:B=PTM010"')
    ap.add_argument("--negatives", default="", help='Questions négatives Likert, ex. "Q1,Q6"')
    ap.add_argument("--json", action="store_true", help="Sortie JSON structurée")
    args = ap.parse_args()

    try:
        res = analyze_dataset(
            csv_path=args.csv,
            mode=args.mode,
            cle_str=args.cle,
            negatives_str=args.negatives,
            distracteurs_str=args.distracteurs,
        )
    except ValueError as err:
        sys.stderr.write(f"Erreur : {err}\n")
        sys.exit(2)

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(format_markdown_report(res))


if __name__ == "__main__":
    main()
