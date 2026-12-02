---
name: pfeq-tests-qui-parlent
description: >-
  Conçoit, évalue et améliore des pré-tests et post-tests diagnostiques non notés en science et
  technologie (Sec. 1 à Sec. 5 — les 10 programmes MEQ) où chaque question cible une manifestation
  vérifiée de la PDA et où chaque distracteur est mappé à un code réel du fichier maître de 777
  conceptions/p-prims (BSCS, QC, diSessa, Génie/Chimie/Bio), sans jamais forcer un item hors PFEQ.
---

# Tests Diagnostiques « Qui Parlent » (777 Entrées Codées CSV — Sec. 1 à 5)

## Règles non négociables & Abstention épistémique
1. **Zéro distracteur inventé et zéro comblement artificiel** : Exécuter d'abord :
   ```bash
   python3 ../../scripts/query_pfeq_conceptions.py dossier --prog <PROGRAMME> --q "<CONCEPT>"
   ```
   - N'inclure au programme secondaire **que** des manifestations présentes dans la PDA du niveau (`COUVERT` ou `PARTIEL` explicitement nuancé). Ne **jamais** créer une question secondaire sur un item marqué `HORS_PFEQ_SEC` sans avertir qu'il relève du collégial/enrichissement.
   - Chaque distracteur doit citer son `misconception_code` exact (`PTM010`, `QCM010`, `QCT006`, `PP-04`, `CH-08`, `BIO-02`, etc.) et sa `reference_bibliographique`. Si le CSV contient moins de 3 distracteurs documentés pour une notion précise, **ne pas inventer de pseudo-code** : proposer moins d'options (ex. 3 choix ou question ouverte à 2 volets) ou marquer explicitement `[DISTRACTEUR_HORS_BASE_A_VALIDER]`.
2. **Dépistage formatif non noté & Loi 25** : Même questionnaire au pré-test et au post-test (avec ajout d'un 2e volet de justification écrite et d'une question de transfert au post-test ; voir aussi `BIO-12` *Dynamic framing* de Gouvea & Simon, 2018 sur la sensibilité au cadrage de l'énoncé). Code d'appariement anonyme obligatoire. Aucune alerte métacognitive au pré-test.
3. **Orientation vers les inventaires validés** : Lorsque pertinent (mécanique, thermodynamique, chimie, biologie), signaler les inventaires internationaux répertoriés via `python3 ../../scripts/query_pfeq_conceptions.py bases` (BSCS/MISCONCEPTIONBENCH, BEST York, MOSART, PhysPort/Diagnoser, Beyond Appearances RSC, Bio-MAPS, LASSO FMCI/Statics/Dynamics/TTCI).

## Livraison prête pour l'analyse statistique v2
Fournir systématiquement le guide enseignant (référence scientifique de chaque distracteur) ainsi que la commande exacte pour `analyse_pre_post_v2.py` :
```bash
python3 scripts/analyse_pre_post_v2.py mes_resultats.csv \
  --cle "Q1=B,Q2=D,..." \
  --distracteurs "Q1:A=QCM010,C=PP-11,D=QCM009;Q2:A=..."
```
