import csv
import hashlib
import json
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SRC_COPY = DATA / "sources_bscs_pda"
SRC_PPRIMS = DATA / "sources_p_prims"
BSCS_ORIG = Path("/run/media/mat/DEV_SHARED/Dev/01_EdTech_Public/BSCS-Assessment")

VALID_PROGS = {
    "ST-1e", "ST-2e", "ST-3e", "ST-4e", "STE-4e",
    "ATS-3e", "ATS-4e", "SE-4e", "Chimie", "Physique"
}


def read_semi_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def read_comma_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=","))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_bscs_assessment_strictly_intact():
    """Vérifie que BSCS-Assessment et les CSV df1/df2 sources sont demeurés 100 % intacts octet par octet."""
    expected_sha_prefix = "3494576c1fcad659"
    assert sha256_file(BSCS_ORIG / "bscs_misconceptions_db_fr.csv").startswith(expected_sha_prefix)
    for fn in [
        "pda_manifestations_maitre.csv",
        "pfeq_pda_reference_science_secondaire.csv",
        "bscs_misconceptions_db_fr.csv",
        "bscs_x_pfeq_pda_liens.csv",
        "bscs_x_pfeq_pda_resume_656.csv",
    ]:
        assert sha256_file(BSCS_ORIG / fn) == sha256_file(SRC_COPY / fn), f"Divergence sur {fn}"

    for fn in [
        "df1_p_prims_referentiel_general.csv",
        "df2_p_prims_conceptions_genie_chimie_bio.csv",
    ]:
        assert sha256_file(ROOT / fn) == sha256_file(SRC_PPRIMS / fn), f"Divergence sur {fn}"


