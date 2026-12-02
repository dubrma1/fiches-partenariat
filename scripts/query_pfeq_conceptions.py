#!/usr/bin/env python3
"""
Moteur CLI déterministe de requête RAG sur l'entrepôt CSV (Zéro Hallucination / Zéro Comblement des trous).
Utilisé par les 4 compétences locales (Sec. 1 à Sec. 5 — 10 programmes MEQ) :
- ST-1e, ST-2e, ST-3e, ST-4e, STE-4e, ATS-3e, ATS-4e, SE-4e, Chimie, Physique

Exemples d'utilisation :
  python3 scripts/query_pfeq_conceptions.py dossier --prog ST-4e --q "concentration"
  python3 scripts/query_pfeq_conceptions.py dossier --prog Physique --q "inertie force"
  python3 scripts/query_pfeq_conceptions.py code --id PP-04
  python3 scripts/query_pfeq_conceptions.py code --id GM-01
  python3 scripts/query_pfeq_conceptions.py bases
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parent / "data"
SRC_PDA_DIR = DATA_DIR / "sources_bscs_pda"

VALID_PROGS = {
    "ST-1e", "ST-2e", "ST-3e", "ST-4e", "STE-4e",
    "ATS-3e", "ATS-4e", "SE-4e", "Chimie", "Physique"
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def load_csv(path: Path, delim: str = ";") -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def score_match(text: str, query_tokens: list[str]) -> int:
    nt = norm(text)
    return sum(1 for tk in query_tokens if tk in nt)


def cmd_bases() -> str:
    bases = load_csv(DATA_DIR / "repertoire_bases_inventaires_conceptions.csv")
    lines = ["# Répertoire des Bases de Données et Inventaires Internationaux de Conceptions", ""]
    for b in bases:
        extra = f" | URLs compl. : {b['urls_complementaires']}" if b["urls_complementaires"] else ""
        lines.append(
            f"- **`{b['id_ressource']}` — {b['nom_base_inventaire']}**\n"
            f"  - *Domaines* : {b['domaines_couverts']} | *Niveaux* : {b['niveaux_cibles']}\n"
            f"  - *Intérêt principal* : {b['interet_principal']}\n"
            f"  - *Statut local* : `{b['statut_entrepot']}` | *URL* : {b['url_principale']}{extra}"
        )
    return "\n".join(lines)


def cmd_code(code_or_id: str) -> dict:
    cid = code_or_id.strip()
    if cid.upper().startswith("PDA-"):
        long_rows = [r for r in load_csv(SRC_PDA_DIR / "pfeq_pda_reference_science_secondaire.csv") if r["id_manifestation"].lower() == cid.lower()]
        liens = [r for r in load_csv(DATA_DIR / "conceptions_x_pfeq_pda_liens.csv") if r["id_manifestation"].lower() == cid.lower()]
        fiches = [r for r in load_csv(DATA_DIR / "partenariat_uqam_fiches.csv") if cid.lower() in r["pda_ids"].lower()]
        return {"id_manifestation": cid, "progression_pda": long_rows, "conceptions_liees": liens, "fiches_uqam": fiches}
    if cid.upper().startswith("P2"):
        fiches = [r for r in load_csv(DATA_DIR / "partenariat_uqam_fiches.csv") if r["id_fiche"].upper() == cid.upper()]
        return {"fiche_uqam": fiches[0] if fiches else None}
    concs = [r for r in load_csv(DATA_DIR / "conceptions_unifiees_fr.csv") if r["misconception_code"].upper() == cid.upper()]
    if concs:
        row = concs[0]
        if row["statut_ancrage_pfeq"] in ("HORS_PFEQ_SEC", "TRANSVERSAL_NON_PRESCRIT"):
            row["_avertissement_deterministe"] = (
                "ATTENTION : Cet item est classé " + row["statut_ancrage_pfeq"]
                + " (aucun concept prescrit correspondant dans la PDA secondaire). Ne JAMAIS inventer de code PFEQ."
            )
        return {"conception_ou_p_prim": row}
    return {"conception_ou_p_prim": None}


def cmd_dossier(prog: str, query: str, limit: int = 8, include_hors_pfeq: bool = False) -> str:
    q_tokens = [w for w in norm(query).split() if len(w) >= 2]
    pda_long = load_csv(SRC_PDA_DIR / "pfeq_pda_reference_science_secondaire.csv")
    conceptions = load_csv(DATA_DIR / "conceptions_unifiees_fr.csv")
    fiches = load_csv(DATA_DIR / "partenariat_uqam_fiches.csv")
    epreuves = load_csv(DATA_DIR / "epreuves_difficulte_qc.csv")

    # 1. Manifestations PDA du programme (incluant Planifié, Maîtrisé ET Réutilisé)
    pda_matches = []
    for r in pda_long:
        if prog and r["programme"] != prog:
            continue
        hay = f"{r['section_programme']} {r['categorie_concept']} {r['concept_prescrit']} {r['manifestation']} {r['tags_thematiques']}"
        sc = score_match(hay, q_tokens) if q_tokens else 1
        if sc > 0:
            if any(tk in norm(r["concept_prescrit"]) for tk in q_tokens):
                sc += 3
            pda_matches.append((sc, r))
    pda_matches.sort(key=lambda x: (-x[0], x[1]["numero_item_pfeq"]))
    top_pda = [r for _, r in pda_matches[:limit]]
    matched_pda_ids = {r["id_manifestation"] for r in top_pda}

    # 2. Conceptions & P-prims liés (BSCS + QC_EXT + df1/df2)
    mc_matches = []
    hors_pfeq_hits = []
    for m in conceptions:
        st_pfeq = m["statut_ancrage_pfeq"]
        m_progs = set(m["programmes_pfeq"].split(";")) if m["programmes_pfeq"] else set()
        m_pdas = set(m["pda_ids"].split(";")) if m["pda_ids"] else set()
        hay = " ".join([
            m["nom_concept_ou_p_prim"], m["topic"], m["mecanisme_cognitif"],
            m["misconception_text"], m["scientific_idea"], m["piste_didactique_productive"]
        ])
        sc = score_match(hay, q_tokens) if q_tokens else 0

        if st_pfeq in ("HORS_PFEQ_SEC", "TRANSVERSAL_NON_PRESCRIT"):
            if sc > 0:
                hors_pfeq_hits.append((sc, m))
            if not include_hors_pfeq and prog:
                continue

        if prog and m_progs and prog not in m_progs:
            continue
        if m_pdas & matched_pda_ids:
            sc += 4
        if m["source_referentiel"] in ("QC_EXT", "DF1_PPRIMS", "DF2_GENIE_CHIMIE_BIO") and sc > 0:
            sc += 1
        if sc > 0:
            mc_matches.append((sc, int(m["nb_fiches_uqam"] or 0), m))

    mc_matches.sort(key=lambda x: (-x[0], -x[1]))
    top_mc = [m for _, _, m in mc_matches[:limit]]
    matched_mc_codes = {m["misconception_code"] for m in top_mc}

    # 3. Études empiriques UQAM pertinentes
    matched_univs = {r["univers"] for r in top_pda}
    f_matches = []
    for f in fiches:
        f_pdas = set(f["pda_ids"].split(";")) if f["pda_ids"] else set()
        f_mcs = set(f["conceptions_codes"].split(";")) if f["conceptions_codes"] else set()
        f_univs = set(f["univers_pfeq"].split(";")) if f["univers_pfeq"] else set()
        f_progs_compat = set(f["programmes_compatibles_pda"].split(";")) if f["programmes_compatibles_pda"] else set()
        if matched_univs and not (f_univs & matched_univs) and not (f_pdas & matched_pda_ids):
            continue
        if prog and f_progs_compat and prog not in f_progs_compat and not (f_mcs & matched_mc_codes):
            continue
        hay = f"{f['titre']} {f['concepts_mots_cles_origine']} {f['resume_court']}"
        sc = score_match(hay, q_tokens) if q_tokens else 0
        if f_pdas & matched_pda_ids:
            sc += 4
        if f_mcs & matched_mc_codes:
            sc += 4
        if sc > 0:
            f_matches.append((sc, f))
    f_matches.sort(key=lambda x: (-x[0], x[1]["annee_colloque"]))
    top_fiches = [f for _, f in f_matches[:5]]

    # 4. Difficulté épreuves CSSPI
    ep_matches = [
        e for e in epreuves
        if (not prog or e["programme"] == prog)
        and (e["id_manifestation"] in matched_pda_ids or score_match(f"{e['titre_concept']} {e['cible_pda_brute']}", q_tokens) > 0)
    ][:5]

    lines = [f"# Dossier RAG Déterministe — Programme : `{prog or 'TOUS'}` | Requête : « {query} »", ""]
    lines.append("## 1. Manifestations officielles de la PDA (MEQ)")
    if not top_pda:
        lines.append("- *Aucune manifestation trouvée dans la PDA pour ce programme et cette requête → **NE PAS INVENTER DE CODE PFEQ** (notion hors programme du niveau ou collégiale).*")
    else:
        for r in top_pda:
            pre = f" | Préalable : `{r['concept_prealable']}`" if r["concept_prealable"] else ""
            lines.append(
                f"- **`{r['id_manifestation']}`** (`{r['numero_item_pfeq']}`) — **{r['statut_progression']}** ({r['specificite_parcours']}{pre})\n"
                f"  - *{r['univers']} > {r['section_programme']} > {r['concept_prescrit']}* (Bloom : `{r['bloom_niveau']}`, Source : `{r['sources_tracabilite']}`)\n"
                f"  - Libellé exact : « {r['manifestation']} »"
            )
    lines.append("")

    lines.append("## 2. Conceptions, P-prims & Heuristiques ancrés au programme (BSCS + QC + df1/df2)")
    if not top_mc:
        lines.append("- *Aucune entrée ancrée à ce programme dans `conceptions_unifiees_fr.csv` → ne pas combler le trou par hallucination.*")
    else:
        for m in top_mc:
            diff = f" | Épreuves QC : **{m['difficulte_epreuves_qc']}**" if m["difficulte_epreuves_qc"] else ""
            gb = f" | Repère : `{m['grade_bands']}`" if m["grade_bands"] else ""
            nom_p = f" **{m['nom_concept_ou_p_prim']}** —" if m["nom_concept_ou_p_prim"] else ""
            lines.append(
                f"- **`{m['misconception_code']}`** ({m['type_ressource_cognitive']} · `{m['statut_ancrage_pfeq']}` — *{m['topic']}*{gb}{diff}){nom_p}\n"
                f"  - **Manifestation / Conception** : {m['misconception_text']}"
            )
            if m["mecanisme_cognitif"]:
                lines.append(f"  - **Mécanisme cognitif** : {m['mecanisme_cognitif']}")
            if m["scientific_idea"]:
                lines.append(f"  - **Modèle scientifique cible (PFEQ)** : {m['scientific_idea']}")
            if m["piste_didactique_productive"]:
                lines.append(f"  - **Levier didactique (recherche)** : {m['piste_didactique_productive']}")
            lines.append(
                f"  - **PDA liées** : `{m['pda_ids'] or 'VIDE (hors PFEQ sec. / transversal)'}` | "
                f"**Réf.** : {m['reference_bibliographique']}"
            )
    lines.append("")

    if hors_pfeq_hits and prog:
        hors_pfeq_hits.sort(key=lambda x: -x[0])
        lines.append("## 2b. Entrées scientifiques apparentées MAIS Hors PFEQ Secondaire / Transversales (Champs PDA laissés vides)")
        for _, hm in hors_pfeq_hits[:3]:
            lines.append(
                f"- **`{hm['misconception_code']}`** (`{hm['statut_ancrage_pfeq']}` — {hm['nom_concept_ou_p_prim'] or hm['topic']}) : "
                f"{hm['misconception_text']} *(Réf. : {hm['reference_bibliographique']} — Ne pas présenter comme prescrit au PFEQ secondaire)*"
            )
        lines.append("")

    if ep_matches:
        lines.append("## 3. Indice de difficulté aux épreuves québécoises (CSSPI)")
        for e in ep_matches:
            lines.append(
                f"- **`{e['id_epreuve_concept']}`** (`{e['programme']}`, **{e['niveau_difficulte_qc']}**, Bloom : `{e['bloom_niveau']}`) : {e['titre_concept']}\n"
                f"  - *Piste d'activité documentée* : {e['piste_activite_nettoyee']}"
            )
        lines.append("")

    lines.append("## 4. Preuves empiriques de terrain (Partenariat UQAM)")
    if not top_fiches:
        lines.append("- *Aucune étude du Partenariat UQAM directement rattachée.*")
    else:
        for f in top_fiches:
            lines.append(
                f"- **`{f['id_fiche']}`** ({f['annee_colloque']}, `{f['programmes_pfeq']}`, *{f['devis_methodologique_corrige']}*, Source : `{f['statut_fiabilite_source']}`)\n"
                f"  - **{f['titre']}** ({f['auteurs']}, {f['milieu_scolaire']})\n"
                f"  - *Stratégies* : `{f['strategies_mises_en_oeuvre'] or 'aucune'}` | *Persistance* : `{f['persistance_globale']}`\n"
                f"  - *Résultat clé* : {f['resultat_cle']}"
            )

    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Requête déterministe sur l'entrepôt CSV PFEQ × BSCS × P-prims × UQAM.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_dos = sub.add_parser("dossier", help="Dossier complet PDA + Conceptions/P-prims + Études UQAM")
    p_dos.add_argument("--prog", default="", help=f"Programme MEQ parmi : {', '.join(sorted(VALID_PROGS))}")
    p_dos.add_argument("--q", required=True, help="Mots-clés du concept ou phénomène")
    p_dos.add_argument("--limit", type=int, default=8)
    p_dos.add_argument("--include-hors-pfeq", action="store_true", help="Inclure les items collégiaux/transversaux dans la liste principale")

    p_code = sub.add_parser("code", help="Inspecter un identifiant exact (PDA-xxx, QCM010, PP-04, GM-01, PTM005, P2526-38)")
    p_code.add_argument("--id", required=True)

    sub.add_parser("bases", help="Afficher le répertoire des 7 bases de données et inventaires internationaux")

    args = ap.parse_args()
    if args.cmd == "dossier":
        if args.prog and args.prog not in VALID_PROGS:
            raise SystemExit(f"Programme invalide '{args.prog}'. Valeurs admises : {sorted(VALID_PROGS)}")
        print(cmd_dossier(args.prog, args.q, args.limit, args.include_hors_pfeq))
    elif args.cmd == "code":
        print(json.dumps(cmd_code(args.id), ensure_ascii=False, indent=2))
    elif args.cmd == "bases":
        print(cmd_bases())


if __name__ == "__main__":
    main()
