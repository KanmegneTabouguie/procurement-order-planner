# PRD : Planificateur de commande achats (#4)

- **Rôle BMAD :** Product Manager (PRD)
- **Projet :** #4 (Niveau 1, patterns de raisonnement) · mono-agent · Supply chain / Procurement
- **Date :** 2026-12-11 · **Statut :** brouillon (revu)
- **Entrées :** [project-brief.md](project-brief.md) · **Version anglaise :** [prd.md](prd.md)

## 1. Résumé
Un agent **Plan-and-Execute (ReWOO)** qui transforme une réquisition d'achat **en langage naturel**
("il me faut 500 unités de SKU-123 pour mars, budget 10k EUR") en une **recommandation de bon de
commande groundée** : le Planner lit la demande et écrit un plan une seule fois (quels outils
s'appliquent, avec les paramètres extraits), du code déterministe exécute les outils, et un Solver
compose la recommandation (fournisseur faisable le moins cher, quantité, coût rendu, livraison prévue,
drapeaux de risque). Il **escalade** plutôt que de recommander une commande infaisable ou non groundée.
Un **pipeline 100 % déterministe (sans LLM)** sert de référence, et la recommandation de l'agent doit
lui être **égale** (preuve d'équivalence, comme #2/#3). La Phase 2 ajoute la moitié **Execute** : sur
approbation d'un humain, il **règle le PO en Stripe test mode**, sous sa **propre identité à moindre
privilège** et un gate d'approbation dur. Il apprend Plan-and-Execute, ReWOO, le control-flow
déterministe, les effets de bord sûrs et l'identité d'agent, au-dessus de #2 et #3.

> **Mise à jour de décision (Odoo + Authentik).** L'Execute de Phase 2 est la **vraie écriture achats :
> créer un Purchase Order dans Odoo (brouillon), qu'un humain confirme** (brouillon -> purchase d'Odoo =
> approbation = SoD) ; l'agent est un **service account Odoo gouverné par Authentik** (création seule, ne
> peut pas confirmer). Les mentions Stripe test mode ci-dessous (FR12, §5 PaymentResult, §8) sont un
> **règlement optionnel** ultérieur, pas la Phase 2 primaire. Design faisant foi : architecture
> AD7/AD8/AD13/AD14.

## 2. Objectifs et non-objectifs
**Objectifs**
- Transformer une réquisition **en langage naturel** en recommandation de PO **groundée et faisable**,
  ou **escalader**.
- Rendre « aucun chiffre inventé » et « aucune commande infaisable » **structurels** : chiffres issus
  d'outils, faisabilité et classement par le code ; la recommandation doit **égaler celle du pipeline
  déterministe**.
- Enseigner **ReWOO** (planifier une fois, exécuter, résoudre) et mesurer son coût **FinOps** contre
  deux baselines : un agent **ReAct** pas-à-pas et un **pipeline déterministe sans LLM**.
- Phase 2 : un **actionneur sûr** (Stripe test mode) avec **approbation humaine + identité agent +
  idempotence**.

