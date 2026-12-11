# Architecture : Planificateur de commande achats (#4)

- **Rôle BMAD :** Architect (HLD + décisions clés)
- **Projet :** #4 · mono-agent · Supply chain / Procurement · bâti sur #2 et #3
- **Date :** 2026-12-11 · **Statut :** brouillon (revu)
- **Entrées :** [prd.fr.md](prd.fr.md) · [project-brief.md](project-brief.md) · **Version anglaise :** [architecture.md](architecture.md)

## 1. Contexte

```mermaid
flowchart LR
  U["Acheteur<br/>UI Streamlit"] -->|"réquisition en langage naturel"| A(("Planificateur achats<br/>Plan-and-Execute, LangGraph"))
  A -->|"get_suppliers / get_inventory (data ports)"| P["Données achats<br/>fixtures stand-in ERP"]
  A -->|"fx_convert (cœur, cross-devise)"| F["Frankfurter FX"]
  A -->|"plan (un appel) + explication"| L["Gateway LiteLLM<br/>tiers Claude, UE"]
  A -->|"spans, tokens"| T["Langfuse"]
  A -->|"pause / reprise à l'approbation"| C["Checkpointer<br/>(Redis)"]
  A -->|"recommandation de PO groundée OU escalade"| U
  U -->|"approuver / rejeter un PO"| A
  A -.->|"Phase 2 : régler le PO approuvé (test)"| S["Stripe<br/>test mode"]
  A -.->|"drapeaux de risque optionnels"| X[("GDELT / Open-Meteo / World Bank<br/>disruption, online")]
```
Le FX est **cœur** (coût rendu cross-devise) ; la couche disruption et Stripe sont optionnelles/Phase 2.

## 2. Drivers d'architecture (issus du PRD)

