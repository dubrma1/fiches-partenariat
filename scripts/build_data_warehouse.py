#!/usr/bin/env python3
"""
Pipeline déterministe de construction de l'entrepôt de données CSV (Single Source of Truth)
et du bundle hors ligne JS pour fiches-partenariat (RÉCIT-MST / UQAM × BSCS × P-prims/CI × PDA PFEQ).

PRINCIPES D'INTÉGRITÉ SCIENTIFIQUE ET ÉPISTÉMIQUE :
1. Garde-fou BSCS : Ne lit ni ne modifie jamais ../BSCS-Assessment (travaille uniquement sur les copies locales).
2. Abstention épistémique stricte (Zéro comblement des trous) :
   - Lorsqu'un item (ex. statique des couples purs GM-01, contraintes obliques GM-06, CIR GM-10,
     charges formelles CH-11, succession écologique BIO-09, p-prims transversaux PP-18/33) n'appartient
     pas à un concept prescrit de la PDA secondaire du MEQ, ses colonnes pda_ids, concepts_prescrits_pda
     et programmes_pfeq restent STRICTEMENT VIDES ("").
   - Lorsqu'une fiche UQAM ne porte que sur des attitudes/représentations sociales exclues (ex. V-034..038),
     conceptions_codes reste STRICTEMENT VIDE ("") sans aucun fallback lexical forcé.
3. Conservation intégrale des références bibliographiques et du répertoire des 7 bases internationales.
"""
from __future__ import annotations

import csv
import json
import math
import re
import shutil
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from bs4 import BeautifulSoup

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DATA_DIR = ROOT_DIR / "data"
SRC_BSCS_DIR = DATA_DIR / "sources_bscs_pda"
SRC_PPRIMS_DIR = DATA_DIR / "sources_p_prims"
APP_DIR = ROOT_DIR / "app-partenariat"
GEM_DIR = ROOT_DIR / "export-gem-gemini-web"

sys.path.insert(0, str(SCRIPT_DIR))
from curated_taxonomy_qc import (
    EXCLUDED_RECIT_CONCS,
    BSCS_DIRECT_MAP,
    QC_EXTENSION_SPECS,
    ORPHAN_FICHE_REPAIRS,
)
from curated_p_prims_et_inventaires import (
    REPERTOIRE_BASES_INVENTAIRES,
    DF1_DF2_DEDUP_MERGES,
    STRICT_DF1_DF2_PDA_MAP,
)

PROG_ORDER = [
    "ST-1e", "ST-2e", "ST-3e", "ST-4e", "STE-4e",
    "ATS-3e", "ATS-4e", "SE-4e", "Chimie", "Physique"
]
PROG_RANK = {p: i for i, p in enumerate(PROG_ORDER)}

