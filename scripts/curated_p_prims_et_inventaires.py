#!/usr/bin/env python3
"""
Référentiel curaté et déterministe pour l'intégration de :
- df1_p_prims_referentiel_general.csv (33 p-prims généraux : diSessa, Minstrell, Didiş Körhasan, Hoffman 2026)
- df2_p_prims_conceptions_genie_chimie_bio.csv (36 entrées : Génie mécanique Statics/Dynamics/Materials/FMCI/TTCI, Chimie Taber/Talanquer/Kind, Biologie Coley & Tanner/Gouvea & Simon)
- Répertoire des 7 grandes bases de données et inventaires internationaux de conceptions à explorer.

RÈGLE STRICTE D'ABSTENTION ÉPISTÉMIQUE (ZÉRO HALLUCINATION / ZÉRO INFÉRENCE FORCÉE) :
- Seules les correspondances directes et vérifiées avec des concepts effectivement prescrits dans les
  4 PDF officiels de la PDA secondaire du MEQ reçoivent des identifiants PDA-xxxxxxxx.
- Lorsqu'un concept relève du collégial/génie (ex. couple pur, efforts internes N/V/M, plan de coupe
  oblique, CIR, charges formelles de Lewis, succession écologique, fréquence propre sqrt(k/m)) ou
  constitue un primitif métacognitif/mathématique transversal sans item prescrit unique, les colonnes
  PDA (pda_ids, programmes_pfeq) sont OBLIGATOIREMENT laissées VIDES ("") avec un statut explicite
  HORS_PFEQ_SEC ou TRANSVERSAL_NON_PRESCRIT.
"""

