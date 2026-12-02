# Dictionnaire des Schémas CSV, Référentiels Internationaux & Protocoles Didactiques (PartenarIA v2)

Ce document définit le contrat de données strict des CSV joints (séparateur `;`, UTF-8), le répertoire des bases scientifiques internationales et les protocoles didactiques.

---

## 1. Règle stricte de lecture des CSV (Zéro comblement des trous)

- **Séparateur** : point-virgule `;`.
- **Cellule vide (`""`)** : signifie **absence de donnée vérifiée** ou **non-applicabilité curriculaire**. Ne **jamais** estimer une prévalence absente, ne **jamais** inventer un `id_manifestation` ou un `numero_item_pfeq` lorsqu'il est vide, et ne **jamais** forcer un rattachement au PFEQ secondaire lorsque `statut_ancrage_pfeq` vaut `HORS_PFEQ_SEC` ou `TRANSVERSAL_NON_PRESCRIT`.

### Schéma du fichier maître `03_conceptions_unifiees_fr.csv` (777 entrées uniques)
- `misconception_code` : Clé primaire unique :
  - `BSCS_AAAS` (656 codes : `PTM005`, `FMM090`, `SCM019`, `ENM028`, `RHM020`…)
  - `QC_EXT` (56 codes québécois : `QCM001..031`, `QCT001..014` Univers technologique, `QCV001..006`, `QCE001..002`, `QCD001..003`)
  - `DF1_PPRIMS` (33 primitifs phénoménologiques : `PP-01` à `PP-33`)
  - `DF2_GENIE_CHIMIE_BIO` (32 entrées uniques : `GM-01..07, GM-10..12`, `CH-01..05, CH-08..12`, `BIO-01..12` ; les 4 doublons exacts `GM-08`, `GM-09`, `CH-06`, `CH-07` sont fusionnés dans `PP-16`, `PP-05`, `SCM010` et `SCM019/SCM020` avec conservation intégrale des références).
