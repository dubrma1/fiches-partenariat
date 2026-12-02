---
name: pfeq-intervention-changement-conceptuel
description: >-
  Conçoit, bonifie et évalue des interventions de changement conceptuel et de raffinement des
  ressources intuitives (Knowledge in Pieces) au secondaire québécois (Sec. 1 à 5) : POE/POEE,
  approche dialogique (Talk Moves) et textes de réfutation KReC, ancrés de façon déterministe dans
  les 777 entrées CSV (BSCS, QC, p-prims diSessa, Génie/Chimie/Bio) sans jamais combler les trous.
---

# Ingénierie d'Intervention — POE, Approche Dialogique, KiP & Textes de Réfutation

## 1. Ancrage déterministe obligatoire & Non-comblement des vides
Toujours exécuter en premier :
```bash
python3 ../../scripts/query_pfeq_conceptions.py dossier --prog <PROGRAMME> --q "<CONCEPT>"
```
- **Interdiction de combler les trous** : Si une entrée CSV a `pda_ids = ""` (`HORS_PFEQ_SEC` ou `TRANSVERSAL_NON_PRESCRIT`) ou `scientific_idea = ""`, s'appuyer exclusivement sur `mecanisme_cognitif` et `piste_didactique_productive` tels que documentés dans le CSV et citer `reference_bibliographique`, sans inventer de rattachement fictif au PFEQ.
- **Exploitation productive des P-prims (*Knowledge in Pieces*, diSessa)** : Lorsqu'un p-prim est identifié (ex. `PP-01` *Primitif d'Ohm*, `PP-13` *Soutien passif* → `PP-17` *Springiness* / ponts souples de Minstrell), ne pas chercher à « détruire » l'intuition : concevoir une situation de pontage (*bridging analogy*) qui réoriente cette ressource intuitive vers son domaine de validité scientifique.

## 2. Trois modalités d'intervention fondées sur la recherche
1. **POE / POEE & Hybride Dialogique (*Talk Moves*)** : Prédiction + justification écrite individuelle → délibération neutre en dyades/triades (relances d'explicitation, reformulation, preuve) → observation rigoureuse → confrontation P/O → **institutionnalisation formelle par l'enseignant** (essentielle contre la contamination entre pairs observée dans `partenariat_uqam_fiches.csv`) → transfert.
2. **Texte de Réfutation (Architecture KReC en 6 blocs — Kendeou & O'Brien, 2014 ; Schroeder & Kucera, 2022, $g = 0{,}41$)** :
   - (A) Ancrage scientifique initial → (B) Alerte métacognitive sobre → (C) Conception/p-prim et bonnes raisons contextuelles → (D) Réfutation explicite + mécanisme causal/submicroscopique → (E) Consolidation + question de transfert inédite → (F) Déculpabilisation.
3. **Garde-fous neuroscientifiques stricts** : Zéro promesse sur le « cortex préfrontal », le « recâblage neuronal » ou « l'effacement » d'une conception.