# ---------------------------------------------------------------------------
# 1. Répertoire des 7 Bases de données et inventaires internationaux à conserver
# ---------------------------------------------------------------------------
REPERTOIRE_BASES_INVENTAIRES = [
    {
        "id_ressource": "DB-01",
        "nom_base_inventaire": "BSCS Science Assessment (ex-AAAS Project 2061) & MISCONCEPTIONBENCH (2026)",
        "domaines_couverts": "Physique, chimie, biologie, Terre, nature des sciences",
        "niveaux_cibles": "Primaire et secondaire",
        "interet_principal": "Plus de 1 000 items diagnostiques reliés à des misconceptions précises (également structurés dans MISCONCEPTIONBENCH, 2026).",
        "url_principale": "https://assessment.bscs.org/",
        "urls_complementaires": "https://aclanthology.org/2026.emnlp-main.712.pdf",
        "statut_entrepot": "Intégré (656 conceptions FR dans conceptions_unifiees_fr.csv)",
    },
    {
        "id_ressource": "DB-02",
        "nom_base_inventaire": "Best Evidence Science Teaching (BEST — University of York)",
        "domaines_couverts": "Biologie, chimie, physique",
        "niveaux_cibles": "Primaire et secondaire (7-16 ans)",
        "interet_principal": "Questions diagnostiques, cartes de progression et activités de remédiation fondées sur la recherche.",
        "url_principale": "https://www.stem.org.uk/resources/library/collection/440721/best-evidence-science-teaching",
        "urls_complementaires": "",
        "statut_entrepot": "Référencé à explorer (banque externe)",
    },
    {
        "id_ressource": "DB-03",
        "nom_base_inventaire": "MOSART (Harvard-Smithsonian)",
        "domaines_couverts": "Sciences physiques, vie, Terre et espace",
        "niveaux_cibles": "K-4, 5-8, 9-12",
        "interet_principal": "Tests élèves et enseignants mesurant la connaissance des distracteurs les plus fréquents.",
        "url_principale": "https://edinstruments.org/instruments/misconceptions-oriented-standards-based-assessment-resources-teachers-mosart",
        "urls_complementaires": "",
        "statut_entrepot": "Référencé à explorer (accès EdInstruments)",
    },
    {
        "id_ressource": "DB-04",
        "nom_base_inventaire": "PhysPort et Diagnoser (Facets — Minstrell)",
        "domaines_couverts": "Physique, thermodynamique, mécanique",
        "niveaux_cibles": "Secondaire et postsecondaire",
        "interet_principal": "Répertoire d'inventaires validés et taxonomie des facettes de pensée (Minstrell), très proche des P-prims.",
        "url_principale": "https://www.physport.org/assessments/",
        "urls_complementaires": "https://www.physport.org/methods/method.cfm?G=Diagnoser",
        "statut_entrepot": "Partiellement intégré (PP-01 à PP-33, FCI)",
    },
    {
        "id_ressource": "DB-05",
        "nom_base_inventaire": "Beyond Appearances (Royal Society of Chemistry — Vanessa Kind)",
        "domaines_couverts": "Chimie (11 thèmes : particulaire, liaisons, équilibres…)",
        "niveaux_cibles": "Secondaire (11-18 ans)",
        "interet_principal": "Synthèse de référence de Vanessa Kind sur les origines des conceptions en chimie.",
        "url_principale": "https://edu.rsc.org/resources/beyond-appearances-students-misconceptions-about-basic-chemical-ideas/2202.article",
        "urls_complementaires": "",
        "statut_entrepot": "Partiellement intégré (CH-01 à CH-12, SCM019/SCM020)",
    },
    {
        "id_ressource": "DB-06",
        "nom_base_inventaire": "Bio-MAPS (Cornell / Vision and Change)",
        "domaines_couverts": "Biologie générale, écologie-évolution, physiologie, moléculaire",
        "niveaux_cibles": "Fin secondaire / collégial",
        "interet_principal": "Suite d'évaluations diagnostiques alignées sur Vision and Change (GenBio, EcoEvo, Phys-MAPS).",
        "url_principale": "https://www.lassp.cornell.edu/natasha-holmes-group/resources/bio-maps",
        "urls_complementaires": "",
        "statut_entrepot": "Partiellement intégré (constructions cognitives BIO-01 à BIO-12)",
    },
    {
        "id_ressource": "DB-07",
        "nom_base_inventaire": "Inventaires de génie mécanique (LASSO FMCI, Statics CI, Dynamics CI, TTCI)",
        "domaines_couverts": "Statique, dynamique, matériaux, fluides, thermodynamique",
        "niveaux_cibles": "Secondaire avancé / collégial",
        "interet_principal": "Couvre précisément les angles morts habituels des référentiels scolaires classiques.",
        "url_principale": "https://lassoeducation.org/fluid-mechanics-concept-inventory/",
        "urls_complementaires": "https://andrew.cmu.edu/user/steif/papers/Statics_Concept_Inventory_Steif_Dantzler.pdf|http://fluid.ippt.gov.pl/ictam04/CD_ICTAM04/FSM7/12642/FSM7_12642.pdf|https://scholarworks.boisestate.edu/edtech_facpubs/30/",
        "statut_entrepot": "Intégré (GM-01 à GM-12)",
    },
]