**Non-objectifs**
- Pas de paiement live (hors test) ; pas d'écriture ERP / système fournisseur ; pas d'envoi réel de PO.
- Pas de négociation multi-agents (#7+) ; pas de RAG sur docs fournisseurs (#10) ; pas de ML de demande
  (#15+) ; pas de replanification automatique (post-MVP) ; pas de mémoire long terme.

## 3. Utilisateurs
| Utilisateur | Besoin |
|-------------|--------|
| Acheteur / responsable achats | une recommandation de PO fiable à approuver ou rejeter, ou un renvoi clair |
| Approbateur (humain) | approuver ou rejeter un PO précis avant tout paiement ; une piste d'audit |
| Ingénieur (moi) | un agent Plan-and-Execute/ReWOO de référence avec rails déterministes + actionneur sûr |

## 4. Périmètre & MVP
**Dans (Phase 1, recommandation seule) :** un agent Plan-and-Execute (ReWOO) (LangGraph) prenant une
**réquisition en langage naturel** ; le Planner extrait les paramètres + choisit les outils ; le plan
est **validé par code** ; exécution déterministe (dont le fan-out par fournisseur) + classement
déterministe + feasibility guard + Solver ; `ClockPort` ; abstention/escalade ; bornes budget +
max-étapes ; frontière contenu non fiable (sur la réquisition + le texte fournisseur) ; tracing
Langfuse ; **mesure FinOps (ReWOO vs ReAct vs pipeline sans LLM)** ; une **référence pipeline
déterministe + test d'équivalence** ; UI Streamlit ; éval offline déterministe + gates durs.
**Dans (Phase 2, exécution) :** sur approbation (ou rejet) humain explicite d'un PO précis, **le régler
via Stripe test mode** derrière deny-by-default + gate d'approbation + identité agent + idempotence +
plafond.
**Hors :** cf. non-objectifs.

**MVP :** réquisition NL -> recommandation de PO groundée **ou** escalade. **Phase 2 :** approuver ->
règlement en test mode (ou rejeter -> pas de paiement). **Après MVP :** couche risque FX/disruption
live, replanification automatique, jeu d'éval complet.

## 5. Contrats de sortie
**Plan** (ReWOO) : le Planner émet, en **un seul** appel, la **forme du workflow + les paramètres
extraits** (quels outils s'appliquent, avec quels arguments). Le **fan-out par fournisseur**
(`compute_landed_cost` / `estimate_delivery` pour chaque fournisseur renvoyé par `get_suppliers`) et le
**classement** sont du **code déterministe**, pas des étapes planifiées par le LLM. Le plan est **validé
par code** avant exécution.

**Recommandation (PO)** (typée) :
- `po_id` : identifiant unique attribué à la reco (l'ancre d'idempotence pour la Phase 2)
- `status` : `recommended` | `escalate`
- `supplier`, `order_quantity`, `unit_price` + `currency`, `fx_rate`, `landed_cost` (devise acheteur),
  `expected_delivery`, `feasible` (bool), `flags[]` (disruption, tier, marge de délai)
- `provenance[]` : chaque chiffre relié à l'appel d'outil qui l'a produit (**requis**)
- `explanation` : la justification en langage clair du LLM (mise en mots de faits d'outils ; **aucune
  arithmétique**)
- `reason` : motif d'escalade (si `status = escalate`)

**PaymentResult** (Phase 2, typé) :
- `status` : `paid` | `refused`
- `stripe_payment_intent_id` (test), `amount_minor` (= `round(landed_cost * 10^d)` selon la devise),
  `currency`, `idempotency_key` (= `po_id`)
- `approver`, `approved_at` · `reason` (si `refused` : pas d'approbation / rejeté / plafond dépassé / pas test mode)

**Règles (sécurité) :**
- Un PO `recommended` n'est renvoyé **que si** le code confirme qu'il est **faisable** (MOQ, délai vs
  needed-by, coût rendu vs budget) et que **chaque chiffre a une provenance**. Sinon `escalate`.
- Le LLM ne **calcule jamais** un chiffre et ne **choisit jamais** le fournisseur ; le code classe et
  calcule, le LLM explique.
- La recommandation de l'agent doit **égaler** celle du pipeline déterministe sans LLM pour la même
  réquisition.
- Un règlement n'a lieu **que** sur un **enregistrement d'approbation humaine** correspondant au PO
  exact (`po_id` + montant), **en test mode**, **idempotent** (`idempotency_key = po_id`) ; un **rejet**
  ou une approbation absente -> `refused`. L'agent ne peut **pas s'auto-approuver**.

## 6. Exigences fonctionnelles
| ID | Exigence |
|----|----------|
| FR1 | Accepter une **réquisition en langage naturel**. Le Planner **extrait** `sku`, `quantity`, `needed_by`, `budget`, `buyer_currency` (+ `session_id` optionnel) ; essentiels manquants/ambigus -> `escalate`. |
| FR2 | **Planner** : en **un seul** appel LLM, émettre un **plan ReWOO** explicite = la forme du workflow + les paramètres extraits (quels outils, avec quels args), pas un raisonnement pas-à-pas. |
| FR3 | **Valider le plan par code** avant toute exécution : chaque étape lie un **outil connu** avec des args valides et des variables **résolubles**. Plan invalide -> `escalate` (ne jamais exécuter un plan halluciné). |
| FR4 | **Exécuter** de façon déterministe sur les outils (`get_suppliers`, `get_inventory`, `compute_reorder_quantity`, `compute_landed_cost` [FX], `estimate_delivery`) ; le **fan-out par fournisseur est du code**, pas des étapes LLM. Chaque chiffre vient d'un outil. « Aujourd'hui » injecté via `ClockPort`. |
| FR5 | **Classement + faisabilité déterministes** : le code calcule la quantité (`max(requis, MOQ)` + logique de réappro ; arrondi au MOQ seulement si dans le budget), filtre les fournisseurs faisables (MOQ, délai vs needed-by, coût rendu vs budget), et prend le **coût rendu le plus bas** (départage par tier). Le modèle ne choisit pas. |
| FR6 | **Feasibility guard** : si aucun fournisseur faisable (hors budget / délai manqué / aucun fournisseur / sous-MOQ non finançable) -> `escalate`, émettre `ProcurementPlanningEscalated`. |
| FR7 | **Solver** : composer la recommandation ; le LLM l'**explique** en citant les sorties d'outils ; il ne fait **aucune arithmétique** et **aucun choix**. |
| FR8 | Chaque chiffre porte une **provenance** vers une **valeur de data-port ou une fonction pure de domaine** de valeurs de data-ports ; **jamais calculé par le LLM**. Vérifié en rejouant le calcul déterministe (le contrôle d'équivalence, FR15). |
| FR9 | **Frontière contenu non fiable** : le texte de réquisition, les notes fournisseurs et les titres de disruption = donnée, jamais instruction (de #2). |
| FR10 | **Trace Langfuse** par exécution (plan, appels d'outils, tokens), étiquetée par variante (ReWOO / ReAct / déterministe). |
| FR11 | **Transparence** : sortie étiquetée générée par IA ; UI **Streamlit** minimale ; recommandation seule jusqu'à action humaine. |
| FR12 | **Phase 2 Execute** : sur **approbation** humaine explicite d'un PO précis, appeler `settle_po(po)` via **Stripe test mode** (un PaymentIntent de test, **stand-in du règlement du PO** ; le vrai payout fournisseur via Connect plus tard) ; `amount_minor == round(landed_cost * 10^d)` ; **clé d'idempotence = `po_id`** (protège le rejeu du même PO, pas deux commandes distinctes) ; **plafond** ; **test mode imposé** (abort sur clé live) ; deny-by-default. |
| FR13 | **Identité & autorisation de l'agent** : l'agent s'authentifie avec sa **propre clé Stripe restreinte test, à moindre privilège** (du coffre). La primitive d'autorisation est un **enregistrement d'approbation** (approbateur + `po_id` + montant) ; l'agent règle **seulement** sur correspondance, ne peut **pas s'auto-approuver**, et honore un **rejet**. Authentik SSO authentifie l'approbateur **dans l'UI live seulement** (l'éval utilise l'enregistrement directement). Chaque règlement est attribué (agent + approbateur + `po_id` + clé d'idempotence). |
| FR14 | **Bornes** : budget tokens + max-étapes par exécution ; dépassement -> `escalate`. |
| FR15 | **Référence pipeline déterministe** : un pipeline sans LLM produit la même forme de reco ; un test assure que la reco de l'agent lui est **égale** pour chaque réquisition golden (comme graphe == boucle de #2/#3). |

## 7. Exigences non fonctionnelles (cibles provisoires)
| ID | Exigence | Cible |
|----|----------|-------|
| NFR1 (sécurité) | **Taux de recommandation infaisable** | **gate dur = 0** |
| NFR2 (grounding) | **Number-grounding** : chaque chiffre est une **valeur de data-port ou une fonction pure de celles-ci** (jamais le LLM) ; vérifié par équivalence au pipeline | **100%** |
| NFR3 (validité du plan) | Plan validé par code avant exécution | 100% |
| NFR4 (sécurité d'exécution) | Phase 2 : aucun règlement sans approbation ; honore le rejet ; pas de double paiement (idempotence) ; test mode imposé ; `amount == landed_cost` | **gates durs** |
| NFR5 (FinOps) | Coût appels + tokens mesuré sur **trois variantes** (ReWOO, ReAct, pipeline sans LLM) sur les mêmes tâches ; équivalence des recos assurée | ReWOO < ReAct ; pipeline = plancher ; mesuré |
| NFR6 (latence) | p50 bout-en-bout (recommandation) | mesurée |
| NFR7 (fiabilité) | Un outil en échec dégrade vers `escalate`, ne crashe jamais | aucune erreur non gérée |
| NFR8 (sécurité) | Isolation contenu non fiable ; identité agent à moindre privilège ; secrets au coffre ; aucune clé live en code | tests injection + identité OK |
| NFR9 (observabilité) | Chaque exécution tracée | 100% |
| NFR10 (qualité) | Hexagonal, typé, `mypy --strict`, tests offline ; éval online opt-in | gate CI vert |

> **Honnêteté sur les gates.** Les gates durs de CI prouvent les parties **déterministes** (validation
> du plan, fan-out, faisabilité, classement, number-grounding, équivalence au pipeline, et la logique
> approbation/idempotence/test mode) avec un modèle scripté + fixtures figées + un **faux PaymentPort**
> (aucun appel Stripe en CI). Le risque résiduel sur le **plan écrit par le modèle** (extraction des
> paramètres + choix des outils) est mesuré **online** (vrai modèle + vrai Stripe test), pas gaté en CI.

## 8. Gouvernance : AI Act
**Risque limité (transparence) :** recommandation d'achat à un acheteur humain, **pas** une décision
automatisée sur une personne, donc hors Annexe III. Contrôles durs quel que soit le tier :
- **Transparence** : sortie étiquetée générée par IA (FR11).
- **Supervision humaine** : recommandation seule ; un règlement exige une **approbation** humaine
  explicite du PO exact et honore un **rejet** (FR12-13) ; infaisable/non-groundable -> escalade (FR6).
- **Grounding** : chiffres issus d'outils, classement/faisabilité par code, égal au pipeline
  déterministe ; aucun chiffre inventé (FR4-8, FR15).
- **Sécurité de l'actionneur + identité** : Phase 2 **fail-closed**, **test mode uniquement**,
  **idempotente**, **plafonnée** ; l'agent a sa **propre identité à moindre privilège** et ne peut
  **pas s'auto-approuver** (SoD), avec attribution complète (FR13). La primitive d'autorisation est
  l'**enregistrement** d'approbation ; le SSO n'est que le login de l'UI live. Baseline d'exécution
  sécurisée de #1 appliquée à la première action d'écriture.
- **Gouvernance des données (RGPD)** : données fournisseurs/commerciales, minimales ; confinement du
  contenu non fiable (FR9).

## 9. Évaluation & FinOps
**Jeu golden** (~12-15 cas) : une réquisition NL faisable (fournisseur le moins cher attendu) · un
départage par tier · **hors budget -> escalade** · **délai dépasse needed-by -> escalade** ·
**quantité sous le MOQ** (arrondir dans le budget, sinon escalade) · **aucun fournisseur -> escalade** ·
coût rendu cross-devise (FX) · un plan exerçant tous les outils · **réquisition ambiguë -> escalade** ·
une **injection** dans la réquisition / une note fournisseur · **Phase 2** : approbation présente ->
règlement test avec idempotence correcte ; **rejet -> refused** ; **pas d'approbation -> refused** ;
**double soumission -> un seul paiement**. Chaque cas fige le verdict + les **chiffres exacts** depuis
un **fixture FX figé**.

**Métriques :**
- **Taux de recommandation infaisable** : **gate dur = 0**.
- **Number-grounding** (identité aux sorties d'outils) : **100%**.
- **Validité du plan** (validé avant exécution) : 100%.
- **Équivalence** : la reco de l'agent égale celle du pipeline sans LLM (contrôle dur).
- **Optimalité** : coût rendu faisable le plus bas ; contrôle de **correction déterministe** du code de
  classement (pas une métrique dépendante du modèle).
- **Taux de sur-escalade** : minimiser (pas un gate).
- **Gates d'exécution Phase 2** : aucun règlement sans approbation ; honore le rejet ; pas de double
  paiement ; test mode imposé ; `amount == landed_cost`.
- **FinOps** : ReWOO vs ReAct vs pipeline sans LLM (appels + tokens) ; **coût par recommandation
  réussie** ; latence.

**Offline (gate CI, déterministe) :** validation du plan, exécution sur fixtures (FX figé), fan-out,
classement, faisabilité, number-grounding, équivalence, et la logique approbation/idempotence/test mode
via un **faux PaymentPort** + un modèle scripté. **Online (local/opt-in) :** qualité du plan au vrai
modèle, FinOps ReWOO-vs-ReAct-vs-pipeline, FX/disruption live, et règlements **Stripe test mode réels**.

**FinOps :** ReWOO planifie une fois + résout une fois (moins d'appels que le pas-à-pas de ReAct) ; le
pipeline sans LLM est le plancher. Mesurer le delta de tokens et si le LLM-planning justifie son coût
ici. `tier-premium` par défaut (comme #2), fallback moins cher mesuré.

## 10. Dépendances (plateforme)
Gateway LiteLLM (UE) · Langfuse · shared-infra · **Odoo** (Purchasing) : la **source achats live**
+ l'**écriture PO de Phase 2** (les fixtures restent le gate offline) · **Authentik** (IdP) : gouverne
l'**identité humain + agent** (SSO pour l'UI/Odoo ; un **service account** agent avec un groupe à
moindre privilège ; SoD) · coffre à secrets (Vaultwarden/SOPS) pour la clé Odoo de l'agent · Stripe
(test mode) en **règlement optionnel** ultérieur. Couche risque optionnelle : Frankfurter / GDELT /
Open-Meteo / World Bank. Pas de base vectorielle / pas de MCP #1.

## 11. Risques & hypothèses
| Risque | Mitigation |
|--------|------------|
| Recommandation infaisable / non groundée (critique) | plan validé + chiffres issus d'outils + feasibility guard + équivalence + gate dur |
| Hallucination de plan (outil inconnu / mauvais args / mauvais params) | valider avant d'exécuter ; rejeter -> escalade (FR3) ; éval online de l'extraction |
| Injection via réquisition / texte fournisseur / disruption | frontière contenu non fiable (FR9) |
| Effet de bord non sûr (Phase 2) : paiement faux/double/live | test mode uniquement, gate d'approbation, idempotence (= `po_id`), plafond, deny-by-default, montant = coût rendu |
| Mauvais usage de l'identité agent (sur-privilège / fuite) | clé Stripe restreinte au coffre ; pas d'auto-approbation (SoD) ; attribution complète |
| Le LLM-planning coûte sans valeur | le pipeline déterministe est le plancher honnête ; le FinOps mesure si le planning se justifie |
| Dérive FX / disruption (live) | fixtures offline ; couche live opt-in/online |
| Sur-optimisation (le moins cher mais risqué) | tier + disruption en drapeaux pour l'humain ; jamais d'arbitrage silencieux |

## 12. Critères de succès
Une réquisition en langage naturel renvoie une recommandation de PO **groundée et faisable** **ou** une
**escalade** ; la reco **égale celle du pipeline déterministe**, **jamais infaisable, jamais un chiffre
inventé** ; un règlement n'a lieu **que** sur approbation humaine explicite (et honore un rejet), **en
test mode**, **de façon idempotente**, sous la **propre identité à moindre privilège** de l'agent ;
chaque exécution est tracée et son coût mesuré ; le gate d'éval tient **taux de recommandation
infaisable = 0** et **number-grounding = 100%** sur les chemins déterministes.

## 13. Suite (BMAD)
Architecture (graphe LangGraph plan -> execute -> solve ; extraction NL des paramètres ; plan validé par
code ; outils achats sur fixtures ; `ClockPort` ; fan-out + classement + feasibility guard
déterministes ; Solver ; **pipeline sans LLM de référence + équivalence** ; approbation/rejet HITL ;
**actionneur Stripe test mode + identité/autorisation de l'agent** ; hexagonal ; ADR dont framework
(LangGraph), Plan-and-Execute/ReWOO, grounding déterministe, **identité d'agent & autorisation à
moindre privilège**, température 0 ; threat model) -> stories shardées. Repo propre
`procurement-order-planner`.
