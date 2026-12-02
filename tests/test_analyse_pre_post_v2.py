import math
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from analyse_pre_post_v2 import (
    analyze_dataset,
    hake_normalized_change,
    mcnemar_exact_pvalue,
)


def test_hake_normalized_gain_and_loss():
    g, lab = hake_normalized_change(40.0, 70.0)
    assert math.isclose(g, 0.50, rel_tol=1e-6)
    assert "modéré" in lab

    g_high, lab_h = hake_normalized_change(20.0, 84.0)
    assert math.isclose(g_high, 0.80, rel_tol=1e-6)
    assert "élevé" in lab_h

    c_loss, lab_l = hake_normalized_change(60.0, 30.0)
    assert math.isclose(c_loss, -0.50, rel_tol=1e-6)
    assert "régression" in lab_l.lower()


def test_mcnemar_exact_binomial():
    # 8 progrès vs 0 régression -> p = 2 * (1/2)^8 = 2/256 = 0.0078125
    p = mcnemar_exact_pvalue(8, 0)
    assert math.isclose(p, 2.0 / 256.0, rel_tol=1e-6)
    # Égalité parfaite -> p = 1.0
    assert mcnemar_exact_pvalue(5, 5) == 1.0
    assert mcnemar_exact_pvalue(0, 0) == 1.0


def test_loi25_anonymisation_blocker(tmp_path: Path):
    bad_csv = tmp_path / "nominatif.csv"
    bad_csv.write_text("Nom;test;Q1\nJean Tremblay;pré;A\nJean Tremblay;post;B\n", encoding="utf-8")
    with pytest.raises(ValueError, match="LOI 25"):
        analyze_dataset(bad_csv, mode="qcm", cle_str="Q1=B")

    bad_matricule = tmp_path / "matricule.csv"
    bad_matricule.write_text("ID;test;Q1\n204958123;pré;A\n204958123;post;B\n", encoding="utf-8")
    with pytest.raises(ValueError, match="LOI 25"):
        analyze_dataset(bad_matricule, mode="qcm", cle_str="Q1=B")


def test_qcm_distractor_csv_mapping_and_transitions(tmp_path: Path):
    sample = tmp_path / "classe.csv"
    rows = [
        "ID;test;Q1",
        "E01;pré;A", "E01;post;B",   # progrès
        "E02;pré;A", "E02;post;A",   # conception résistante sur A (QCM010)
        "E03;pré;A", "E03;post;A",   # conception résistante sur A (QCM010)
        "E04;pré;C", "E04;post;B",   # progrès
        "E05;pré;B", "E05;post;B",   # acquis stable
    ]
    sample.write_text("\n".join(rows), encoding="utf-8")
    res = analyze_dataset(
        sample,
        mode="qcm",
        cle_str="Q1=B",
        distracteurs_str="Q1:A=QCM010,C=QCM011",
    )
    assert res["n_paired"] == 5
    q1 = res["questions"][0]
    assert q1["pre_pct"] == 20.0
    assert q1["post_pct"] == 60.0
    assert math.isclose(q1["hake_g"], 0.50, rel_tol=1e-3)
    assert q1["transitions"]["progres"] == 2
    assert q1["transitions"]["conception_resistante"] == 2
    assert q1["transitions"]["acquis_stable"] == 1

    # Distracteur A est à 40 % au post-test -> déclenche une alerte liée à QCM010 avec son idée scientifique !
    assert len(res["resistant_conceptions"]) == 1
    al = res["resistant_conceptions"][0]
    assert al["misconception_code"] == "QCM010"
    assert "V_solution" in al["scientific_idea"]
