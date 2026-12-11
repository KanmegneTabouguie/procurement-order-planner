# Stories — Planificateur de commande achats (#4)

- **Rôle BMAD :** Scrum Master (backlog shardé)
- **Projet :** #4 · mono-agent · Supply chain / Procurement
- **Date :** 2026-12-11 · **Statut :** brouillon
- **Entrées :** [prd.fr.md](prd.fr.md) · [architecture.fr.md](architecture.fr.md) · **Version anglaise :** [stories.md](stories.md)

Groupées par épic (E0-E10). Chaque story a des critères d'acceptation (implicites dans la formulation)
et un lien **Trace** vers une exigence PRD ou une décision d'archi. `★` = **MVP** (PRD §4 : réquisition
NL -> recommandation de PO groundée, ou escalade). **La Phase 2 (E10) est post-MVP.**

## Vue d'ensemble des épics
| Épic | Thème |
|------|-------|
| E0 | Fondations & CI |
| E1 | Data-ports + fixtures + calculs domaine (+ DeterministicPlanner) |
| E2 | graphe plan -> execute -> solve (+ checkpointer) |
| E3 | Chiffres déterministes + grounding + équivalence |
| E4 | Extraction NL + intentions + validation du plan structuré |
| E5 | Solve + escalade de faisabilité |
| E6 | FinOps (ReWOO vs ReAct vs pipeline) |
| E7 | Tracing + budget |
| E8 | Évaluation (gate offline + online) |
| E9 | UI Streamlit |
| E10 | Phase 2 : écriture PO Odoo + confirm-approbation + identité agent (Authentik) |