# ---------------------------------------------------------------------------
# 2. Doublons exacts entre df1, df2 et BSCS fusionnés sans aucune perte de référence
#    Format : id_doublon -> (codes_cibles, justification, enrichissement_ref, enrichissement_url)
# ---------------------------------------------------------------------------
DF1_DF2_DEDUP_MERGES = {
    "GM-08": (
        ["PP-16"],
        "Même p-prim de diSessa (1993) « Rigidity / Rigidité infinie » présent dans df1 (PP-16) et df2 (GM-08) : exemples mécaniques et pistes fusionnés dans PP-16.",
        "diSessa (1993) [application Mécanique des matériaux : poutre métallique et jauges de déformation]",
        "https://natuurkundedidactiek.nl/wp-content/uploads/sites/224/2017/03/hbnd-w-03-04-INF-1-p-prims.pdf",
    ),
    "GM-09": (
        ["PP-05"],
        "Même conception « Force as a spinner » (force excentrée consommant la translation du centre de masse) : fusion dans PP-05 en conservant la source Dynamics Concept Inventory (Evans, Gray et al., 2004).",
        "diSessa (1993) ; Evans, Gray et al. (2004, Dynamics Concept Inventory)",
        "http://fluid.ippt.gov.pl/ictam04/CD_ICTAM04/FSM7/12642/FSM7_12642.pdf",
    ),
    "CH-06": (
        ["SCM010", "SCM027", "SCM029", "AMM022"],
        "Même conception de non-conservation de la masse lors d'une disparition visuelle (dissolution, combustion, gaz) déjà codée dans BSCS (SCM010, SCM027, SCM029, AMM022) : références ACS J. Chem. Educ. (2025) ajoutées sur SCM010.",
        "ACS Journal of Chemical Education (2025, KiP & Conservation of Mass)",
        "https://pubs.acs.org/jceda8/article/102/6/2268/3694198/Experimental-Study-on-Eliminating-Misconceptions",
    ),
    "CH-07": (
        ["SCM019", "SCM020"],
        "Cite explicitement les items BSCS SCM019 et SCM020 (dissolution ou changement d'état pris pour une réaction chimique) : références Kind (2004, RSC) et MISCONCEPTIONBENCH (2026) ajoutées sur SCM019 et SCM020.",
        "BSCS / AAAS Project 2061 (via MISCONCEPTIONBENCH 2026) ; Kind (2004, RSC Beyond Appearances)",
        "https://aclanthology.org/2026.emnlp-main.712.pdf",
    ),
}

