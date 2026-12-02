# Refactoring Data-First — `fiches-partenariat` (UQAM / RÉCIT-MST × BSCS × P-prims/CI × PDA PFEQ)

Ce dépôt regroupe l'entrepôt relationnel déterministe en **DataFrames CSV** (avec politique stricte de **non-comblement des trous**), l'**observatoire web hors ligne (`file://`)**, le **moteur statistique pré/post v2**, les **4 compétences locales agentiques** et le **paquet d'export pour Gems Google Gemini Web**, tout en conservant `../BSCS-Assessment` **100 % intact**.

## Arborescence et données maîtres

- **`data/` — Entrepôt tabulaire unique (UTF-8 BOM, séparateur `;`)**
  - `sources_bscs_pda/` & `sources_p_prims/` : Copies immuables vérifiées par SHA-256 des tables BSCS/PDA et des fichiers `df1_p_prims_referentiel_general.csv` (33 p-prims) et `df2_p_prims_conceptions_genie_chimie_bio.csv` (36 entrées).
  - **`conceptions_unifiees_fr.csv` (777 entrées uniques)** :
    - `656` conceptions AAAS/BSCS (`BSCS_AAAS`)
    - `56` conceptions québécoises PFEQ/Univers technologique (`QC_EXT`)
    - `33` p-prims généraux de diSessa/Minstrell/Didiş Körhasan/Hoffman (`DF1_PPRIMS`)
    - `32` entrées uniques Génie mécanique (Statics/Dynamics/Materials/FMCI/TTCI), Chimie (Taber/Talanquer/Kind) et Biologie (Coley & Tanner/Gouvea & Simon) (`DF2_GENIE_CHIMIE_BIO`), les 4 doublons exacts (`GM-08`, `GM-09`, `CH-06`, `CH-07`) étant fusionnés sans perte de référence et journalisés dans `deduplication_df1_df2_audit.csv`.
    - **Ancrage PFEQ strict (zéro hallucination)** : `741 COUVERT`, `20 PARTIEL`, `11 HORS_PFEQ_SEC` et `5 TRANSVERSAL_NON_PRESCRIT` (dont les champs `pda_ids` et `programmes_pfeq` demeurent strictement vides `""`).
  - `conceptions_x_pfeq_pda_liens.csv` : **1 936 liens N-N vérifiés** couvrant **358 / 810 manifestations PDA**.
  - `repertoire_bases_inventaires_conceptions.csv` : Répertoire structuré des **7 grandes bases et inventaires internationaux** (BSCS/MISCONCEPTIONBENCH 2026, BEST York, MOSART, PhysPort/Diagnoser, Beyond Appearances RSC, Bio-MAPS, LASSO FMCI/Statics/Dynamics/TTCI).
  - `partenariat_uqam_fiches.csv`, `partenariat_x_pda_conceptions.csv`, `epreuves_difficulte_qc.csv`, `conceptions_mapping_recit.csv`, `conceptions_exclues_audit.csv`.
- **`app-partenariat/`** : Observatoire Web ES6 100 % hors ligne (`file://`), Charte Québec (`theme-quebec.css`), 4 vues incluant le filtrage par statut PFEQ et la table des 7 inventaires internationaux.
- **`scripts/`** : `build_data_warehouse.py`, `query_pfeq_conceptions.py` (`dossier`, `code`, `bases`), `analyse_pre_post_v2.py`.
- **`skills-locales/`** : 4 compétences Data-First soumises à la règle d'abstention épistémique.
- **`export-gem-gemini-web/`** : Instructions système anti-comblement + 8 fichiers `knowledge/` + `Gem_PartenarIA_DataFirst_v2.zip`.
- **`tests/`** : Suite `pytest` vérifiant l'intégrité des clés, la préservation de `BSCS-Assessment`, la vacuité stricte des champs `HORS_PFEQ_SEC` / `TRANSVERSAL_NON_PRESCRIT`, les références bibliographiques et les calculs statistiques.