STOPWORDS = {
    "les", "des", "une", "dans", "par", "pour", "sur", "que", "qui", "est", "sont",
    "pas", "plus", "aux", "avec", "son", "ses", "ces", "comme", "tout", "tous", "meme",
    "sans", "peut", "etre", "fait", "faire", "leur", "leurs", "mais", "entre", "lors",
    "cette", "cet", "aussi", "ainsi", "dont", "vers", "sous", "tres", "peu", "avoir",
    "autres", "autre", "deux", "trois", "selon", "chez", "elle", "elles", "ils", "nous",
    "vous", "notre", "eleve", "eleves", "croire", "croit", "pense", "penser", "confondre",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokenize(s: str) -> list[str]:
    return [w for w in norm(s).split() if len(w) > 2 and w not in STOPWORDS]


def write_csv_semicolon(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            clean_r = {}
            for k in fieldnames:
                val = r.get(k, "")
                if val is None:
                    val = ""
                clean_r[k] = re.sub(r"[\r\n]+", " ", str(val)).strip()
            w.writerow(clean_r)


def decode_viewsource_html(viewsource_path: Path) -> str:
    with open(viewsource_path, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.find("body", id="viewsource")
    return body.get_text() if body is not None else raw


def extract_bscs_citation(mc_text: str) -> str:
    """Extrait la référence bibliographique finale entre parenthèses d'un énoncé BSCS si présente."""
    m = re.search(r"\(([^()]+(?:\d{4}|s\.\s*d\.)[^()]*)\)\.?\s*$", (mc_text or "").strip())
    return m.group(1).strip() if m else "AAAS Project 2061 / BSCS Science Assessment"


def map_fiche_programs(niv_str: str, disc_str: str) -> list[str]:
    nivs = set((niv_str or "").split())
    discs = set((disc_str or "").split())
    progs = set()
    if "sec1" in nivs:
        progs.add("ST-1e")
    if "sec2" in nivs:
        progs.add("ST-2e")
    if "sec3" in nivs:
        if "ATS" in discs:
            progs.add("ATS-3e")
        if "ST" in discs or not discs:
            progs.add("ST-3e")
    if "sec4" in nivs:
        if "ST" in discs:
            progs.add("ST-4e")
        if "STE" in discs:
            progs.add("STE-4e")
        if "ATS" in discs:
            progs.add("ATS-4e")
        if "SE" in discs:
            progs.add("SE-4e")
        if not (discs & {"ST", "STE", "ATS", "SE"}):
            progs.add("ST-4e")
    if "sec5" in nivs or "chimie" in discs or "physique" in discs:
        if "chimie" in discs:
            progs.add("Chimie")
        if "physique" in discs:
            progs.add("Physique")
    return sorted(progs, key=lambda p: PROG_RANK.get(p, 99))


def classify_devis(raw_type: str, type_recherche_txt: str, devis_txt: str) -> str:
    if raw_type == "diag":
        return "Diagnostique"
    if raw_type == "rd":
        return "Recherche-développement"
    if raw_type == "np":
        return "Non précisé"
    combined = norm(f"{type_recherche_txt} {devis_txt}")
    no_control_markers = [
        "sans groupe temoin", "aucun groupe temoin", "pas de groupe temoin",
        "un seul groupe", "une seule sequence", "une seule approche",
        "un seul traitement", "sur les memes eleves", "trois mesures",
    ]
    true_inter_markers = [
        "groupe controle", "groupe test", "groupes actifs groupes temoins",
        "groupe experimental poe", "groupe experimental 2025", "avec groupe temoin",
        "deux paires de groupes", "une methode d enseignement par groupe",
        "ordre inverse selon le groupe", "en mode individuel 1 groupe ou en mode dialogique",
        "equipes homogenes et heterogenes", "equipes mixtes feminines ou masculines",
        "deux sequences differentes", "deux modalites",
    ]
    if any(m in combined for m in true_inter_markers):
        return "Quasi-expérimental comparatif (inter-groupes)"
    if any(m in combined for m in no_control_markers):
        return "Pré-expérimental (pré/post sans groupe témoin)"
    if re.search(r"\bgroupe(s)?\s+(temoin|controle|experimental)\b", combined) and "sans groupe" not in combined:
        return "Quasi-expérimental comparatif (inter-groupes)"
    if "compar" in norm(devis_txt) and ("groupe" in combined or "cohorte" in combined or "equipe" in combined):
        return "Quasi-expérimental comparatif (inter-groupes)"
    return "Pré-expérimental (pré/post sans groupe témoin)"


def classify_source_reliability(src_txt: str) -> str:
    s = norm(src_txt)
    if "rapport" in s:
        return "Rapport écrit + présentation"
    if "diapositive" in s and "aucun titre de diapositive" not in s:
        return "Vidéo + diapositives (sous-titres auto)"
    return "Sous-titres auto seuls (à valider)"


def parse_n_eleves(eff_txt: str) -> str:
    s = (eff_txt or "").strip()
    if not s or "non rapport" in s.lower() or "non précis" in s.lower():
        return ""
    m = re.search(r"\b(\d{1,4})\b", s)
    return m.group(1) if m else ""


class PdaMatcher:
    """Appariement déterministe strict (seuil élevé, zéro fallback faible) sur les 810 manifestations PDA."""

    def __init__(self, maitre_rows: list[dict], long_rows: list[dict]):
        self.maitre = {r["id_manifestation"]: r for r in maitre_rows}
        self.progs_by_id: dict[str, set[str]] = defaultdict(set)
        self.nums_by_id: dict[str, list[str]] = defaultdict(list)
        self.long_by_id: dict[str, list[dict]] = defaultdict(list)
        for lr in long_rows:
            pid = lr["id_manifestation"]
            self.progs_by_id[pid].add(lr["programme"])
            self.long_by_id[pid].append(lr)
            if lr["numero_item_pfeq"] and lr["numero_item_pfeq"] not in self.nums_by_id[pid]:
                self.nums_by_id[pid].append(lr["numero_item_pfeq"])

        self.doc_tokens: dict[str, Counter] = {}
        self.doc_phrases: dict[str, str] = {}
        df = Counter()
        for pid, r in self.maitre.items():
            weighted_text = " ".join([
                (r["concept_prescrit"] + " ") * 4,
                (r["tags_thematiques"].replace("|", " ") + " ") * 3,
                (r["categorie_concept"] + " ") * 2,
                r["section_programme"],
                r["manifestation"],
            ])
            cnt = Counter(tokenize(weighted_text))
            self.doc_tokens[pid] = cnt
            for w in cnt:
                df[w] += 1
            self.doc_phrases[pid] = norm(" ".join([
                r["section_programme"], r["categorie_concept"], r["concept_prescrit"],
                r["tags_thematiques"].replace("|", " "), r["manifestation"],
            ]))

        n_docs = max(len(self.maitre), 1)
        self.idf = {w: math.log(1.0 + n_docs / (1.0 + c)) for w, c in df.items()}

    def search(
        self,
        query_text: str,
        key_phrases: list[str] | None = None,
        univers_allowed: set[str] | None = None,
        progs_allowed: set[str] | None = None,
        top_k: int = 3,
        min_score: float = 3.2,
    ) -> list[tuple[str, float]]:
        q_toks = Counter(tokenize(query_text))
        phrases = [norm(p) for p in (key_phrases or []) if norm(p)]
        results = []

        for pid, r in self.maitre.items():
            if univers_allowed and r["univers"] not in univers_allowed:
                continue
            if progs_allowed and not (self.progs_by_id[pid] & progs_allowed):
                continue

            dtoks = self.doc_tokens[pid]
            score = 0.0
            for w, qw in q_toks.items():
                if w in dtoks:
                    score += self.idf.get(w, 1.0) * min(dtoks[w], 5) * min(qw, 2) * 0.45

            dphrase = self.doc_phrases[pid]
            c_prescrit = norm(r["concept_prescrit"])
            for ph in phrases:
                if ph == c_prescrit and c_prescrit:
                    score += 6.5
                elif c_prescrit and (ph in c_prescrit or (len(c_prescrit) > 3 and c_prescrit in ph)):
                    score += 4.5
                elif ph in dphrase:
                    score += 3.0

            if score >= min_score:
                results.append((pid, round(score, 3)))

        results.sort(key=lambda x: -x[1])
        return results[:top_k]

    def build_link_row(
        self,
        mc_code: str,
        pid: str,
        type_lien: str,
        confiance: float,
        statut_pfeq: str,
        justif: str,
        domain_label: str,
        topic_label: str,
        mc_text: str,
        gb_label: str,
        src_ref: str,
    ) -> dict:
        m_row = self.maitre[pid]
        progs_sorted = sorted(self.progs_by_id[pid], key=lambda p: PROG_RANK.get(p, 99))
        return {
            "misconception_code": mc_code,
            "id_manifestation": pid,
            "type_lien": type_lien,
            "confiance": f"{confiance:.2f}",
            "statut_pfeq": statut_pfeq,
            "justification_courte": justif,
            "programmes_pfeq": ";".join(progs_sorted),
            "niveaux_statuts_pfeq": " | ".join(
                f"{lr['programme']}:{lr['statut_progression'].split()[0]}"
                for lr in self.long_by_id[pid]
            ),
            "univers_pda": m_row["univers"],
            "section_programme": m_row["section_programme"],
            "concept_prescrit": m_row["concept_prescrit"],
            "manifestation_pda": m_row["manifestation"],
            "bloom_niveau": m_row["bloom_niveau"],
            "domain_bscs": domain_label,
            "topic_bscs": topic_label,
            "misconception_fr": mc_text,
            "grade_bands_fr": gb_label,
            "source_referentiel": src_ref,
        }


def clean_csspi_activity(text: str) -> str:
    if not text:
        return ""
    text = re.split(r"\s+Changement chimique\s*/\s*changement physique\s+Activité\s*:", text)[0]
    text = re.split(r"\s+Activité\s*:\s*[“\"«]Cartes d[’']identité", text)[0]
    return text.strip()


def map_csspi_univers(u_raw: str) -> str:
    u = norm(u_raw)
    if "materiel" in u:
        return "Univers matériel"
    if "vivant" in u:
        return "Univers vivant"
    if "terre" in u or "espace" in u:
        return "Terre et espace"
    if "technolog" in u:
        return "Univers technologique"
    return "Univers matériel"


def map_csspi_prog(niv_raw: str, seq_raw: str) -> str:
    n = norm(niv_raw)
    s = seq_raw.strip().upper()
    for d in ("1", "2", "3", "4"):
        if d in n:
            return f"{s}-{d}e"
    return f"{s}-1e"


def map_csspi_bloom(b_raw: str) -> str:
    b = norm(b_raw)
    if "memor" in b or "connaiss" in b:
        return "Mémoriser"
    if "comprehens" in b or "comprend" in b:
        return "Comprendre"
    if "applic" in b or "appliqu" in b:
        return "Appliquer"
    if "analys" in b:
        return "Analyser"
    if "evalu" in b:
        return "Évaluer"
    return "Comprendre"


def parse_prev_pct(gb: str) -> tuple[float | None, float | None, float]:
    s = gb or ""
    g68 = None
    g912 = None
    m1 = re.search(r"6e\s*année\s*[–-]\s*2e\s*sec\.?\s*:\s*(\d+(?:[.,]\d+)?)\s*%", s, re.I)
    if m1:
        g68 = float(m1.group(1).replace(",", "."))
    m2 = re.search(r"3e\s*[–-]\s*5e\s*sec\.?(?:\s*/\s*Cégep)?\s*:\s*(\d+(?:[.,]\d+)?)\s*%", s, re.I)
    if m2:
        g912 = float(m2.group(1).replace(",", "."))
    vals = [v for v in (g68, g912) if v is not None]
    return g68, g912, (max(vals) if vals else 0.0)


def main() -> None:
    print("[1/7] Chargement des sources BSCS, PDA, df1 (P-prims) et df2 (Génie/Chimie/Bio)...")
    with open(SRC_BSCS_DIR / "pda_manifestations_maitre.csv", encoding="utf-8-sig", newline="") as f:
        maitre_rows = list(csv.DictReader(f, delimiter=";"))
    with open(SRC_BSCS_DIR / "pfeq_pda_reference_science_secondaire.csv", encoding="utf-8-sig", newline="") as f:
        long_rows = list(csv.DictReader(f, delimiter=";"))
    with open(SRC_BSCS_DIR / "bscs_misconceptions_db_fr.csv", encoding="utf-8-sig", newline="") as f:
        bscs_rows = list(csv.DictReader(f))
    with open(SRC_BSCS_DIR / "bscs_x_pfeq_pda_liens.csv", encoding="utf-8-sig", newline="") as f:
        bscs_links = list(csv.DictReader(f, delimiter=";"))
    with open(SRC_BSCS_DIR / "bscs_x_pfeq_pda_resume_656.csv", encoding="utf-8-sig", newline="") as f:
        bscs_resume_by_code = {r["misconception_code"]: r for r in csv.DictReader(f, delimiter=";")}

    SRC_PPRIMS_DIR.mkdir(parents=True, exist_ok=True)
    for fn in ("df1_p_prims_referentiel_general.csv", "df2_p_prims_conceptions_genie_chimie_bio.csv"):
        src_root = ROOT_DIR / fn
        if src_root.exists():
            (SRC_PPRIMS_DIR / fn).write_bytes(src_root.read_bytes())

    with open(SRC_PPRIMS_DIR / "df1_p_prims_referentiel_general.csv", encoding="utf-8-sig", newline="") as f:
        df1_rows = list(csv.DictReader(f))
    with open(SRC_PPRIMS_DIR / "df2_p_prims_conceptions_genie_chimie_bio.csv", encoding="utf-8-sig", newline="") as f:
        df2_rows = list(csv.DictReader(f))

    matcher = PdaMatcher(maitre_rows, long_rows)
    bscs_by_code = {r["misconception_code"]: r for r in bscs_rows}

    # Journaliser les 7 grandes bases et inventaires à explorer
    write_csv_semicolon(
        DATA_DIR / "repertoire_bases_inventaires_conceptions.csv",
        ["id_ressource", "nom_base_inventaire", "domaines_couverts", "niveaux_cibles",
         "interet_principal", "url_principale", "urls_complementaires", "statut_entrepot"],
        REPERTOIRE_BASES_INVENTAIRES,
    )

    print("[2/7] Décodage du HTML source fiches-partenariat et alignement des 170 items RÉCIT...")
    orig_html = decode_viewsource_html(ROOT_DIR / "https___recitmst.qc.ca_fiches-partenariat.html")
    soup = BeautifulSoup(orig_html, "html.parser")

    raw_recit_concs = {}
    for li in soup.select("#c-view li.conc"):
        cid = li.get("data-conc", "").strip()
        cf = li.select_one(".conc-f").get_text(" ", strip=True)
        grp = li.find_parent("details", class_="c-group").select_one(".c-group-nom").get_text(" ", strip=True)
        univ = li.find_parent("section", class_="c-univ").get("data-univers", "")
        fids = [x.get("data-fiche", "").strip() for x in li.select(".conc-fiche") if x.get("data-fiche")]
        origs = [o.get_text(" ", strip=True) for o in li.select(".conc-orig li")]
        raw_recit_concs[cid] = {
            "id": cid, "univ": univ, "group": grp, "text": cf,
            "fiches": fids, "origs": origs,
        }

    recit_to_canonical: dict[str, list[str]] = {}
    excluded_rows = []
    mapping_rows = []

    for cid, reason_tuple in EXCLUDED_RECIT_CONCS.items():
        rc = raw_recit_concs[cid]
        excluded_rows.append({
            "recit_id": cid,
            "univers_origine": rc["univ"],
            "groupe_origine": rc["group"],
            "enonce_origine": rc["text"],
            "fiches_liees": "|".join(rc["fiches"]),
            "categorie_exclusion": reason_tuple[0],
            "justification_didactique": reason_tuple[1],
        })
        mapping_rows.append({
            "recit_id": cid,
            "statut_alignement": "EXCLU_NON_CONCEPTION",
            "codes_canoniques": "",
            "source_cible": "Journal conceptions_exclues_audit.csv",
            "enonce_origine": rc["text"],
        })

    for cid, bcodes in BSCS_DIRECT_MAP.items():
        recit_to_canonical[cid] = list(bcodes)
        rc = raw_recit_concs[cid]
        mapping_rows.append({
            "recit_id": cid,
            "statut_alignement": "FUSION_BSCS_EXISTANT",
            "codes_canoniques": "|".join(bcodes),
            "source_cible": "bscs_misconceptions_db_fr.csv",
            "enonce_origine": rc["text"],
        })

    print("[3/7] Construction de qc_misconceptions_ext.csv et croisement strict df1 + df2...")
    qc_ext_rows = []
    qc_pda_links = []

    for (qc_code, domain_pfeq, topic, sci_idea, mc_text, recit_ids, pda_kw, grade_qc) in QC_EXTENSION_SPECS:
        linked_fiches = []
        for rid in recit_ids:
            recit_to_canonical[rid] = [qc_code]
            rc = raw_recit_concs[rid]
            for fid in rc["fiches"]:
                if fid not in linked_fiches:
                    linked_fiches.append(fid)
            mapping_rows.append({
                "recit_id": rid,
                "statut_alignement": "CONSOLIDE_EXTENSION_QC",
                "codes_canoniques": qc_code,
                "source_cible": "qc_misconceptions_ext.csv",
                "enonce_origine": rc["text"],
            })

        u_allow = None if domain_pfeq == "Nature des sciences" else {domain_pfeq}
        matches = matcher.search(
            query_text=f"{topic} {' '.join(pda_kw)} {sci_idea} {mc_text}",
            key_phrases=pda_kw,
            univers_allowed=u_allow,
            top_k=4,
            min_score=2.8,
        )

        qc_ext_rows.append({
            "misconception_code": qc_code,
            "domain": domain_pfeq,
            "topic": topic,
            "subtopic": sci_idea,
            "misconception_text": mc_text,
            "scientific_idea": sci_idea,
            "grade_bands": grade_qc,
            "recit_legacy_ids": "|".join(recit_ids),
            "linked_fiche_ids": "|".join(linked_fiches),
            "source_tracabilite": "Partenariat UQAM / Épreuves CSSPI-RÉCIT (Québec)",
        })

        for rank_idx, (pid, sc) in enumerate(matches):
            m_row = matcher.maitre[pid]
            conf = round(min(0.95, 0.72 + min(sc, 11.0) * 0.02), 2)
            qc_pda_links.append(matcher.build_link_row(
                mc_code=qc_code,
                pid=pid,
                type_lien="DIRECT" if rank_idx < 2 else "CONCEPT_VOISIN",
                confiance=conf,
                statut_pfeq="COUVERT",
                justif=f"Ancrage québécois ({topic}) sur le concept prescrit « {m_row['concept_prescrit']} ».",
                domain_label=domain_pfeq,
                topic_label=topic,
                mc_text=mc_text,
                gb_label=grade_qc,
                src_ref="QC_EXT",
            ))

    # Préparer les enrichissements de doublons df1/df2 (GM-08, GM-09, CH-06, CH-07)
    dedup_audit_rows = []
    extra_ref_by_target: dict[str, list[str]] = defaultdict(list)
    extra_url_by_target: dict[str, list[str]] = defaultdict(list)
    merged_from_by_target: dict[str, list[str]] = defaultdict(list)
    df2_by_id = {r["id_entree"]: r for r in df2_rows}

    for dup_id, (targets, justif, extra_ref, extra_url) in DF1_DF2_DEDUP_MERGES.items():
        drow = df2_by_id[dup_id]
        dedup_audit_rows.append({
            "id_doublon_source": dup_id,
            "fichier_source": "df2_p_prims_conceptions_genie_chimie_bio.csv",
            "nom_source": drow["nom_concept_ou_p_prim"],
            "codes_canoniques_cibles": ";".join(targets),
            "justification_fusion": justif,
            "reference_conservee": extra_ref,
            "url_conservee": extra_url,
        })
        for tcode in targets:
            merged_from_by_target[tcode].append(dup_id)
            if extra_ref not in extra_ref_by_target[tcode]:
                extra_ref_by_target[tcode].append(extra_ref)
            if extra_url and extra_url not in extra_url_by_target[tcode]:
                extra_url_by_target[tcode].append(extra_url)

    write_csv_semicolon(
        DATA_DIR / "deduplication_df1_df2_audit.csv",
        ["id_doublon_source", "fichier_source", "nom_source", "codes_canoniques_cibles",
         "justification_fusion", "reference_conservee", "url_conservee"],
        dedup_audit_rows,
    )

    # Intégrer les 65 entrées uniques de df1 (33) et df2 (32) avec croisement PDA STRICT
    pprims_ci_rows = []
    pprims_ci_links = []

    for r1 in df1_rows:
        code = r1["id_p_prim"].strip()
        dom_pfeq, statut_pfeq, exact_pids, apparentes, justif_pda = STRICT_DF1_DF2_PDA_MAP[code]

        ref_bib = r1["source_reference"].strip()
        for er in extra_ref_by_target.get(code, []):
            if er not in ref_bib:
                ref_bib = f"{ref_bib} | {er}"

        urls = [r1["url_source"].strip()] + [
            u for u in extra_url_by_target.get(code, []) if u != r1["url_source"].strip()
        ]
        piste = r1["potentiel_productif_didactique"].strip()
        if code == "PP-16" and "GM-08" in df2_by_id:
            piste = f"{piste} | Application matériaux (GM-08) : {df2_by_id['GM-08']['piste_didactique'].strip()}"
        if code == "PP-05" and "GM-09" in df2_by_id:
            piste = f"{piste} | Dynamics CI (GM-09) : {df2_by_id['GM-09']['piste_didactique'].strip()}"

        mc_txt = f"{r1['conception_naive_associee'].strip()} (Exemple prototypique : {r1['circonstance_prototypique'].strip()})"

        pprims_ci_rows.append({
            "code": code,
            "source_referentiel": "DF1_PPRIMS",
            "type_ressource_cognitive": "P-prim (Primitif phénoménologique)",
            "nom_concept_ou_p_prim": f"{r1['nom_francais'].strip()} ({r1['nom_anglais'].strip()})",
            "domain": dom_pfeq,
            "topic": r1["cluster_categorie"].strip(),
            "subtopic": r1["attributs_cles"].strip(),
            "mecanisme_cognitif": r1["schematisation_definition"].strip(),
            "misconception_text": mc_txt,
            "scientific_idea": "",  # Zéro invention : on conserve séparément piste_didactique_productive
            "piste_didactique_productive": piste,
            "grade_bands": r1["niveau_scolaire_cible"].strip(),
            "statut_ancrage_pfeq": statut_pfeq,
            "exact_pids": exact_pids,
            "codes_apparentes": apparentes,
            "merged_from": merged_from_by_target.get(code, []),
            "reference_bibliographique": ref_bib,
            "source_url": " | ".join(u for u in urls if u),
        })

        for pid in exact_pids:
            pprims_ci_links.append(matcher.build_link_row(
                mc_code=code,
                pid=pid,
                type_lien="DIRECT" if statut_pfeq == "COUVERT" else "PREREQUIS",
                confiance=0.88 if statut_pfeq == "COUVERT" else 0.72,
                statut_pfeq=statut_pfeq,
                justif=justif_pda,
                domain_label=dom_pfeq,
                topic_label=r1["cluster_categorie"].strip(),
                mc_text=mc_txt,
                gb_label=r1["niveau_scolaire_cible"].strip(),
                src_ref="DF1_PPRIMS",
            ))

    for r2 in df2_rows:
        code = r2["id_entree"].strip()
        if code in DF1_DF2_DEDUP_MERGES:
            continue
        dom_pfeq, statut_pfeq, exact_pids, apparentes, justif_pda = STRICT_DF1_DF2_PDA_MAP[code]
        mc_txt = f"{r2['exemple_manifestation_eleve'].strip()}"

        pprims_ci_rows.append({
            "code": code,
            "source_referentiel": "DF2_GENIE_CHIMIE_BIO",
            "type_ressource_cognitive": r2["type_ressource_cognitive"].strip(),
            "nom_concept_ou_p_prim": r2["nom_concept_ou_p_prim"].strip(),
            "domain": dom_pfeq,
            "topic": f"{r2['domaine'].strip()} — {r2['sous_domaine'].strip()}",
            "subtopic": r2["nom_concept_ou_p_prim"].strip(),
            "mecanisme_cognitif": r2["description_mecanisme"].strip(),
            "misconception_text": mc_txt,
            "scientific_idea": "",  # Zéro invention : la piste didactique issue de la recherche est dans piste_didactique_productive
            "piste_didactique_productive": r2["piste_didactique"].strip(),
            "grade_bands": r2["niveau_scolaire"].strip(),
            "statut_ancrage_pfeq": statut_pfeq,
            "exact_pids": exact_pids,
            "codes_apparentes": apparentes,
            "merged_from": [],
            "reference_bibliographique": r2["source_reference"].strip(),
            "source_url": r2["url_source"].strip(),
        })

        for pid in exact_pids:
            pprims_ci_links.append(matcher.build_link_row(
                mc_code=code,
                pid=pid,
                type_lien="DIRECT" if statut_pfeq == "COUVERT" else "PREREQUIS",
                confiance=0.88 if statut_pfeq == "COUVERT" else 0.72,
                statut_pfeq=statut_pfeq,
                justif=justif_pda,
                domain_label=dom_pfeq,
                topic_label=f"{r2['domaine'].strip()} — {r2['sous_domaine'].strip()}",
                mc_text=mc_txt,
                gb_label=r2["niveau_scolaire"].strip(),
                src_ref="DF2_GENIE_CHIMIE_BIO",
            ))

    # Fusionner tous les liens N-N vérifiés (BSCS + QC_EXT + DF1/DF2 ancrés)
    unified_pda_links = []
    for blk in bscs_links:
        row_copy = dict(blk)
        row_copy["source_referentiel"] = "BSCS_AAAS"
        unified_pda_links.append(row_copy)
    unified_pda_links.extend(qc_pda_links)
    unified_pda_links.extend(pprims_ci_links)

    pda_by_mc: dict[str, list[str]] = defaultdict(list)
    concepts_by_mc: dict[str, list[str]] = defaultdict(list)
    progs_by_mc: dict[str, set[str]] = defaultdict(set)
    for lk in unified_pda_links:
        mc = lk["misconception_code"]
        pid = lk["id_manifestation"]
        if pid not in pda_by_mc[mc]:
            pda_by_mc[mc].append(pid)
        cp = lk.get("concept_prescrit", "").strip()
        if cp and cp not in concepts_by_mc[mc]:
            concepts_by_mc[mc].append(cp)
        for p in (lk["programmes_pfeq"] or "").split(";"):
            if p.strip():
                progs_by_mc[mc].add(p.strip())

    print("[4/7] Nettoyage et liaison stricte des 146 entrées CSSPI...")
    csspi_files = [
        ROOT_DIR / "recit-mst-c1-concepts-conceptions-activites/references/concepts-difficiles-sec1-st.md",
        ROOT_DIR / "recit-mst-c1-concepts-conceptions-activites/references/concepts-difficiles-sec2-st.md",
        ROOT_DIR / "recit-mst-c2-concepts-conceptions-activites/references/concepts-difficiles-sec3-st.md",
        ROOT_DIR / "recit-mst-c2-concepts-conceptions-activites/references/concepts-difficiles-sec3-ats.md",
        ROOT_DIR / "recit-mst-c2-concepts-conceptions-activites/references/concepts-difficiles-sec4-st.md",
        ROOT_DIR / "recit-mst-c2-concepts-conceptions-activites/references/concepts-difficiles-sec4-ats.md",
    ]

    all_conceptions_lookup = {}
    for r in bscs_rows:
        all_conceptions_lookup[r["misconception_code"]] = (
            r["domain"], r["topic"], r["misconception_text"], r["scientific_idea"]
        )
    for r in qc_ext_rows:
        all_conceptions_lookup[r["misconception_code"]] = (
            r["domain"], r["topic"], r["misconception_text"], r["scientific_idea"]
        )
    for r in pprims_ci_rows:
        all_conceptions_lookup[r["code"]] = (
            r["domain"], r["topic"], r["misconception_text"], r["mecanisme_cognitif"]
        )

    mc_tokens_map = {
        code: Counter(tokenize(f"{top} {txt} {sci}"))
        for code, (dom, top, txt, sci) in all_conceptions_lookup.items()
    }

    epreuves_rows = []
    difficulte_by_pda: dict[str, str] = {}
    difficulte_by_mc: dict[str, str] = {}

    csspi_idx = 0
    for cp in csspi_files:
        txt = cp.read_text(encoding="utf-8")
        blocks = re.split(r"^####\s+", txt, flags=re.M)[1:]
        for b in blocks:
            csspi_idx += 1
            lines = b.strip().splitlines()
            header_title = re.sub(r"^Concept\s*\d+\s*[—–-]\s*", "", lines[0]).strip()
            niv = re.search(r"\*\*Niveau scolaire\*\*\s*:\s*(.+)", b)
            seq = re.search(r"\*\*Séquence\*\*\s*:\s*(.+)", b)
            univ = re.search(r"\*\*Univers du programme\*\*\s*:\s*(.+)", b)
            pda_t = re.search(r"\*\*Concept\(s\) de la PDA visé\(s\)\*\*\s*:\s*(.+)", b)
            diff = re.search(r"\*\*Niveau de difficulté\*\*\s*:\s*(.+)", b)
            bloom = re.search(r"\*\*Niveau de la taxonomie de Bloom visé\*\*\s*:\s*(.+)", b)
            qsrc = re.search(r"\*\*Numéro\(s\) de question dans l'épreuve source\*\*\s*:\s*(.+)", b)
            mc = re.search(r"\*\*Conception erronée fréquemment associée\*\*\s*:\s*\n+>\s*(.+)", b)
            act = re.search(r"\*\*Activité pédagogique suggérée\*\*\s*:\s*\n+>\s*(.+)", b)

            prog_code = map_csspi_prog(niv.group(1) if niv else "", seq.group(1) if seq else "ST")
            univ_code = map_csspi_univers(univ.group(1) if univ else "")
            pda_target_str = pda_t.group(1).strip() if pda_t else ""
            diff_str = "Très difficile" if (diff and "très" in diff.group(1).lower()) else "Moyennement difficile"
            bloom_str = map_csspi_bloom(bloom.group(1) if bloom else "")
            qsrc_raw = qsrc.group(1).strip() if qsrc else ""
            qsrc_clean = "" if "corrompue" in qsrc_raw.lower() else qsrc_raw  # Laisser vide plutôt qu'inventer !
            mc_str = mc.group(1).strip() if mc else ""
            act_str = clean_csspi_activity(act.group(1) if act else "")

            key_ph = [x.strip() for x in re.split(r"[:;,()/]", pda_target_str) if len(x.strip()) > 3]
            pda_hits = matcher.search(
                query_text=f"{header_title} {pda_target_str} {mc_str}",
                key_phrases=key_ph,
                univers_allowed={univ_code},
                progs_allowed={prog_code},
                top_k=2,
                min_score=2.5,
            )
            best_pda = pda_hits[0][0] if pda_hits else ""

            # Appariement strict (seuil >= 3.0, sinon laissé vide "")
            q_mc_toks = Counter(tokenize(f"{header_title} {pda_target_str} {mc_str}"))
            best_mc_code = ""
            best_mc_score = 0.0
            for c_code, c_toks in mc_tokens_map.items():
                c_dom = all_conceptions_lookup[c_code][0]
                if univ_code == "Univers technologique" and c_dom != "Univers technologique":
                    continue
                if univ_code != "Univers technologique" and c_dom not in (univ_code, "Nature des sciences"):
                    continue
                sc = sum(min(c_toks[w], 3) for w in q_mc_toks if w in c_toks)
                if c_code.startswith("QC"):
                    sc *= 1.15
                if sc >= 3.0 and sc > best_mc_score:
                    best_mc_score = sc
                    best_mc_code = c_code

            if best_pda:
                prev = difficulte_by_pda.get(best_pda, "")
                if diff_str == "Très difficile" or not prev:
                    difficulte_by_pda[best_pda] = diff_str
            if best_mc_code:
                prev_m = difficulte_by_mc.get(best_mc_code, "")
                if diff_str == "Très difficile" or not prev_m:
                    difficulte_by_mc[best_mc_code] = diff_str

            epreuves_rows.append({
                "id_epreuve_concept": f"CSSPI-{csspi_idx:03d}",
                "programme": prog_code,
                "univers": univ_code,
                "titre_concept": header_title,
                "cible_pda_brute": pda_target_str,
                "id_manifestation": best_pda,
                "misconception_code": best_mc_code,
                "niveau_difficulte_qc": diff_str,
                "bloom_niveau": bloom_str,
                "questions_source": qsrc_clean,
                "conception_observee_epreuve": mc_str,
                "piste_activite_nettoyee": act_str,
                "fichier_origine": cp.name,
            })

    print("[5/7] Normalisation stricte des 102 fiches UQAM (sans comblement artificiel)...")
    fiches_rows = []
    transcrits_jsonl = []
    fiche_links_rows = []
    fiches_by_mc: dict[str, list[str]] = defaultdict(list)

    UNIV_MAP_FICHE = {
        "materiel": "Univers matériel",
        "vivant": "Univers vivant",
        "terre_espace": "Terre et espace",
        "technologique": "Univers technologique",
        "demarche": "Nature des sciences / Démarche",
    }

    for art in soup.find_all("article", class_="fiche"):
        fid = art["id"].strip()
        titre = art.select_one("h3").get_text(" ", strip=True)
        meta_line = art.select_one(".fiche-meta").get_text(" ", strip=True) if art.select_one(".fiche-meta") else ""
        auteurs = meta_line.split("·")[0].strip() if "·" in meta_line else meta_line
        milieu = art.get("data-milieu", "").strip()
        annee = art.get("data-annee", "").strip()
        niv_raw = art.get("data-niveau", "").strip()
        disc_raw = art.get("data-disc", "").strip()
        univ_tokens = (art.get("data-univers", "") or "").split()
        univ_labels = [UNIV_MAP_FICHE.get(u, u) for u in univ_tokens]
        progs = map_fiche_programs(niv_raw, disc_raw)

        resume_el = art.select_one(".fiche-resume")
        resume_court = resume_el.get_text(" ", strip=True) if resume_el else ""

        links_a = art.select(".fiche-links a")
        url_projet, url_video, url_rapport = "", "", ""
        for a_tag in links_a:
            href = a_tag.get("href", "").strip()
            lbl = a_tag.get_text(" ", strip=True).lower()
            if "panopto" in href or "vidéo" in lbl or "video" in lbl:
                url_video = href
            elif "rapport" in lbl or href.endswith(".pdf"):
                url_rapport = href
            elif not url_projet:
                url_projet = href

        dl_meta = {}
        for dt in art.select("dl.meta dt"):
            dd = dt.find_next_sibling("dd")
            dl_meta[dt.get_text(" ", strip=True)] = dd.get_text(" ", strip=True) if dd else ""

        concepts_libres = dl_meta.get("Concepts", "")
        type_rech_txt = dl_meta.get("Type de recherche", "")
        devis_txt = dl_meta.get("Devis", "")
        eff_brut = dl_meta.get("Effectif", "")
        n_eleves = parse_n_eleves(eff_brut)
        instruments = dl_meta.get("Instruments", "")
        analyses = dl_meta.get("Analyses", "")
        resultat_cle = dl_meta.get("Résultat principal", "")
        src_fiche = dl_meta.get("Sources de la fiche", "")

        devis_corrige = classify_devis(art.get("data-type", ""), type_rech_txt, devis_txt)
        statut_source = classify_source_reliability(src_fiche)
        smise = [s for s in (art.get("data-smise", "") or "").split() if s]
        ssug = [s for s in (art.get("data-ssug", "") or "").split() if s]

        transcrit_det = art.select_one("details.fiche-transcrit .fiche-body")
        transcrit_html_text = transcrit_det.get_text("\n", strip=True) if transcrit_det else ""

        full_det = None
        for det in art.select("details.fiche-detail"):
            if "fiche-transcrit" not in (det.get("class") or []):
                full_det = det.select_one(".fiche-body")
                break

        sections_dict = {}
        if full_det:
            for h4 in full_det.find_all("h4"):
                sec_name = h4.get_text(" ", strip=True)
                parts = []
                for sib in h4.find_next_siblings():
                    if sib.name == "h4":
                        break
                    parts.append(sib.get_text(" ", strip=True))
                sections_dict[sec_name] = "\n".join(p for p in parts if p)

        limites_txt = next((v for k, v in sections_dict.items() if k.lower().startswith("limites")), "")
        citation_apa = sections_dict.get("Citation APA", "")
        ecarts_txt = sections_dict.get("Écarts et points à vérifier", "")

        # Codes de conceptions canoniques vérifiés (SANS fallback lexical artificiel !)
        recit_cids = [x for x in (art.get("data-conc", "") or "").split() if x]
        mc_roles: list[tuple[str, str]] = []
        seen_mc = set()

        for rcid in recit_cids:
            for can_code in recit_to_canonical.get(rcid, []):
                if can_code not in seen_mc:
                    seen_mc.add(can_code)
                    mc_roles.append((can_code, "DOCUMENTEE_FICHE"))

        if fid in ORPHAN_FICHE_REPAIRS:
            for item in ORPHAN_FICHE_REPAIRS[fid]:
                can_code, role = (item if isinstance(item, tuple) else (item, "CIBLEE"))
                if can_code not in seen_mc:
                    seen_mc.add(can_code)
                    mc_roles.append((can_code, role))

        # Appariement PDA strict (seuil >= 2.8, sinon héritage des conceptions vérifiées, sinon VIDE "")
        u_real = {UNIV_MAP_FICHE[u] for u in univ_tokens if u in ("materiel", "vivant", "terre_espace", "technologique")}
        c_phrases = [c.strip() for c in concepts_libres.split(",") if len(c.strip()) > 2]
        pda_hits = matcher.search(
            query_text=f"{titre} {concepts_libres}",
            key_phrases=c_phrases,
            univers_allowed=u_real if u_real else None,
            progs_allowed=set(progs) if progs else None,
            top_k=3,
            min_score=2.8,
        )
        if not pda_hits and mc_roles:
            inherited = []
            for mc_code, _ in mc_roles:
                for pid in pda_by_mc.get(mc_code, [])[:2]:
                    if pid and pid not in inherited:
                        inherited.append(pid)
            pda_hits = [(pid, 3.0) for pid in inherited[:3]]

        fiche_pda_ids = [pid for pid, _ in pda_hits]
        fiche_pfeq_nums = []
        progs_compat = set(progs)
        for pid in fiche_pda_ids:
            progs_compat |= matcher.progs_by_id[pid]
            for num in matcher.nums_by_id[pid][:1]:
                if num not in fiche_pfeq_nums:
                    fiche_pfeq_nums.append(num)

        res_norm = norm(resultat_cle + " " + resume_court)
        if any(w in res_norm for w in ("persiste", "tient bon", "presque nulles", "aucune progression", "chute", "regression", "contamination")):
            persistance = "FORTE_RESISTANCE"
        elif any(w in res_norm for w in ("gain", "amelioration", "progres", "hausse", "efficace", "significatif")):
            persistance = "REDUCTION_OBSERVEE"
        else:
            persistance = "DIAGNOSTIC_SANS_POST" if devis_corrige == "Diagnostique" else "MIXTE_OU_PARTIELLE"

        for mc_code, role in mc_roles:
            if fid not in fiches_by_mc[mc_code]:
                fiches_by_mc[mc_code].append(fid)
            primary_pda = fiche_pda_ids[0] if fiche_pda_ids else (pda_by_mc.get(mc_code, [""])[0] if pda_by_mc.get(mc_code) else "")
            m_info = matcher.maitre.get(primary_pda, {}) if primary_pda else {}
            fiche_links_rows.append({
                "id_fiche": fid,
                "misconception_code": mc_code,
                "source_conception": "BSCS_AAAS" if mc_code in bscs_by_code else "QC_EXT",
                "role_conception": role,
                "persistance_post": persistance,
                "id_manifestation": primary_pda,
                "concept_prescrit_pda": m_info.get("concept_prescrit", ""),
                "programmes_fiche": ";".join(progs),
            })

        fiches_rows.append({
            "id_fiche": fid,
            "annee_colloque": annee,
            "titre": titre,
            "auteurs": auteurs,
            "milieu_scolaire": milieu,
            "programmes_pfeq": ";".join(progs),
            "programmes_compatibles_pda": ";".join(sorted(progs_compat, key=lambda p: PROG_RANK.get(p, 99))),
            "univers_pfeq": ";".join(univ_labels),
            "devis_methodologique_corrige": devis_corrige,
            "type_auteur_original": art.get("data-type", ""),
            "n_eleves": n_eleves,
            "effectif_brut": eff_brut,
            "statut_fiabilite_source": statut_source,
            "sources_brutes": src_fiche,
            "strategies_mises_en_oeuvre": ";".join(smise),
            "strategies_suggerees": ";".join(ssug),
            "persistance_globale": persistance,
            "pda_ids": ";".join(fiche_pda_ids),
            "numeros_items_pfeq": ";".join(fiche_pfeq_nums),
            "conceptions_codes": ";".join(c for c, _ in mc_roles),
            "conceptions_recit_origine": ";".join(recit_cids),
            "concepts_mots_cles_origine": concepts_libres,
            "resume_court": resume_court,
            "resultat_cle": resultat_cle,
            "instruments": instruments,
            "analyses_declarees": analyses,
            "limites_cles": limites_txt[:500],
            "url_projet": url_projet,
            "url_video": url_video,
            "url_rapport": url_rapport,
            "citation_apa": citation_apa,
        })

        transcrits_jsonl.append({
            "id_fiche": fid,
            "titre": titre,
            "transcrit_chronologique": transcrit_html_text,
            "sections_fiche": sections_dict,
            "ecarts_et_verifications": ecarts_txt,
        })

    print("[6/7] Assemblage du fichier maître unifié conceptions_unifiees_fr.csv (777 items)...")
    recit_by_canonical: dict[str, list[str]] = defaultdict(list)
    for rid, c_list in recit_to_canonical.items():
        for cc in c_list:
            if rid not in recit_by_canonical[cc]:
                recit_by_canonical[cc].append(rid)

    # Liens réciproques codes_apparentes
    related_by_code: dict[str, list[str]] = defaultdict(list)
    for pr in pprims_ci_rows:
        c1 = pr["code"]
        for c2 in pr["codes_apparentes"]:
            if c2 not in related_by_code[c1]:
                related_by_code[c1].append(c2)
            if c1 not in related_by_code[c2]:
                related_by_code[c2].append(c1)

    unified_conceptions = []

    # A. 656 entrées BSCS / AAAS
    for br in bscs_rows:
        code = br["misconception_code"]
        f_list = fiches_by_mc.get(code, [])
        p_list = pda_by_mc.get(code, [])
        cp_list = concepts_by_mc.get(code, [])
        pr_list = sorted(progs_by_mc.get(code, set()), key=lambda p: PROG_RANK.get(p, 99))
        res_row = bscs_resume_by_code.get(code, {})
        st_pfeq = res_row.get("statut_pfeq", "COUVERT" if p_list else "HORS_PFEQ_SEC")

        ref_bib = extract_bscs_citation(br["misconception_text"])
        for er in extra_ref_by_target.get(code, []):
            ref_bib = f"{ref_bib} | {er}"
        urls = [br["source_url"]] + [u for u in extra_url_by_target.get(code, []) if u != br["source_url"]]
        legacy_all = recit_by_canonical.get(code, []) + merged_from_by_target.get(code, [])

        unified_conceptions.append({
            "misconception_code": code,
            "source_referentiel": "BSCS_AAAS",
            "type_ressource_cognitive": "Conception spécifique / Misconception",
            "nom_concept_ou_p_prim": "",
            "domain": br["domain"],
            "topic": br["topic"],
            "subtopic": br["subtopic"],
            "mecanisme_cognitif": "",
            "misconception_text": br["misconception_text"],
            "scientific_idea": br["scientific_idea"],
            "piste_didactique_productive": "",
            "grade_bands": br["grade_bands"],
            "statut_ancrage_pfeq": st_pfeq,
            "nb_liens_pda": len(p_list),
            "pda_ids": ";".join(p_list),
            "concepts_prescrits_pda": ";".join(cp_list),
            "programmes_pfeq": ";".join(pr_list),
            "difficulte_epreuves_qc": difficulte_by_mc.get(code, ""),
            "nb_fiches_uqam": len(f_list),
            "uqam_fiche_ids": ";".join(f_list),
            "codes_apparentes": ";".join(related_by_code.get(code, [])),
            "recit_ou_source_fusionnee": ";".join(legacy_all),
            "linked_items_bscs": br["linked_item_ids"],
            "reference_bibliographique": ref_bib,
            "source_url": " | ".join(u for u in urls if u),
        })

    # B. 56 entrées Extension Québec (QC_EXT)
    for qr in qc_ext_rows:
        code = qr["misconception_code"]
        f_list = fiches_by_mc.get(code, [])
        p_list = pda_by_mc.get(code, [])
        cp_list = concepts_by_mc.get(code, [])
        pr_list = sorted(progs_by_mc.get(code, set()), key=lambda p: PROG_RANK.get(p, 99))
        unified_conceptions.append({
            "misconception_code": code,
            "source_referentiel": "QC_EXT",
            "type_ressource_cognitive": "Conception spécifique / Misconception",
            "nom_concept_ou_p_prim": "",
            "domain": qr["domain"],
            "topic": qr["topic"],
            "subtopic": qr["subtopic"],
            "mecanisme_cognitif": "",
            "misconception_text": qr["misconception_text"],
            "scientific_idea": qr["scientific_idea"],
            "piste_didactique_productive": "",
            "grade_bands": qr["grade_bands"],
            "statut_ancrage_pfeq": "COUVERT" if p_list else "HORS_PFEQ_SEC",
            "nb_liens_pda": len(p_list),
            "pda_ids": ";".join(p_list),
            "concepts_prescrits_pda": ";".join(cp_list),
            "programmes_pfeq": ";".join(pr_list),
            "difficulte_epreuves_qc": difficulte_by_mc.get(code, ""),
            "nb_fiches_uqam": len(f_list),
            "uqam_fiche_ids": ";".join(f_list),
            "codes_apparentes": ";".join(related_by_code.get(code, [])),
            "recit_ou_source_fusionnee": qr["recit_legacy_ids"].replace("|", ";"),
            "linked_items_bscs": "",
            "reference_bibliographique": qr["source_tracabilite"],
            "source_url": "",
        })

    # C. 65 entrées uniques df1 (P-prims généraux) & df2 (Génie mécanique, Chimie, Biologie)
    for pr in pprims_ci_rows:
        code = pr["code"]
        p_list = pda_by_mc.get(code, [])
        cp_list = concepts_by_mc.get(code, [])
        pr_list = sorted(progs_by_mc.get(code, set()), key=lambda p: PROG_RANK.get(p, 99))
        # Garantie déterministe : si HORS_PFEQ_SEC ou TRANSVERSAL_NON_PRESCRIT, les listes PDA sont vides !
        if pr["statut_ancrage_pfeq"] in ("HORS_PFEQ_SEC", "TRANSVERSAL_NON_PRESCRIT"):
            p_list, cp_list, pr_list = [], [], []

        unified_conceptions.append({
            "misconception_code": code,
            "source_referentiel": pr["source_referentiel"],
            "type_ressource_cognitive": pr["type_ressource_cognitive"],
            "nom_concept_ou_p_prim": pr["nom_concept_ou_p_prim"],
            "domain": pr["domain"],
            "topic": pr["topic"],
            "subtopic": pr["subtopic"],
            "mecanisme_cognitif": pr["mecanisme_cognitif"],
            "misconception_text": pr["misconception_text"],
            "scientific_idea": pr["scientific_idea"],
            "piste_didactique_productive": pr["piste_didactique_productive"],
            "grade_bands": pr["grade_bands"],
            "statut_ancrage_pfeq": pr["statut_ancrage_pfeq"],
            "nb_liens_pda": len(p_list),
            "pda_ids": ";".join(p_list),
            "concepts_prescrits_pda": ";".join(cp_list),
            "programmes_pfeq": ";".join(pr_list),
            "difficulte_epreuves_qc": difficulte_by_mc.get(code, ""),
            "nb_fiches_uqam": 0,
            "uqam_fiche_ids": "",
            "codes_apparentes": ";".join(related_by_code.get(code, [])),
            "recit_ou_source_fusionnee": ";".join(pr["merged_from"]),
            "linked_items_bscs": "",
            "reference_bibliographique": pr["reference_bibliographique"],
            "source_url": pr["source_url"],
        })

    print("[7/7] Écriture des CSV finaux et du bundle hors-ligne app-partenariat/data_partenariat.js...")
    write_csv_semicolon(
        DATA_DIR / "qc_misconceptions_ext.csv",
        ["misconception_code", "domain", "topic", "subtopic", "misconception_text",
         "scientific_idea", "grade_bands", "recit_legacy_ids", "linked_fiche_ids", "source_tracabilite"],
        qc_ext_rows,
    )
    write_csv_semicolon(
        DATA_DIR / "conceptions_unifiees_fr.csv",
        ["misconception_code", "source_referentiel", "type_ressource_cognitive",
         "nom_concept_ou_p_prim", "domain", "topic", "subtopic", "mecanisme_cognitif",
         "misconception_text", "scientific_idea", "piste_didactique_productive",
         "grade_bands", "statut_ancrage_pfeq", "nb_liens_pda", "pda_ids",
         "concepts_prescrits_pda", "programmes_pfeq", "difficulte_epreuves_qc",
         "nb_fiches_uqam", "uqam_fiche_ids", "codes_apparentes",
         "recit_ou_source_fusionnee", "linked_items_bscs",
         "reference_bibliographique", "source_url"],
        unified_conceptions,
    )
    write_csv_semicolon(
        DATA_DIR / "conceptions_x_pfeq_pda_liens.csv",
        ["misconception_code", "id_manifestation", "type_lien", "confiance", "statut_pfeq",
         "justification_courte", "programmes_pfeq", "niveaux_statuts_pfeq", "univers_pda",
         "section_programme", "concept_prescrit", "manifestation_pda", "bloom_niveau",
         "domain_bscs", "topic_bscs", "misconception_fr", "grade_bands_fr", "source_referentiel"],
        unified_pda_links,
    )
    write_csv_semicolon(
        DATA_DIR / "partenariat_uqam_fiches.csv",
        ["id_fiche", "annee_colloque", "titre", "auteurs", "milieu_scolaire",
         "programmes_pfeq", "programmes_compatibles_pda", "univers_pfeq",
         "devis_methodologique_corrige", "type_auteur_original", "n_eleves", "effectif_brut",
         "statut_fiabilite_source", "sources_brutes", "strategies_mises_en_oeuvre",
         "strategies_suggerees", "persistance_globale", "pda_ids", "numeros_items_pfeq",
         "conceptions_codes", "conceptions_recit_origine", "concepts_mots_cles_origine",
         "resume_court", "resultat_cle", "instruments", "analyses_declarees",
         "limites_cles", "url_projet", "url_video", "url_rapport", "citation_apa"],
        fiches_rows,
    )
    write_csv_semicolon(
        DATA_DIR / "partenariat_x_pda_conceptions.csv",
        ["id_fiche", "misconception_code", "source_conception", "role_conception",
         "persistance_post", "id_manifestation", "concept_prescrit_pda", "programmes_fiche"],
        fiche_links_rows,
    )
    write_csv_semicolon(
        DATA_DIR / "epreuves_difficulte_qc.csv",
        ["id_epreuve_concept", "programme", "univers", "titre_concept", "cible_pda_brute",
         "id_manifestation", "misconception_code", "niveau_difficulte_qc", "bloom_niveau",
         "questions_source", "conception_observee_epreuve", "piste_activite_nettoyee", "fichier_origine"],
        epreuves_rows,
    )
    write_csv_semicolon(
        DATA_DIR / "conceptions_mapping_recit.csv",
        ["recit_id", "statut_alignement", "codes_canoniques", "source_cible", "enonce_origine"],
        sorted(mapping_rows, key=lambda r: r["recit_id"]),
    )
    write_csv_semicolon(
        DATA_DIR / "conceptions_exclues_audit.csv",
        ["recit_id", "univers_origine", "groupe_origine", "enonce_origine",
         "fiches_liees", "categorie_exclusion", "justification_didactique"],
        excluded_rows,
    )

    with open(DATA_DIR / "partenariat_uqam_transcrits.jsonl", "w", encoding="utf-8") as f:
        for item in transcrits_jsonl:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    # Construction du bundle JS hors-ligne
    APP_DIR.mkdir(parents=True, exist_ok=True)
    transcrits_by_id = {t["id_fiche"]: t for t in transcrits_jsonl}

    prog_detail_by_pda = defaultdict(list)
    for lr in long_rows:
        prog_detail_by_pda[lr["id_manifestation"]].append({
            "p": lr["programme"],
            "s": lr["statut_progression"],
            "sp": lr["specificite_parcours"],
            "num": lr["numero_item_pfeq"],
            "pre": lr["concept_prealable"],
            "src": lr["sources_tracabilite"],
        })

    mc_by_pda = defaultdict(list)
    for lk in unified_pda_links:
        pid = lk["id_manifestation"]
        mc = lk["misconception_code"]
        if mc not in mc_by_pda[pid]:
            mc_by_pda[pid].append(mc)

    fiches_by_pda = defaultdict(list)
    for fr in fiches_rows:
        for pid in (fr["pda_ids"] or "").split(";"):
            if pid and fr["id_fiche"] not in fiches_by_pda[pid]:
                fiches_by_pda[pid].append(fr["id_fiche"])

    pda_bundle = []
    for mr in maitre_rows:
        pid = mr["id_manifestation"]
        p_progs = sorted(prog_detail_by_pda[pid], key=lambda x: PROG_RANK.get(x["p"], 99))
        pda_bundle.append({
            "id": pid,
            "type": mr["type_de_savoir"],
            "univ": mr["univers"],
            "sec": mr["section_programme"],
            "cat": mr["categorie_concept"],
            "concept": mr["concept_prescrit"],
            "text": mr["manifestation"],
            "verb": mr["verbe_action"],
            "bloom": mr["bloom_niveau"],
            "tags": [t for t in mr["tags_thematiques"].split("|") if t],
            "diffQc": difficulte_by_pda.get(pid, ""),
            "prog": p_progs,
            "mcs": mc_by_pda[pid],
            "fiches": fiches_by_pda[pid],
        })

    conceptions_bundle = []
    for uc in unified_conceptions:
        g68, g912, max_prev = parse_prev_pct(uc["grade_bands"])
        conceptions_bundle.append({
            "code": uc["misconception_code"],
            "src": uc["source_referentiel"],
            "cogType": uc["type_ressource_cognitive"],
            "name": uc["nom_concept_ou_p_prim"],
            "domain": uc["domain"],
            "topic": uc["topic"],
            "mech": uc["mecanisme_cognitif"],
            "idea": uc["scientific_idea"],
            "lever": uc["piste_didactique_productive"],
            "text": uc["misconception_text"],
            "gb": uc["grade_bands"],
            "statutPfeq": uc["statut_ancrage_pfeq"],
            "g68": g68,
            "g912": g912,
            "maxPrev": max_prev,
            "diffQc": uc["difficulte_epreuves_qc"],
            "pdas": [x for x in uc["pda_ids"].split(";") if x],
            "progs": [x for x in uc["programmes_pfeq"].split(";") if x],
            "fiches": [x for x in uc["uqam_fiche_ids"].split(";") if x],
            "related": [x for x in uc["codes_apparentes"].split(";") if x],
            "legacy": [x for x in uc["recit_ou_source_fusionnee"].split(";") if x],
            "ref": uc["reference_bibliographique"],
            "url": uc["source_url"],
        })

    fiches_bundle = []
    for fr in fiches_rows:
        tr_obj = transcrits_by_id.get(fr["id_fiche"], {})
        fiches_bundle.append({
            "id": fr["id_fiche"],
            "annee": fr["annee_colloque"],
            "titre": fr["titre"],
            "auteurs": fr["auteurs"],
            "milieu": fr["milieu_scolaire"],
            "progs": [x for x in fr["programmes_pfeq"].split(";") if x],
            "progsPda": [x for x in fr["programmes_compatibles_pda"].split(";") if x],
            "univs": [x for x in fr["univers_pfeq"].split(";") if x],
            "devis": fr["devis_methodologique_corrige"],
            "typeOrig": fr["type_auteur_original"],
            "n": int(fr["n_eleves"]) if fr["n_eleves"] else None,
            "effBrut": fr["effectif_brut"],
            "fiabilite": fr["statut_fiabilite_source"],
            "srcBrutes": fr["sources_brutes"],
            "smise": [x for x in fr["strategies_mises_en_oeuvre"].split(";") if x],
            "ssug": [x for x in fr["strategies_suggerees"].split(";") if x],
            "persistance": fr["persistance_globale"],
            "pdas": [x for x in fr["pda_ids"].split(";") if x],
            "pfeqNums": [x for x in fr["numeros_items_pfeq"].split(";") if x],
            "mcs": [x for x in fr["conceptions_codes"].split(";") if x],
            "legacyMcs": [x for x in fr["conceptions_recit_origine"].split(";") if x],
            "motsCles": fr["concepts_mots_cles_origine"],
            "resume": fr["resume_court"],
            "resultat": fr["resultat_cle"],
            "instruments": fr["instruments"],
            "analyses": fr["analyses_declarees"],
            "limites": fr["limites_cles"],
            "urlProjet": fr["url_projet"],
            "urlVideo": fr["url_video"],
            "urlRapport": fr["url_rapport"],
            "apa": fr["citation_apa"],
            "transcrit": tr_obj.get("transcrit_chronologique", ""),
            "sections": tr_obj.get("sections_fiche", {}),
            "ecarts": tr_obj.get("ecarts_et_verifications", ""),
        })

    bundle_payload = {
        "meta": {
            "generatedBy": "scripts/build_data_warehouse.py",
            "totalFiches": len(fiches_bundle),
            "totalConceptions": len(conceptions_bundle),
            "bscsCount": len(bscs_rows),
            "qcExtCount": len(qc_ext_rows),
            "pprimsCiCount": len(pprims_ci_rows),
            "totalPda": len(pda_bundle),
            "totalLinks": len(unified_pda_links),
            "totalBasesRef": len(REPERTOIRE_BASES_INVENTAIRES),
            "programsOrder": PROG_ORDER,
        },
        "fiches": fiches_bundle,
        "conceptions": conceptions_bundle,
        "pda": pda_bundle,
        "basesRef": REPERTOIRE_BASES_INVENTAIRES,
        "dedupAudit": dedup_audit_rows,
        "excludedRecit": excluded_rows,
    }

    js_path = APP_DIR / "data_partenariat.js"
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Généré automatiquement depuis data/*.csv — NE PAS ÉDITER MANUELLEMENT\n")
        f.write("window.PARTENARIAT_DATA = ")
        json.dump(bundle_payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    # Synchroniser automatiquement le paquet d'export Gem Gemini Web (knowledge/ + archive ZIP)
    gem_know = GEM_DIR / "knowledge"
    gem_know.mkdir(parents=True, exist_ok=True)
    gem_csv_map = [
        (SRC_BSCS_DIR / "pfeq_pda_reference_science_secondaire.csv", "02_pfeq_pda_reference_science_secondaire.csv"),
        (DATA_DIR / "conceptions_unifiees_fr.csv", "03_conceptions_unifiees_fr.csv"),
        (DATA_DIR / "conceptions_x_pfeq_pda_liens.csv", "04_conceptions_x_pfeq_pda_liens.csv"),
        (DATA_DIR / "partenariat_uqam_fiches.csv", "05_partenariat_uqam_fiches.csv"),
        (DATA_DIR / "partenariat_x_pda_conceptions.csv", "06_partenariat_x_pda_conceptions.csv"),
        (DATA_DIR / "epreuves_difficulte_qc.csv", "07_epreuves_difficulte_qc.csv"),
        (DATA_DIR / "repertoire_bases_inventaires_conceptions.csv", "08_repertoire_bases_inventaires_conceptions.csv"),
    ]
    for src_p, dst_name in gem_csv_map:
        shutil.copy2(src_p, gem_know / dst_name)

    zip_path = GEM_DIR / "Gem_PartenarIA_DataFirst_v2.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for doc_name in ["INSTRUCTIONS_GEM_PARTENARIA_V2.md", "GUIDE_DEPLOIEMENT_GEM.md"]:
            p = GEM_DIR / doc_name
            if p.exists():
                zf.write(p, arcname=doc_name)
        for kp in sorted(gem_know.iterdir()):
            if kp.is_file():
                zf.write(kp, arcname=f"knowledge/{kp.name}")

    st_counts = Counter(u["statut_ancrage_pfeq"] for u in unified_conceptions)
    src_counts = Counter(u["source_referentiel"] for u in unified_conceptions)
    pda_cov = len({lk["id_manifestation"] for lk in unified_pda_links})
    unmapped_fiches = [f["id_fiche"] for f in fiches_rows if not f["conceptions_codes"]]

    print("\n=== BILAN DÉTERMINISTE DU FICHIER MAÎTRE UNIFIÉ ===")
    print(f"- Total conceptions/p-prims uniques : {len(unified_conceptions)} -> {dict(src_counts)}")
    print(f"- Statuts d'ancrage PFEQ : {dict(st_counts)}")
    print(f"- Liens N-N vérifiés : {len(unified_pda_links)} couvrant {pda_cov}/810 manifestations PDA")
    print(f"- Fiches UQAM sans conception scientifique (trous assumés sans inférence forcée) : {len(unmapped_fiches)} -> {unmapped_fiches}")
    print(f"- Bases & inventaires internationaux référencés : {len(REPERTOIRE_BASES_INVENTAIRES)}")


if __name__ == "__main__":
    main()