- `type_ressource_cognitive` : Distingue `Conception spécifique / Misconception`, `P-prim (Primitif phénoménologique)`, `Heuristique intuitive`, `Construction cognitive (Cognitive construal)` et `Dynamique d'activation (Knowledge in Pieces)`.
- `nom_concept_ou_p_prim` : Nom canonique du p-prim ou de l'heuristique (vide pour les items descriptifs BSCS/QC).
- `mecanisme_cognitif` : Schématisation cognitive sous-jacente (issue de `df1`/`df2`, vide sinon).
- `misconception_text` : Énoncé de la conception ou manifestation concrète chez l'élève.
- `scientific_idea` : Modèle scientifique cible explicite (BSCS/QC) — vide pour `df1`/`df2` qui renseignent `piste_didactique_productive`.
- `piste_didactique_productive` : Levier pédagogique issu de la recherche pour raffiner ou réorienter le p-prim/heuristique.
- `statut_ancrage_pfeq` :
  - `COUVERT` (741) : concept directement prescrit dans `02_pfeq_pda_reference_science_secondaire.csv`.
  - `PARTIEL` (20) : seul un prérequis qualitatif existe au secondaire (ex. `GM-03` degrés de liberté sans calcul des réactions d'appui ; `GM-05` leviers qualitatifs sans $\sum M = 0$).
  - `HORS_PFEQ_SEC` (11) : relève du collégial/génie (`GM-01`, `GM-02`, `GM-06`, `GM-07`, `GM-10`, `PP-05`, `PP-27`, `PP-29`, `CH-11`, `BIO-09`, + 1 BSCS) → `pda_ids` et `programmes_pfeq` **vides**.
  - `TRANSVERSAL_NON_PRESCRIT` (5) : primitif transversal sans item PDA unique (`PP-18`, `PP-19`, `PP-22`, `PP-33`, `BIO-12`) → `pda_ids` et `programmes_pfeq` **vides**.
- `reference_bibliographique` & `source_url` : Références académiques exactes à conserver dans toute citation.

---

## 2. Répertoire des Bases de Données et Inventaires de Conceptions à Explorer (`08_repertoire_bases_inventaires_conceptions.csv`)

| Base / Ressource | Domaines couverts | Niveaux | Intérêt principal |
| :--- | :--- | :--- | :--- |
| **[BSCS Science Assessment](https://assessment.bscs.org/)** *(ex-AAAS Project 2061)* | Physique, chimie, biologie, Terre, nature des sciences | Primaire et secondaire | Plus de 1 000 items diagnostiques reliés à des misconceptions précises (également structurés dans [MISCONCEPTIONBENCH, 2026](https://aclanthology.org/2026.emnlp-main.712.pdf)). |
| **[Best Evidence Science Teaching (BEST)](https://www.stem.org.uk/resources/library/collection/440721/best-evidence-science-teaching)** *(Univ. of York)* | Biologie, chimie, physique | Primaire et secondaire (7-16 ans) | Questions diagnostiques, cartes de progression et activités de remédiation fondées sur la recherche. |
| **[MOSART](https://edinstruments.org/instruments/misconceptions-oriented-standards-based-assessment-resources-teachers-mosart)** *(Harvard-Smithsonian)* | Sciences physiques, vie, Terre et espace | K-4, 5-8, 9-12 | Tests élèves et enseignants mesurant la connaissance des distracteurs les plus fréquents. |
| **[PhysPort](https://www.physport.org/assessments/)** et **[Diagnoser (Facets)](https://www.physport.org/methods/method.cfm?G=Diagnoser)** | Physique, thermodynamique, mécanique | Secondaire et postsecondaire | Répertoire d'inventaires validés et taxonomie des facettes de pensée (Minstrell), très proche des P-prims. |
| **[Beyond Appearances (RSC)](https://edu.rsc.org/resources/beyond-appearances-students-misconceptions-about-basic-chemical-ideas/2202.article)** | Chimie (11 thèmes : particulaire, liaisons, équilibres…) | Secondaire (11-18 ans) | Synthèse de référence de Vanessa Kind sur les origines des conceptions en chimie. |
| **[Bio-MAPS](https://www.lassp.cornell.edu/natasha-holmes-group/resources/bio-maps)** | Biologie générale, écologie-évolution, physiologie, moléculaire | Fin secondaire / collégial | Suite d'évaluations diagnostiques alignées sur *Vision and Change* (GenBio, EcoEvo, Phys-MAPS). |
| **Inventaires de génie mécanique** ([LASSO FMCI](https://lassoeducation.org/fluid-mechanics-concept-inventory/), [Statics CI](https://andrew.cmu.edu/user/steif/papers/Statics_Concept_Inventory_Steif_Dantzler.pdf), [Dynamics CI](http://fluid.ippt.gov.pl/ictam04/CD_ICTAM04/FSM7/12642/FSM7_12642.pdf), [TTCI](https://scholarworks.boisestate.edu/edtech_facpubs/30/)) | Statique, dynamique, matériaux, fluides, thermodynamique | Secondaire avancé / collégial | Couvre précisément les angles morts habituels des référentiels scolaires classiques. |

---

## 3. Protocoles Didactiques Opérationnels

### A. Filtre épistémologique en 5 questions (« Conception, P-prim ou autre chose ? »)
1. Affirmation sur ce qu'un phénomène/objet *est* ou *fait* ?
2. Écart avec le modèle scientifique/technologique admis ?
3. Ancrage dans un mécanisme explicatif ou un p-prim cohérent ?
4. Résistance probable à un simple rappel magistral ?
5. Impact direct sur l'apprentissage conceptuel ?

### B. Tests diagnostiques à deux volets (*Two-Tier*) & Cadrage dynamique (`BIO-12`)
- Même questionnaire court (6–12 items, non noté, code anonyme Loi 25) au pré-test et au post-test ; ajouter au post-test un volet de justification écrite et une question de transfert.
- Chaque distracteur cite son `misconception_code` du CSV `03`. Tenir compte de `BIO-12` (Gouvea & Simon, 2018) : éviter les formulations téléologiques rapides qui induisent artificiellement l'erreur.

### C. POE / Approche Dialogique (*Talk Moves*) / Pontage des P-prims / Texte de Réfutation KReC
- **POE & Talk Moves** : Prédiction + justification écrite individuelle → délibération neutre → observation rigoureuse → confrontation P/O → **institutionnalisation formelle par l'enseignant** → transfert.
- **Texte de réfutation KReC (6 blocs)** : (1) Ancrage scientifique initial → (2) Alerte métacognitive sobre (sans neuromythe) → (3) Conception/p-prim et plausibilité quotidienne → (4) Réfutation causale explicite → (5) Consolidation + transfert inédit → (6) Déculpabilisation.

### D. Analyse Statistique Pré/Post (Standards Inventaires de Concepts)
- **Par item QCM dichotomique** : Gain normalisé de Hake $\langle g \rangle = \frac{\%\text{post} - \%\text{pré}}{100 - \%\text{pré}}$ (si $\%\text{post} \ge \%\text{pré}$, sinon perte $c = \frac{\%\text{post} - \%\text{pré}}{\%\text{pré}}$) + **test exact binomial bilatéral de McNemar** sur les paires discordantes $(b, c)$ + matrice des 5 transitions.
- **Sur le score global (ou Likert)** : *d* de Cohen apparié ($\bar{\Delta} / s_\Delta$) + test *t* de Student pairé.