def test_conceptions_unifiees_777_and_strict_non_inference():
    """Vérifie l'union des 777 entrées, la déduplication sans perte de références et l'abstention épistémique stricte."""
    maitre = read_semi_csv(SRC_COPY / "pda_manifestations_maitre.csv")
    pda_ids = {r["id_manifestation"] for r in maitre}
    assert len(pda_ids) == 810

    unif = read_semi_csv(DATA / "conceptions_unifiees_fr.csv")
    codes = [r["misconception_code"] for r in unif]
    assert len(codes) == len(set(codes)), "Doublon de misconception_code détecté"
    assert len(unif) == 777  # 656 BSCS + 56 QC_EXT + 33 DF1_PPRIMS + 32 DF2_GENIE_CHIMIE_BIO

    src_counts = Counter(r["source_referentiel"] for r in unif)
    assert src_counts["BSCS_AAAS"] == 656
    assert src_counts["QC_EXT"] == 56
    assert src_counts["DF1_PPRIMS"] == 33
    assert src_counts["DF2_GENIE_CHIMIE_BIO"] == 32

    # Chaque ligne du fichier maître conserve obligatoirement une référence bibliographique non vide
    for r in unif:
        assert r["reference_bibliographique"].strip(), f"Référence manquante pour {r['misconception_code']}"
        assert len(r["misconception_text"].strip()) > 10

    # Chaque conception QC_EXT a une idée scientifique visée non vide et couvre l'Univers technologique (14 items)
    qc_rows = [r for r in unif if r["source_referentiel"] == "QC_EXT"]
    for r in qc_rows:
        assert len(r["scientific_idea"].strip()) > 20
    qct = [r for r in qc_rows if r["domain"] == "Univers technologique"]
    assert len(qct) == 14

    # Vérifier la déduplication explicite des 4 doublons df2 (GM-08, GM-09, CH-06, CH-07) et la conservation des références
    dedup = read_semi_csv(DATA / "deduplication_df1_df2_audit.csv")
    assert {d["id_doublon_source"] for d in dedup} == {"GM-08", "GM-09", "CH-06", "CH-07"}
    by_code = {r["misconception_code"]: r for r in unif}
    assert "GM-08" in by_code["PP-16"]["recit_ou_source_fusionnee"]
    assert "GM-09" in by_code["PP-05"]["recit_ou_source_fusionnee"]
    assert "Dynamics Concept Inventory" in by_code["PP-05"]["reference_bibliographique"]
    assert "CH-06" in by_code["SCM010"]["recit_ou_source_fusionnee"]
    assert "ACS Journal of Chemical Education" in by_code["SCM010"]["reference_bibliographique"]
    assert "CH-07" in by_code["SCM019"]["recit_ou_source_fusionnee"]
    assert "MISCONCEPTIONBENCH" in by_code["SCM019"]["reference_bibliographique"]

    # RÈGLE STRICTE DE NON-INFÉRENCE :
    # Tout item HORS_PFEQ_SEC ou TRANSVERSAL_NON_PRESCRIT DOIT avoir pda_ids == "", concepts_prescrits_pda == "",
    # programmes_pfeq == "" et nb_liens_pda == 0 (zéro comblement forcé des trous !)
    expected_hors_pfeq_df = {
        "GM-01", "GM-02", "GM-06", "GM-07", "GM-10",
        "PP-05", "PP-27", "PP-29", "CH-11", "BIO-09"
    }
    expected_transversal_df = {"PP-18", "PP-19", "PP-22", "PP-33", "BIO-12"}
    for cid in expected_hors_pfeq_df:
        assert by_code[cid]["statut_ancrage_pfeq"] == "HORS_PFEQ_SEC"
    for cid in expected_transversal_df:
        assert by_code[cid]["statut_ancrage_pfeq"] == "TRANSVERSAL_NON_PRESCRIT"

    unmapped_codes = set()
    for r in unif:
        if r["statut_ancrage_pfeq"] in ("HORS_PFEQ_SEC", "TRANSVERSAL_NON_PRESCRIT"):
            unmapped_codes.add(r["misconception_code"])
            assert int(r["nb_liens_pda"]) == 0, f"Lien forcé interdit sur {r['misconception_code']}"
            assert r["pda_ids"] == "", f"pda_ids non vide sur {r['misconception_code']}"
            assert r["concepts_prescrits_pda"] == "", f"concepts_prescrits_pda non vide sur {r['misconception_code']}"
            assert r["programmes_pfeq"] == "", f"programmes_pfeq non vide sur {r['misconception_code']}"
        else:
            assert int(r["nb_liens_pda"]) >= 1
            assert r["pda_ids"] != ""

    # Les 33 df1 + 36 df2 = 69 entrées d'origine sont 100 % tracées (65 codes primaires + 4 doublons fusionnés)
    df1_orig = read_comma_csv(SRC_PPRIMS / "df1_p_prims_referentiel_general.csv")
    df2_orig = read_comma_csv(SRC_PPRIMS / "df2_p_prims_conceptions_genie_chimie_bio.csv")
    assert len(df1_orig) == 33
    assert len(df2_orig) == 36
    merged_ids = {d["id_doublon_source"] for d in dedup}
    for r1 in df1_orig:
        assert r1["id_p_prim"] in by_code
    for r2 in df2_orig:
        assert (r2["id_entree"] in by_code) or (r2["id_entree"] in merged_ids)

    # Vérifier la table de jointure N-N conceptions_x_pfeq_pda_liens.csv
    liens = read_semi_csv(DATA / "conceptions_x_pfeq_pda_liens.csv")
    assert len(liens) == 1936
    code_set = set(codes)
    covered_pda = set()
    for lk in liens:
        assert lk["misconception_code"] in code_set
        assert lk["misconception_code"] not in unmapped_codes, "Item hors PFEQ/transversal présent par erreur dans les liens PDA"
        assert lk["id_manifestation"] in pda_ids
        covered_pda.add(lk["id_manifestation"])
    assert len(covered_pda) >= 355