| Driver | Conséquence |
|--------|-------------|
| Aucune reco infaisable / inventée (sécurité) | **les chiffres sont des valeurs de data-ports ou des fonctions pures de domaine**, jamais du LLM ; classement + faisabilité en code ; la reco **égale un pipeline sans LLM** |
| Le plan est écrit par le modèle et doit varier | le LLM extrait les params + choisit l'**intention de réquisition** et émet un **plan structuré** (enum d'outils) ; le plan est **validé par code** avant exécution |
| La forme du plan dépend de `get_suppliers` | le LLM planifie le **workflow + les params** ; le **fan-out par fournisseur est du code**, pas des étapes LLM |
| Le LLM doit justifier son coût | extraction NL + **choix d'intention** (les plans diffèrent vraiment) ; FinOps mesuré vs ReAct **et** un pipeline sans LLM |
| Un paiement est un vrai effet de bord | **test mode uniquement, fail-closed, idempotent, plafonné**, approuvé ; l'agent a sa **propre identité à moindre privilège** |
| L'approbation est asynchrone | le graphe **se met en pause (interrupt + checkpoint) à l'approbation et reprend** sur l'enregistrement ; c'est le trigger concret qui justifie LangGraph (HITL durable) |
| L'autorité n'est pas l'identité | l'agent s'authentifie comme lui-même mais ne règle que sur un **enregistrement d'approbation** (SoD, pas d'auto-approbation) ; montant revérifié au règlement |
| Texte non fiable (réquisition, notes fournisseurs) | frontière observations (de #2) : le texte est une donnée, jamais une instruction |
| Observable + évaluable | trace Langfuse/requête ; gate offline déterministe (faux PaymentPort) + online |

## 3. Style : hexagonal (ports & adaptateurs)
Le cœur ignore LangGraph/LiteLLM/Stripe/Streamlit. **Les data-ports (I/O) sont séparés des calculs purs
de domaine** : les calculs ne sont pas des « outils », c'est du code domaine appelé par l'exécuteur.
- **domain/ (pur) :** `Requisition` (+ `RequisitionIntent`), `Plan`, `SupplierOffer`, `Recommendation`
  (PO), `Approval`, `PaymentResult` ; les **calculs purs** (`reorder_quantity`, `landed_cost`,
  `estimate_delivery`) et les **règles** (faisable = MOQ + délai + budget ; le moins cher faisable,
  départage tier ; chiffres traçables aux data-ports ou à ces fonctions).
- **application/ :** **data-ports** (`ProcurementPort` : `get_suppliers` / `get_inventory` ; `FxPort` :
  `convert`) + ports action/infra (`LlmPort`, `ApprovalPort`, `PaymentPort`, `ClockPort`, `TracePort`,
  `CheckpointPort`) + le use-case `PlanProcurementOrder` (plan -> validate -> execute -> rank -> guard
  -> solve -> [interrupt] -> settle) + un **`DeterministicPlanner` sans LLM** pour le test d'équivalence.
- **infrastructure/ :** graphe LangGraph **avec un checkpointer** (pause/reprise) ; adaptateur LiteLLM
  (plan + explication, temp 0) ; `ProcurementPort` sur fixtures ; `FxPort` Frankfurter ; tracer
  Langfuse ; **`PaymentPort` Stripe** (Phase 2) avec un **faux PaymentPort** pour les tests ; un
  `ApprovalPort` + un **PO store** (`po_id -> recommandation`, pour reprise + revérif montant).

## 4. Le graphe plan -> execute -> solve (avec interrupt HITL)

Le LLM **planifie une fois** (ReWOO : intention + params + quels outils), le **code déterministe
exécute et décide**, le LLM **explique** une fois. Pour la Phase 2, le graphe **s'interrompt à
l'approbation** et **reprend** sur l'enregistrement (checkpointer LangGraph). Sécurité par **garde-fous
code autour du graphe**.

```mermaid
stateDiagram-v2
  [*] --> Plan
  Plan --> ValidatePlan: plan ReWOO structuré (un appel LLM)
  ValidatePlan --> Escalate: plan invalide (outil inconnu / mauvais args)
  ValidatePlan --> Execute: plan valide
  Execute --> Rank: résultats data-ports (fan-out déterministe + calculs domaine)
  Rank --> Guard: meilleur candidat faisable (moins cher)
  Guard --> Solve: faisable + chaque chiffre groundé
  Guard --> Escalate: infaisable (MOQ / délai / budget / aucun fournisseur)
  Solve --> Recommend: recommandation de PO groundée (persistée avec po_id)
  Recommend --> AwaitApproval: Phase 2 (interrupt + checkpoint)
  AwaitApproval --> Settle: repris, enreg. d'approbation == po_id + montant
  AwaitApproval --> Refused: repris avec un rejet / pas d'approbation
  Settle --> [*]: PaymentIntent Stripe test mode (idempotent)
  Recommend --> [*]: fin Phase 1
  Escalate --> [*]
  Refused --> [*]
```

| Nœud | Responsabilité | Port |
|------|----------------|------|
| **Plan** | le LLM **extrait les params + choisit l'intention** et émet un **plan structuré** (enum d'outils, args typés) en **un appel** ; essentiels manquants -> Escalate | `LlmPort` |
| **ValidatePlan** (garde-fou code) | chaque étape lie un **outil connu** avec args valides + variables résolubles ; sinon **Escalate** (pas de plan halluciné) | domaine |
| **Execute** (code) | appeler les **data-ports** (`get_suppliers`, `get_inventory`, `fx.convert`) ; **fan-out par fournisseur en code** ; les **calculs purs de domaine** (reorder qty, landed cost, ETA) tournent ici ; « aujourd'hui » via `ClockPort` | `ProcurementPort` + `FxPort` + `ClockPort` |
| **Rank** (code) | quantité (`max(requis, MOQ)`, arrondi si finançable), filtre faisables, prend le **coût rendu le plus bas** (départage tier) | domaine |
| **Guard** (garde-fou code) | rejeter tout candidat **infaisable** -> **Escalate** ; exiger que chaque chiffre trace à un data-port ou une fonction domaine | domaine |
| **Solve** | le LLM **explique** le PO choisi en citant les données ; **aucune arithmétique, aucun choix** | `LlmPort` |
| **AwaitApproval** (Phase 2) | **interrupt + checkpoint** : persister le PO (`po_id`) et attendre une action humaine | `CheckpointPort` + PO store |
| **Settle** (Phase 2) | à la reprise, régler **seulement** si l'**enregistrement d'approbation** correspond (`po_id` + montant), **test mode**, **idempotent** (`clé = po_id`), **plafonné**, `amount = landed_cost` ; agent sous sa **propre identité à moindre privilège** ; **pas d'auto-approbation** ; un rejet -> Refused | `ApprovalPort` + `PaymentPort` |

**Garde-fous (code, pas le modèle) :** plan structuré **validé avant exécution** ; tous les chiffres
sont des valeurs de data-ports ou des **fonctions pures de domaine** (jamais le LLM) ; **classement +
faisabilité déterministes** ; la reco **doit égaler le `DeterministicPlanner` sans LLM** (équivalence,
comme graphe == boucle de #2/#3) ; un **BudgetGuard** (plafond tokens) + max-étapes bornent la boucle ;
la Phase 2 est un **actionneur fail-closed** gaté par un enregistrement d'approbation + idempotence +
test mode + identité agent à moindre privilège, repris depuis un **checkpoint**.

## 5. Contrats de données
- **RequisitionIntent** (enum) : `reorder_to_safety_stock` (réappro au point de commande) ·
  `one_off_buy` (quantité précise) · `budget_constrained` (maximiser la quantité dans un budget).
  L'intention **sélectionne quels outils/contraintes le plan utilise**, donc les plans diffèrent vraiment.
- **Requisition** : `raw_text` + extraits `{intent, sku, quantity?, needed_by?, budget?, buyer_currency}`,
  `session_id?`. L'extraction est le travail du LLM ; le texte brut est **non fiable**.
- **Plan** (ReWOO) : `steps[] = {tool, args, out_var}` avec `tool` contraint à l'enum connu ; validé
  par code avant exécution.
- **SupplierOffer** (de `get_suppliers`) : `supplier`, `unit_price` + `currency`, `moq`,
  `lead_time_days`, `tier`.
- **Recommendation (PO)** : `po_id`, `status` (`recommended`/`escalate`), `supplier`, `order_quantity`,
  `unit_price` + `currency`, `fx_rate`, `landed_cost` (devise acheteur), `expected_delivery`,
  `feasible`, `flags[]`, `provenance[]` (chiffre -> data-port ou fonction domaine), `explanation`
  (aucune arithmétique), `reason`. Persistée dans le **PO store** sous `po_id`.
- **Approval** : `po_id`, `approver`, `amount`, `decision` (`approve`/`reject`), `approved_at`. Écrite
  par l'**approbateur authentifié** (SSO dans l'UI live) ; le règlement **revérifie** `amount` contre le
  PO stocké (anti « approuver puis modifier »). L'intégrité du store est supposée (altération hors
  périmètre, notée dans le threat model).