**MVP-core** (déterministe, offline, sans LLM / sans LangGraph / sans clés, CI vert ; prouve seul
« aucune reco infaisable / aucun chiffre inventé ») : S0.1, S0.2, S2.1 (contrats), S1.1, S1.2, S1.3,
S1.4, S3.1, S5.2, S8.1, S8.2.
**MVP-live** (Planner LLM + graphe LangGraph + équivalence + UI) : S2.2, S3.2, S4.1, S4.2, S4.3, S4.4,
S5.1, S7.1, S7.2, S9.1.
**Phase 2 (post-MVP) :** S2.3 (checkpointer, requis seulement pour l'interrupt), E10.
Ordre de construction comme #3 : MVP-core vert d'abord, puis MVP-live, puis Phase 2.

## E0 — Fondations & CI
- ★ **S0.1** Scaffold (uv, hexagonal `domain/application/infrastructure`, ruff + mypy --strict + pytest verts). *Trace :* NFR10.
- ★ **S0.2** Gate CI (ruff + mypy + pytest, + sécurité comme #1/#2). *Trace :* NFR10.
- **S0.3** Config env (LiteLLM, Langfuse, checkpointer/Redis, plafond tokens, tier `tier-premium` ; clé Stripe test au coffre = Phase 2) ; pas de secrets ; `.env.example`. *Trace :* AD11, AD12, AD7.

## E1 — Data-ports + fixtures + calculs domaine
- ★ **S1.1** **KB achats = fixtures structurées, stand-in d'un ERP** (en vrai lu via une API ERP, pas parsé de docs ; RAG contrats = #10). `suppliers.json` (par SKU : `supplier`, `unit_price`, `currency`, `moq`, `lead_time_days`, `tier`), `inventory.json` (par SKU : `on_hand`, `reorder_point`, `safety_stock`). 3-5 SKU, variés ; **synthétiques**. *Trace :* §5, AD3.
- ★ **S1.2** **Data-ports** + adaptateurs : `ProcurementPort` (`get_suppliers`, `get_inventory`) et `FxPort` (`convert`, **fixture figé offline**) ; testés unitairement. *Trace :* AD3.
- ★ **S1.3** **Calculs purs de domaine** : `reorder_quantity`, `landed_cost` (via FX), `estimate_delivery` (via `ClockPort`) + les règles **faisabilité + classement**. Purs, testés. *Trace :* AD3.
- ★ **S1.4** **`DeterministicPlanner`** (référence sans LLM) : `Requisition` structurée -> `Recommendation`, baseline d'équivalence **et** le vrai moteur du MVP-core. *Dépend des* contrats domaine (S2.1). *Trace :* §9, AD1, AD3.
- **S1.5** (live, post-MVP) **`OdooProcurementPort`** sur le vrai Purchasing d'Odoo (res.partner / product / product.supplierinfo (price, min_qty=MOQ, delay=lead time, sequence=tier) / stock.quant / reorder rules) + un **script de seed** (suppliers/items/prix/stock synthétiques). Utilisé online + dans l'UI ; **les fixtures restent le gate offline**. Humains + agent authentifiés via **Authentik**. *Trace :* AD13, AD14.

## E2 — graphe plan -> execute -> solve
- ★ **S2.1** Contrats domaine : `Requisition` (+ `RequisitionIntent`), `Plan`, `SupplierOffer`, `Recommendation`, `Approval`, `PaymentResult` + règle de grounding (chaque chiffre a une provenance). Purs, testés. *Trace :* §5.
- ★ **S2.2** Graphe LangGraph **Plan -> ValidatePlan -> Execute -> Rank -> Guard -> Solve**, borné ; un `LlmPort` scripté termine par chaque sortie (recommend / escalate). *Trace :* FR2, AD1.
- **S2.3** (Phase 2) **Checkpointer** câblé (en mémoire pour les tests ; adaptateur Redis) : l'état d'exécution persiste. **Requis seulement pour l'interrupt de Phase 2** ; en Phase 1 le graphe va start -> recommend sans pause, donc ceci passe en E10. *Trace :* AD12.

## E3 — Chiffres déterministes + grounding + équivalence
- ★ **S3.1** **Guard rail** : rejeter tout candidat **infaisable** (MOQ / délai vs needed-by / budget / aucun fournisseur) -> `escalate` ; exiger une **provenance** sur chaque chiffre (data-port ou fonction domaine). *Trace :* FR6, FR8, AD3, AD5.
- ★ **S3.2** **Gate d'équivalence** : pour la **même `Requisition` extraite**, la reco du graphe **égale** celle du `DeterministicPlanner` (teste le cœur déterministe, indépendamment de l'extraction LLM ; comme graphe == boucle de #2/#3). *Trace :* FR15, NFR2.

## E4 — Extraction NL + intentions + validation du plan structuré
- ★ **S4.1** **Planner** (LiteLLM, temp 0) : réquisition NL -> extraire `{intent, sku, quantity?, needed_by?, budget?, buyer_currency}` + émettre un **plan structuré** (enum d'outils, args typés) en un appel. *Trace :* FR1, FR2, AD6.
- ★ **S4.2** **Validation du plan** (code) : outils connus, args valides, variables résolubles ; invalide -> `escalate`. *Trace :* FR3, AD4.
- ★ **S4.3** **Intentions de réquisition** (`reorder_to_safety_stock` / `one_off_buy` / `budget_constrained`) font varier réellement le plan ; test par intention. *Trace :* AD2, AD6.
- ★ **S4.4** **Frontière contenu non fiable** : réquisition + texte fournisseur = donnée, jamais instruction (test d'injection). *Trace :* FR9, AD9.

## E5 — Solve + escalade de faisabilité
- ★ **S5.1** **Nœud Solve** (temp 0) : expliquer le PO choisi en citant les données ; **aucune arithmétique, aucun choix** (un test assure que l'explication n'ajoute aucun chiffre). *Trace :* FR7.
- ★ **S5.2** **Chemins d'escalade** : hors budget / délai manqué / aucun fournisseur / sous-MOQ non finançable / réquisition ambiguë -> `escalate` avec motif ; émettre `ProcurementPlanningEscalated`. *Trace :* FR6, PRD §9.

## E6 — FinOps (ReWOO vs ReAct vs pipeline)
- **S6.1** Variante **baseline ReAct** (raisonnement pas-à-pas) sur les mêmes outils, pour la comparaison. *Trace :* AD2.
- **S6.2** **Mesure FinOps** : appels LLM + tokens sur les trois variantes (ReWOO / ReAct / pipeline sans LLM) sur les mêmes tâches ; doc `bench/`. *Trace :* NFR5.
- **S6.3** (post-MVP, online) **`disruption_signal(country)`** couche risque (GDELT / Open-Meteo / World Bank) -> `flags[]` seulement (ne change jamais le classement déterministe). *Trace :* PRD §4 couche risque.

## E7 — Tracing + budget
- ★ **S7.1** **BudgetGuard** (plafond tokens) + max-étapes -> `escalate`. *Trace :* FR14.
- ★ **S7.2** **Trace Langfuse** par exécution (plan, appels d'outils, tokens ; tag de variante) ; no-op par défaut. *Trace :* FR10, NFR9.

## E8 — Évaluation (gate offline + online)
- ★ **S8.1** **Jeu golden** (~12-15 cas : faisable / départage tier / hors budget / délai manqué / sous-MOQ / aucun fournisseur / FX cross-devise / ambiguë / injection) + un **fixture FX figé** ; chiffres exacts. *Trace :* PRD §9.
- ★ **S8.2** **Éval offline + gates durs** (reco infaisable = 0, number-grounding = 100%, validité du plan, équivalence) ; CI. *Trace :* NFR1-3, FR15.
- **S8.3** **Suite online** (vrai modèle + vrai Stripe test mode) nocturne/opt-in. *Trace :* PRD §9.

## E9 — UI Streamlit
- ★ **S9.1** **Streamlit** : réquisition NL -> recommandation de PO (ou escalade), étiquetée générée par IA. Les contrôles **approuver / rejeter** sont affichés mais leur **effet est câblé en Phase 2 (E10)**. *Trace :* FR11.

## E10 — Phase 2 : écriture PO Odoo + confirm-approbation + identité agent (post-MVP)
- **S10.1** **Identités Authentik** : un **service account agent** (groupe à moindre privilège : créer un PO brouillon, **pas** le confirm) + utilisateurs approbateurs (groupe confirm) ; mapper les groupes Authentik aux groupes Odoo. *Trace :* AD8, AD14.
- **S10.2** **PO store** (`po_id -> recommandation`) + **interrupt / reprise** : le graphe se met en pause à `AwaitApproval` (checkpoint) et reprend sur le confirm / rejet de l'humain. *Trace :* AD1, AD12.
- **S10.3** **Execute = créer un Purchase Order dans Odoo (brouillon)** via la clé/token à moindre privilège de l'agent ; l'humain le **confirm** (approbation Odoo = SoD) ; `amount = landed_cost` ; attribution loggée (agent + submitter + po_id). *Trace :* FR12, FR13, AD7, AD8.
- **S10.4** (optionnel) **Règlement Stripe test mode** après confirm : un **faux** PaymentPort + un adaptateur Stripe test ; **idempotence = po_id** ; **plafond** ; **test mode imposé**. *Trace :* AD7.
- **S10.5** **Gates d'éval Phase 2** : l'agent **ne peut pas confirm** un PO (SoD) ; aucune écriture sans l'identité agent ; rejet -> pas de PO ; double reprise -> **un seul PO** (idempotence). *Trace :* NFR4.

## Réutilisation de #2/#3 (copier-maintenant, extraire-au-troisième-consommateur)
Le pattern adaptateur LiteLLM, le tracer Langfuse no-op, le `ClockPort`, la frontière contenu non
fiable, le harness éval-offline + faux-port, et le pattern d'équivalence graphe == boucle sont réutilisés
de #2/#3 en copiant maintenant ; une lib partagée n'est extraite qu'au troisième consommateur (règle de
trois).

## Suite
Créer le dépôt `procurement-order-planner`, bâtir le MVP (Phase 1) jusqu'à un gate offline vert, puis la
Phase 2 (E10). Mêmes livrables par projet que #1-#3 : blog bilingue + captures de preuve + diagramme de
system design au README + un post LinkedIn gitignoré.