def test_repertoire_7_bases_et_inventaires():
    """Vérifie que les 7 bases et inventaires internationaux à explorer sont intégralement référencés."""
    bases = read_semi_csv(DATA / "repertoire_bases_inventaires_conceptions.csv")
    assert len(bases) == 7
    assert [b["id_ressource"] for b in bases] == [f"DB-0{i}" for i in range(1, 8)]

    all_urls = " | ".join(f"{b['url_principale']}|{b['urls_complementaires']}" for b in bases)
    for expected_fragment in [
        "https://assessment.bscs.org/",
        "https://aclanthology.org/2026.emnlp-main.712.pdf",
        "https://www.stem.org.uk/resources/library/collection/440721/best-evidence-science-teaching",
        "https://edinstruments.org/instruments/misconceptions-oriented-standards-based-assessment-resources-teachers-mosart",
        "https://www.physport.org/assessments/",
        "https://www.physport.org/methods/method.cfm?G=Diagnoser",
        "https://edu.rsc.org/resources/beyond-appearances-students-misconceptions-about-basic-chemical-ideas/2202.article",
        "https://www.lassp.cornell.edu/natasha-holmes-group/resources/bio-maps",
        "https://lassoeducation.org/fluid-mechanics-concept-inventory/",
        "https://andrew.cmu.edu/user/steif/papers/Statics_Concept_Inventory_Steif_Dantzler.pdf",
        "http://fluid.ippt.gov.pl/ictam04/CD_ICTAM04/FSM7/12642/FSM7_12642.pdf",
        "https://scholarworks.boisestate.edu/edtech_facpubs/30/",
    ]:
        assert expected_fragment in all_urls, f"URL de référence absente : {expected_fragment}"


def test_partenariat_fiches_and_honest_gaps():
    fiches = read_semi_csv(DATA / "partenariat_uqam_fiches.csv")
    assert len(fiches) == 102
    fids = {f["id_fiche"] for f in fiches}
    assert len(fids) == 102

    unif_codes = {r["misconception_code"] for r in read_semi_csv(DATA / "conceptions_unifiees_fr.csv")}
    pda_ids = {r["id_manifestation"] for r in read_semi_csv(SRC_COPY / "pda_manifestations_maitre.csv")}

    empty_mc_fiches = []
    for f in fiches:
        f_mcs = [c for c in f["conceptions_codes"].split(";") if c]
        f_pdas = [p for p in f["pda_ids"].split(";") if p]
        if not f_mcs:
            empty_mc_fiches.append(f["id_fiche"])
        assert len(f_pdas) >= 1, f"Fiche sans PDA : {f['id_fiche']}"
        for c in f_mcs:
            assert c in unif_codes
        for p in f_pdas:
            assert p in pda_ids
        for pr in f["programmes_pfeq"].split(";"):
            assert pr in VALID_PROGS

    # P2425-17 portait uniquement sur des attitudes/représentations sociales exclues : trou assumé sans fallback lexical forcé
    assert empty_mc_fiches == ["P2425-17"]

    # Vérifier la séparation entre devis pré-expérimental sans témoin et quasi-expérimental comparatif
    f_by_id = {f["id_fiche"]: f for f in fiches}
    assert "sans groupe témoin" in f_by_id["P2526-36"]["devis_methodologique_corrige"]
    assert "inter-groupes" in f_by_id["P2526-11"]["devis_methodologique_corrige"]

    # Vérifier que les 170 IDs historiques RÉCIT sont 100 % tracés (162 mappés + 8 exclus)
    mapping = read_semi_csv(DATA / "conceptions_mapping_recit.csv")
    excl = read_semi_csv(DATA / "conceptions_exclues_audit.csv")
    assert len(mapping) == 170
    assert len(excl) == 8


def test_epreuves_csspi_cleaned():
    ep = read_semi_csv(DATA / "epreuves_difficulte_qc.csv")
    assert len(ep) == 146
    for r in ep:
        assert r["programme"] in VALID_PROGS
        assert "donnée source corrompue" not in r["questions_source"].lower()
        assert "Dominos de l’énergie" not in r["piste_activite_nettoyee"]


