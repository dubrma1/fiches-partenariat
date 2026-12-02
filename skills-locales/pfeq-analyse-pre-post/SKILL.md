---
name: pfeq-analyse-pre-post
description: >-
  Analyse de façon déterministe les résultats anonymisés d'un pré-test et d'un post-test appariés
  (Sec. 1 à Sec. 5) via scripts/analyse_pre_post_v2.py (gain normalisé de Hake <g>, test exact de
  McNemar, test t pairé et d de Cohen sur score global, Loi 25) et relie les distracteurs
  persistants aux 777 conceptions/p-prims du fichier maître CSV sans extrapoler les champs vides.
---

# Analyse Statistique Pré/Post & Remédiation Déterministe (v2 — Sec. 1 à 5)

## 1. Confidentialité Loi 25 & Calcul Python obligatoire
- Vérifier d'abord l'absence totale de noms, prénoms, courriels ou matricules (arrêt immédiat si présents).
- Exécuter systématiquement le moteur déterministe :
  ```bash
  python3 ../../scripts/analyse_pre_post_v2.py <fichier.csv> \
    --mode qcm \
    --cle "Q1=B,Q2=A,..." \
    --distracteurs "Q1:A=QCM010,C=PP-11;Q2:B=PTM010"
  ```

## 2. Interprétation rigoureuse et respect des trous de données
1. **Indicateurs** : Gain normalisé de Hake $\langle g \rangle$ et test exact de McNemar par item QCM ; *d* de Cohen apparié et test *t* pairé sur le score global ; matrice des 5 transitions individuelles (*Progrès, Acquis stable, Conception résistante, Conception déplacée, Régression*).
2. **Diagnostic par code CSV (`BSCS`, `QC*`, `PP-*`, `GM-*`, `CH-*`, `BIO-*`)** :
   - Pour tout distracteur choisi par $\ge 20\,\%$ des élèves au post-test, inspecter l'entrée complète via `python3 ../../scripts/query_pfeq_conceptions.py code --id <CODE>`.
   - S'appuyer sur `scientific_idea` ou `piste_didactique_productive` et citer `reference_bibliographique`.
   - **Abstention épistémique** : Si `pda_ids` ou `uqam_fiche_ids` est vide sur ce code, ne jamais inventer de lien curriculaire ni d'étude fictive ; indiquer simplement les données effectivement présentes dans le CSV.