# ---------------------------------------------------------------------------
# 3. Croisement déterministe et strict des 65 entrées uniques df1/df2 avec la PDA du MEQ
#    Format : code -> (domain_pfeq, statut_ancrage_pfeq, list_exact_pda_ids, codes_apparentes, justification_ancrage)
#    GARDE-FOU : Si statut in ("HORS_PFEQ_SEC", "TRANSVERSAL_NON_PRESCRIT"), list_exact_pda_ids DOIT être [] !
# ---------------------------------------------------------------------------
STRICT_DF1_DF2_PDA_MAP = {
    # ==================== df1 : P-PRIMS GÉNÉRAUX (PP-01 à PP-33) ====================
    "PP-01": ("Univers matériel", "COUVERT", ["PDA-5a5ac5e4", "PDA-5ce588df", "PDA-2aaf2367", "PDA-e87ff218"], [],
              "Ancrage direct sur la Loi d'Ohm (U = RI) et la 2e loi de Newton (F = ma)."),
    "PP-02": ("Univers matériel", "COUVERT", ["PDA-2aaf2367", "PDA-e87ff218", "PDA-d8ab00b1"], ["FMM114"],
              "Ancrage direct sur la 2e loi de Newton et la composition des vitesses (projectiles)."),
    "PP-03": ("Univers matériel", "COUVERT", ["PDA-226491d2", "PDA-8ef71685", "PDA-d8ab00b1"], ["FMM116"],
              "Ancrage direct sur l'addition vectorielle des forces (force résultante) et la déviation de trajectoire."),
    "PP-04": ("Univers matériel", "COUVERT", ["PDA-0f02f554", "PDA-2aaf2367"], ["FMM102", "FMM110", "FMM129"],
              "Ancrage direct sur le principe d'inertie (1re loi) et la relation force-accélération (2e loi) en Physique 5e."),
    "PP-05": ("Univers matériel", "HORS_PFEQ_SEC", [], [],
              "Dynamique rotationnelle d'un corps rigide étendu (moment de force / translation du centre de masse) : programme collégial (Physique NYA / Dynamics CI), non prescrit dans la PDA secondaire."),
    "PP-06": ("Univers matériel", "COUVERT", ["PDA-0f02f554", "PDA-a5d50900", "PDA-89078e93"], ["QCM002", "QCM023"],
              "Ancrage sur le principe d'inertie, la masse et la force de frottement."),
    "PP-07": ("Univers matériel", "COUVERT", ["PDA-d8ab00b1", "PDA-4ed6db84"], [],
              "Ancrage direct sur l'indépendance des mouvements horizontal et vertical d'un projectile (Physique 5e)."),
    "PP-08": ("Univers matériel", "COUVERT", ["PDA-0f02f554", "PDA-bda7125b", "PDA-a5d50900"], ["FMM090", "FMM106", "NGM009"],
              "Ancrage direct sur le principe d'inertie et la dissipation par frottement."),
    "PP-09": ("Univers matériel", "COUVERT", ["PDA-2dded89f", "PDA-ffa47702", "PDA-c79fee4f"], [],
              "Ancrage sur la relation entre puissance électrique consommée, tension, courant et énergie."),
    "PP-10": ("Univers matériel", "COUVERT", ["PDA-2aaf2367", "PDA-e87ff218", "PDA-3fed9166"], ["FMM117", "FMM120"],
              "Ancrage sur la simultanéité entre force appliquée et accélération (Physique 5e)."),
    "PP-11": ("Univers matériel", "COUVERT", ["PDA-b43e1beb", "PDA-e0d7f58e", "PDA-208aae55"], ["QCM028"],
              "Ancrage direct sur la pression dans les fluides et les différences de pression."),
    "PP-12": ("Univers matériel", "COUVERT", ["PDA-50e30908", "PDA-81e7bd73"], [],
              "Ancrage sur la déformation élastique (énergie emmagasinée) et le principe d'action-réaction."),
    "PP-13": ("Univers matériel", "COUVERT", ["PDA-81e7bd73", "PDA-8ef71685"], ["FMM091"],
              "Ancrage direct sur la force normale de soutien et la 3e loi de Newton en Physique 5e."),
    "PP-14": ("Univers matériel", "COUVERT", ["PDA-baf9d1f2", "PDA-0f02f554"], [],
              "Ancrage direct sur l'effet qualitatif d'une force centripète et le principe d'inertie en Physique 5e."),
    "PP-15": ("Univers matériel", "COUVERT", ["PDA-226491d2", "PDA-d31e5707", "PDA-0f02f554"], ["QCM023"],
              "Ancrage direct sur l'équilibre des forces (force résultante nulle) et le mouvement rectiligne uniforme."),
    "PP-16": ("Univers technologique", "COUVERT", ["PDA-5dfffe4c", "PDA-98f1874f", "PDA-50e30908"], ["QCT001", "QCT002"],
              "Ancrage sur les contraintes mécaniques, les propriétés mécaniques des matériaux (élasticité/rigidité) et la déformation élastique."),
    "PP-17": ("Univers matériel", "COUVERT", ["PDA-50e30908", "PDA-ec5a4f3a", "PDA-98f1874f"], [],
              "Ancrage direct sur la déformation d'un ressort hélicoïdal (Physique 5e) et l'élasticité des matériaux."),
    "PP-18": ("Nature des sciences", "TRANSVERSAL_NON_PRESCRIT", [], [],
              "Primitif systémique général d'équilibre sans concept prescrit unique dans la PDA secondaire."),
    "PP-19": ("Nature des sciences", "TRANSVERSAL_NON_PRESCRIT", [], [],
              "Primitif général de réponse linéaire aux faibles perturbations, non rattaché à un item unique de la PDA."),
    "PP-20": ("Univers matériel", "COUVERT", ["PDA-d31e5707", "PDA-226491d2", "PDA-81e7bd73"], ["QCM024"],
              "Ancrage direct sur la force équilibrante, la force résultante et la distinction avec la 3e loi de Newton."),
    "PP-21": ("Univers matériel", "COUVERT", ["PDA-a5d50900", "PDA-e20f955a"], ["FMM116"],
              "Ancrage sur le seuil de frottement et l'analyse des forces lors d'un lancer vertical / chute libre."),
    "PP-22": ("Nature des sciences", "TRANSVERSAL_NON_PRESCRIT", [], [],
              "Schème algébrique transversal de compensation/symétrie, sans concept disciplinaire unique."),
    "PP-23": ("Univers matériel", "COUVERT", ["PDA-226491d2", "PDA-d31e5707"], ["FMM094"],
              "Ancrage sur l'annulation vectorielle des forces opposées (force résultante et équilibrante)."),
    "PP-24": ("Univers matériel", "COUVERT", ["PDA-f58425d5", "PDA-63423b4c"], [],
              "Ancrage sur le déplacement de l'état d'équilibre chimique (principe de Le Chatelier, Chimie 5e)."),
    "PP-25": ("Univers matériel", "COUVERT", ["PDA-81e7bd73", "PDA-226491d2"], [],
              "Ancrage sur la rupture d'équilibre des forces et la 3e loi de Newton (quantité de mouvement hors PDA secondaire)."),
    "PP-26": ("Univers matériel", "COUVERT", ["PDA-d8ab00b1", "PDA-4ed6db84"], ["QCM025"],
              "Ancrage direct sur le mouvement des projectiles lancés/lâchés d'un référentiel en translation (Physique 5e)."),
    "PP-27": ("Univers matériel", "HORS_PFEQ_SEC", [], [],
              "Stabilité dynamique à basse vitesse et effet gyroscopique : non prescrits dans la PDA secondaire."),
    "PP-28": ("Univers matériel", "COUVERT", ["PDA-305f427b", "PDA-bff9f21b"], [],
              "Ancrage direct sur la fréquence d'une onde sonore et la hauteur du son (ST 3e)."),
    "PP-29": ("Univers matériel", "HORS_PFEQ_SEC", [], [],
              "Fréquence propre d'oscillation en fonction de la constante de raideur k : programme collégial (Ondes NYC), non prescrit au secondaire."),
    "PP-30": ("Terre et espace", "COUVERT", ["PDA-7985e422", "PDA-e034101d"], ["WCM094", "WCM070"],
              "Ancrage direct sur l'explication des saisons (inclinaison vs distance Terre-Soleil) et la gravitation universelle."),
    "PP-31": ("Univers matériel", "COUVERT", ["PDA-e20f955a", "PDA-1ca93ffe", "PDA-e034101d"], [],
              "Ancrage direct sur la chute libre (accélération indépendante de la masse) et la force gravitationnelle."),
    "PP-32": ("Univers matériel", "COUVERT", ["PDA-81e7bd73", "PDA-8ef71685"], ["FMM091"],
              "Ancrage direct sur l'action mécanique exercée par des objets passifs/inanimés (force normale, tension, 3e loi)."),
    "PP-33": ("Nature des sciences", "TRANSVERSAL_NON_PRESCRIT", [], [],
              "Heuristique mathématique et cognitive transversale de monotonie linéaire (covariation directe par défaut)."),

    # ==================== df2 : GÉNIE MÉCANIQUE (GM-01 à GM-12, hors GM-08/GM-09 fusionnés) ====================
    "GM-01": ("Univers technologique", "HORS_PFEQ_SEC", [], [],
              "Équivalence statique entre force et couple pur (bilan vectoriel des moments) : Statique collégiale / universitaire (Statics CI), absente de la PDA secondaire."),
    "GM-02": ("Univers technologique", "HORS_PFEQ_SEC", [], [],
              "Propriété de vecteur libre d'un couple pur sur un corps rigide : Statique collégiale / universitaire (Statics CI), absente de la PDA secondaire."),
    "GM-03": ("Univers technologique", "PARTIEL", ["PDA-995842fd", "PDA-9e93bd0a"], ["QCT008"],
              "Couverture partielle : la PDA secondaire prescrit les degrés de liberté et le guidage cinématique (STE-4e/ATS-4e), mais pas le calcul des forces de réaction aux appuis."),
    "GM-04": ("Univers matériel", "COUVERT", ["PDA-8ef71685", "PDA-226491d2"], [],
              "Ancrage direct en Physique 5e (Dynamique) : représenter les forces externes qui s'exercent sur un corps isolé à l'aide de vecteurs."),
    "GM-05": ("Univers technologique", "PARTIEL", ["PDA-ddcfe097", "PDA-642732fd", "PDA-c8a1a8ee"], ["QCT004"],
              "Couverture partielle : la PDA secondaire aborde qualitativement l'équilibre et l'avantage mécanique des leviers, sans formaliser l'équation d'équilibre des moments."),
    "GM-06": ("Univers technologique", "HORS_PFEQ_SEC", [], [],
              "Contraintes normale et de cisaillement sur un plan de coupe interne oblique : Résistance des matériaux (collégial / génie), hors PDA secondaire."),
    "GM-07": ("Univers technologique", "HORS_PFEQ_SEC", [], [],
              "Diagrammes d'efforts internes (N, V, M) et distribution des contraintes sur une section droite : Résistance des matériaux (collégial / génie), hors PDA secondaire."),
    "GM-10": ("Univers technologique", "HORS_PFEQ_SEC", [], [],
              "Centre Instantané de Rotation (CIR) et accélération cycloïdale de roulement sans glissement : Cinématique des corps rigides (collégial / génie), hors PDA secondaire."),
    "GM-11": ("Univers matériel", "COUVERT", ["PDA-23960959", "PDA-460b6d34"], [],
              "Ancrage direct sur le Principe de Bernoulli dans la PDA secondaire (SE-4e : relation entre la vitesse d'un fluide et sa pression)."),
    "GM-12": ("Univers matériel", "COUVERT", ["PDA-bd37b4d8", "PDA-5409da7b", "PDA-a7c986cd", "PDA-ffa47702"], ["QCM029"],
              "Ancrage direct sur la distinction chaleur/température, la variation d'énergie thermique et la distinction puissance (taux) vs énergie."),

    # ==================== df2 : CHIMIE (CH-01 à CH-12, hors CH-06/CH-07 fusionnés) ====================
    "CH-01": ("Univers matériel", "COUVERT", ["PDA-9b136f89", "PDA-06265d42"], ["AMM015"],
              "Ancrage direct sur le modèle particulaire (qualités et limites : distinction entre propriétés macroscopiques émergentes et particules)."),
    "CH-02": ("Univers matériel", "COUVERT", ["PDA-7e3bd907", "PDA-8e6bf792", "PDA-337d5b3b"], [],
              "Ancrage sur l'agitation thermique des particules, la dissolution et les transformations chimiques spontanées."),
    "CH-03": ("Univers matériel", "COUVERT", ["PDA-c514f866", "PDA-72d7f78c"], ["QCM012"],
              "Ancrage sur l'explication d'un changement chimique (réarrangement mutuel) et la réactivité acide-métal."),
    "CH-04": ("Univers matériel", "COUVERT", ["PDA-13e1782c", "PDA-d0eb2754", "PDA-1cc6b054"], [],
              "Ancrage direct en Chimie 5e sur l'énergie d'activation, le bilan enthalpique des liaisons et l'effet de la nature des réactifs."),
    "CH-05": ("Univers matériel", "COUVERT", ["PDA-f58425d5", "PDA-a1cc6208"], [],
              "Ancrage direct en Chimie 5e sur la nature dynamique de l'état d'équilibre chimique (vitesses directe et inverse égales et non nulles) et la liaison chimique."),
    "CH-08": ("Univers matériel", "COUVERT", ["PDA-4c4fadb6", "PDA-bba97d6d", "PDA-72d7f78c"], [],
              "Ancrage sur l'identification des liaisons ioniques/covalentes et la reconnaissance des acides, bases et sels à partir de leur formule."),
    "CH-09": ("Univers matériel", "COUVERT", ["PDA-edd0d6ea", "PDA-ed758675"], [],
              "Ancrage direct en Chimie 5e sur la force des électrolytes et l'association de la force des acides et des bases à leur constante Ka/Kb."),
    "CH-10": ("Univers matériel", "PARTIEL", ["PDA-d0eb2754", "PDA-1e72d897"], ["QCM030"],
              "Couverture partielle : l'enthalpie de réaction est vue en Chimie 5e, mais la stabilité thermodynamique relative des liaisons multiples relève surtout du collégial."),
    "CH-11": ("Univers matériel", "HORS_PFEQ_SEC", [], [],
              "Charges formelles et structures de Lewis moléculaires polyatomiques : Chimie générale collégiale (NYA) ; la PDA secondaire se limite aux électrons de valence d'atomes neutres."),
    "CH-12": ("Univers matériel", "COUVERT", ["PDA-78f6ce0d", "PDA-78221ec7", "PDA-685afbdd"], [],
              "Ancrage direct sur le concept de solubilité (ST-3e/4e) et la constante du produit de solubilité Kps (Chimie 5e)."),

    # ==================== df2 : BIOLOGIE (BIO-01 à BIO-12) ====================
    "BIO-01": ("Univers vivant", "COUVERT", ["PDA-e59324e1", "PDA-b1122a28", "PDA-5edf825c"], ["ENM031", "ENM047"],
              "Ancrage direct sur la sélection naturelle et les adaptations physiques et comportementales."),
    "BIO-02": ("Univers vivant", "COUVERT", ["PDA-e59324e1", "PDA-b1122a28"], ["ENM031"],
              "Ancrage direct sur le mécanisme non finaliste de la sélection naturelle."),
    "BIO-03": ("Univers vivant", "COUVERT", ["PDA-11290d16", "PDA-53f46df6"], [],
              "Ancrage direct sur les intrants et extrants de la photosynthèse et de la respiration cellulaire."),
    "BIO-04": ("Univers vivant", "COUVERT", ["PDA-a9cdb2cf", "PDA-5e4954b1", "PDA-e696dd21"], [],
              "Ancrage sur le rôle de l'ADN et les mécanismes de transcription/traduction dans la synthèse des protéines (STE-4e)."),
    "BIO-05": ("Univers vivant", "COUVERT", ["PDA-e7d488f5", "PDA-e59324e1"], [],
              "Ancrage direct sur les étapes de l'évolution des êtres vivants et la sélection naturelle."),
    "BIO-06": ("Univers vivant", "COUVERT", ["PDA-9bd24e27", "PDA-e59324e1"], ["ENM028", "ENM029"],
              "Ancrage direct sur la distinction population/espèce et la variabilité intraspécifique requise par la sélection naturelle."),
    "BIO-07": ("Univers vivant", "COUVERT", ["PDA-8fac1ec4", "PDA-e696dd21", "PDA-a9cdb2cf"], ["RHM020"],
              "Ancrage direct sur la présence du même génome (ADN/chromosomes) dans les cellules somatiques différenciées."),
    "BIO-08": ("Univers vivant", "COUVERT", ["PDA-56ea0956", "PDA-e696dd21"], [],
              "Ancrage sur la définition d'un gène et la transmission des caractères héréditaires."),
    "BIO-09": ("Univers vivant", "HORS_PFEQ_SEC", [], [],
              "Succession écologique naturelle à long terme (atterrissement d'un milieu humide) : non prescrite dans la PDA secondaire (qui ne couvre que les perturbations ponctuelles)."),
    "BIO-10": ("Univers vivant", "COUVERT", ["PDA-d8e187dc", "PDA-5edf825c"], [],
              "Ancrage sur les caractéristiques du vivant (réaction aux stimuli, phototropisme) sans anthropomorphisme."),
    "BIO-11": ("Univers vivant", "COUVERT", ["PDA-f2094f53", "PDA-2a4a28ff", "PDA-b43e1beb"], ["QCV001"],
              "Ancrage sur le fonctionnement mécaniste des systèmes circulatoire et respiratoire en lien avec les différences de pression (ST-3e)."),
    "BIO-12": ("Nature des sciences", "TRANSVERSAL_NON_PRESCRIT", [], [],
              "Principe psychocognitif transversal d'activation contextuelle (Knowledge in Pieces) guidant la formulation des questions diagnostiques, sans concept PDA unique."),
}