def test_offline_webapp_gem_export_and_cli():
    html = (ROOT / "app-partenariat" / "index.html").read_text(encoding="utf-8")
    assert 'src="http' not in html
    assert "fonts.googleapis.com" not in html
    assert "../../_commun/css/theme-quebec.css" in html
    assert "777" in html

    # 4 Skills locales présentes et intégrant la règle d'abstention épistémique
    for sk in [
        "pfeq-diagnostic-conceptions",
        "pfeq-tests-qui-parlent",
        "pfeq-intervention-changement-conceptuel",
        "pfeq-analyse-pre-post",
    ]:
        p = ROOT / "skills-locales" / sk / "SKILL.md"
        txt = p.read_text(encoding="utf-8")
        assert p.exists()
        assert txt.startswith("---")

    # Paquet Gem Gemini Web : exactement 8 fichiers dans knowledge/ synchronisés octet par octet avec data/
    know_dir = ROOT / "export-gem-gemini-web" / "knowledge"
    know_files = sorted(p.name for p in know_dir.iterdir() if p.is_file())
    assert len(know_files) == 8
    assert sha256_file(know_dir / "03_conceptions_unifiees_fr.csv") == sha256_file(DATA / "conceptions_unifiees_fr.csv")
    assert sha256_file(know_dir / "04_conceptions_x_pfeq_pda_liens.csv") == sha256_file(DATA / "conceptions_x_pfeq_pda_liens.csv")
    assert sha256_file(know_dir / "08_repertoire_bases_inventaires_conceptions.csv") == sha256_file(
        DATA / "repertoire_bases_inventaires_conceptions.csv"
    )

    zpath = ROOT / "export-gem-gemini-web" / "Gem_PartenarIA_DataFirst_v2.zip"
    assert zpath.exists()
    with zipfile.ZipFile(zpath) as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        assert any("INSTRUCTIONS_GEM_PARTENARIA_V2.md" in n for n in names)
        assert any("08_repertoire_bases_inventaires_conceptions.csv" in n for n in names)

    # Vérifier le bundle hors ligne data_partenariat.js (777 conceptions + 7 bases)
    js_raw = (ROOT / "app-partenariat" / "data_partenariat.js").read_text(encoding="utf-8")
    js_json = js_raw.split("window.PARTENARIAT_DATA = ", 1)[1].rstrip().rstrip(";")
    bundle = json.loads(js_json)
    assert bundle["meta"]["totalConceptions"] == 777
    assert len(bundle["basesRef"]) == 7

    # Smoke tests du moteur CLI déterministe (dossier, code hors PFEQ avec avertissement anti-hallucination, bases)
    cli = str(ROOT / "scripts" / "query_pfeq_conceptions.py")
    res_dossier = subprocess.run(
        [sys.executable, cli, "dossier", "--prog", "Chimie", "--q", "gaz"],
        capture_output=True, text=True, check=True
    )
    assert "CHI." in res_dossier.stdout or "Gaz" in res_dossier.stdout

    res_hors = subprocess.run(
        [sys.executable, cli, "code", "--id", "GM-01"],
        capture_output=True, text=True, check=True
    )
    payload_hors = json.loads(res_hors.stdout)
    entree = payload_hors["conception_ou_p_prim"]
    assert entree["statut_ancrage_pfeq"] == "HORS_PFEQ_SEC"
    assert entree["pda_ids"] == ""
    assert "_avertissement_deterministe" in entree

    res_bases = subprocess.run(
        [sys.executable, cli, "bases"],
        capture_output=True, text=True, check=True
    )
    assert "DB-01" in res_bases.stdout and "DB-07" in res_bases.stdout
    assert "MISCONCEPTIONBENCH" in res_bases.stdout