- **PaymentResult** : `status` (`paid`/`refused`), `stripe_payment_intent_id`, `amount_minor`
  (`round(landed_cost * 10^d)`), `currency`, `idempotency_key` (= `po_id`), `approver`, `reason`.

> *Note de périmètre :* les fixtures sont le **gate déterministe offline** ; le **Purchasing d'Odoo
> réel est le `ProcurementPort` live** (adaptateur séparé, utilisé online + dans l'UI, AD13). L'Execute de
> Phase 2 **crée un vrai Purchase Order dans Odoo** (brouillon -> confirm humain, AD7) ; un règlement
> Stripe test optionnel peut suivre. Contrats (RAG, #10) et prévision (#15+) restent hors périmètre.

## 6. Décisions clés (résumé ADR)

| # | Décision | Pourquoi |
|---|----------|-----|
| AD1 | Orchestration **LangGraph**, justifiée par l'**interrupt + checkpoint HITL de Phase 2** (pause à l'approbation, reprise) | c'est le trigger concret (HITL durable) ; la ligne de Phase 1 est un pipeline simple, gardé en référence |
| AD2 | **ReWOO** (planifier une fois + résoudre une fois) avec **plans variant par intention**, plus **baselines ReAct et pipeline sans LLM** + comparaison FinOps | le pattern de #4 ; FinOps honnête (le LLM-planning se justifie-t-il ?) |
| AD3 | **Chiffres issus de data-ports ou de fonctions pures ; classement + faisabilité en code ; le LLM explique** | rend « aucun chiffre inventé / aucune commande infaisable » **structurel** ; prouvé par l'équivalence |
| AD4 | **Plan structuré (enum d'outils) + validation code avant exécution** | le modèle ne peut pas nommer un outil inexistant ; jamais de plan halluciné exécuté |
| AD5 | **Feasibility guard -> escalade** ; replanification automatique post-MVP | le MVP échoue en sécurité ; la boucle de replan est ultérieure labellisée |
| AD6 | **Extraction NL des params + choix de l'intention par le Planner** | c'est là que le LLM se justifie ; les chiffres restent déterministes |
| AD7 | **Execute = créer un Purchase Order dans Odoo (brouillon)** ; l'humain le **confirm** (workflow d'approbation natif Odoo = SoD). Un règlement Stripe test optionnel peut suivre | la vraie écriture achats ; le premier effet de bord du roadmap, fait sûrement |
| AD8 | **Identité agent + autorisation à moindre privilège, gouvernées par Authentik** : l'agent et l'approbateur sont des identités dans **Authentik** (IdP shared-infra). L'agent est un **service account** Authentik dans un groupe à moindre privilège (créer un PO brouillon, **pas** le confirm) ; l'approbateur est un utilisateur Authentik dans un groupe autorisé à confirm ; **SoD = appartenance aux groupes Authentik** mappée aux groupes Odoo. La clé API Odoo de l'agent est à moindre privilège, liée à ce service account (au coffre). | l'identité (authN) n'est pas l'autorité (authZ) ; IAM + RBAC + SoD centralisés, compétence neuve de #4 |
| AD9 | **Frontière contenu non fiable** (de #2) | réquisition + texte fournisseur = donnée, jamais instruction |
| AD10 | **Éval offline déterministe (faux PaymentPort) + online** ; gate d'équivalence | gater les chemins déterministes ; mesurer le plan du modèle online |
| AD11 | **Gateway LiteLLM + température 0** (de #2/#3) | routage, budget, UE, pas de clés au repo ; planification reproductible |
| AD12 | **État durable via un checkpointer** (Redis) | persister l'exécution pour pause/reprise à l'approbation (permet le HITL d'AD1) |
| AD13 | **Intégration Odoo réelle** comme `ProcurementPort` live (Purchasing : res.partner / product / product.supplierinfo (price, min_qty=MOQ, delay=lead time, sequence=tier) / stock.quant / reorder rules) ; **les fixtures restent le gate offline** | Odoo est sur shared-infra ; l'utiliser en live comme #2 utilisait le serveur réel de #1, et garder le gate CI déterministe sur fixtures |
| AD14 | **Authentik (shared-infra) comme IdP unique** (OIDC/SAML/LDAP) pour l'UI Streamlit et Odoo ; humains en SSO, agent via un **service account** Authentik (client-credentials) | un seul endroit pour identité + accès + audit ; pas de logins ad-hoc par app ; sous-tend la SoD d'AD8 |

Chacune devient un court fichier ADR à l'implémentation (comme `docs/adr/` de #1/#2/#3).

## 7. Sécurité / threat model (STRIDE-lite)
| Menace | Mitigation |
|--------|------------|
| **Injection de prompt** via réquisition / fournisseur / disruption | frontière observations (AD9) ; le texte n'entre jamais dans les instructions |
| **Recommandation infaisable ou inventée** | calculs + classement + faisabilité + équivalence déterministes (AD3-5) |
| **Hallucination de plan** (outil inconnu / mauvais args) | plan structuré (enum) + valider avant d'exécuter -> escalade (AD4) |
| **Effet de bord non sûr** (paiement double / live / mauvais montant) | test mode uniquement, idempotence (`= po_id`), plafond, `amount = landed_cost`, deny-by-default (AD7) |
| **Approbation forgée / modifiée** | approbation écrite par l'approbateur authentifié (SSO) ; le règlement **revérifie le montant** vs le PO stocké ; pas d'auto-approbation (AD8) ; intégrité du store supposée (notée) |
| **Mauvais usage d'identité / élévation de privilège** | clé restreinte à moindre privilège au coffre ; authZ par enregistrement ; attribution (AD8) |
| **Déni de portefeuille** | budget tokens + max-étapes ; plafond de montant en Phase 2 |

## 8. AI Act & supervision
Risque limité (transparence). Preuves : étiquette de transparence (UI) · **approbation/rejet humain
avant toute écriture** (Phase 1 recommandation seule ; interrupt durable pour l'humain) · grounding
(chiffres data-port + domaine, égal au pipeline) · **identité agent à moindre privilège + SoD
gouvernées par Authentik (IdP)**, le confirm se fait côté humain dans Odoo · minimisation des données
+ frontière contenu non fiable. Note formelle dans le threat model.

## 9. Testabilité & évaluation
- **Offline (déterministe, gate CI) :** validation du plan, fan-out + calculs domaine + classement +
  faisabilité déterministes, number-grounding, **équivalence au `DeterministicPlanner`**, et la logique
  **interrupt/reprise + approbation/idempotence/test mode** via un **faux `PaymentPort`** + un
  checkpointer en mémoire + un `LlmPort` scripté + un fixture FX figé. Cas de reprise : approuver ->
  régler ; rejeter -> refused ; reprise sans approbation -> refused ; double reprise -> un seul paiement.
- **Online (local/opt-in) :** extraction NL + qualité intention/plan au vrai modèle ; FinOps ReWOO vs
  ReAct vs pipeline ; FX/disruption live ; règlements **Stripe test mode réels**.
- Units purs : calculs, règles faisabilité/classement, le validateur de plan, le contrôle d'équivalence.

## 10. Suite (BMAD)
Stories shardées par épic : E0 scaffold/CI · E1 data-ports + fixtures + calculs domaine (+
`DeterministicPlanner`) · E2 graphe plan -> validate -> execute -> rank -> guard -> solve (+ checkpointer)
· E3 chiffres déterministes + grounding + équivalence · E4 extraction NL + intentions + validation du
plan structuré + escalade · E5 feasibility guard + classement · E6 FinOps (ReWOO vs ReAct vs pipeline)
· E7 Langfuse + budget · E8 éval (gate offline + online) · E9 UI Streamlit · **E1-live : vrai
`OdooProcurementPort` + script de seed** (online/UI ; les fixtures restent le gate) · **E10 Phase 2 :
écriture Purchase Order Odoo (brouillon) + confirm-approbation humain (interrupt/reprise) + identité
agent (service account Authentik / rôle Odoo) ; règlement Stripe test optionnel**. Repo propre
`procurement-order-planner`.
