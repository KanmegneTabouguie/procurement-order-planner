---
layout: ../layouts/Post.astro
title: "J'ai donné à un agent IA sa propre identité, et le design le plus sûr empêche le LLM de décider"
description: "Un agent d'achats Plan-and-Execute : il comprend une demande en langage naturel, mais un moteur déterministe décide, et un pipeline sans LLM donne exactement la même réponse. Puis il écrit un vrai bon de commande dans Odoo, sous sa propre identité à moindre privilège."
---

<p class="tag">Ingénierie IA</p> <p class="tag">Supply chain</p> <p class="tag">Identité & sécurité</p>

# J'ai donné à un agent IA sa propre identité, et le design le plus sûr empêche le LLM de décider

<p class="lead">J'ai construit un agent d'achats qui transforme une demande en langage naturel en un bon
de commande, puis l'écrit réellement dans un ERP (Odoo). Deux surprises honnêtes : le moment le plus
utile du LLM n'est pas la décision, et dès qu'un agent peut agir, il lui faut sa propre identité.</p>

## Le problème, en une phrase

« Commande-moi 100 unités de SKU-100 pour le 15 janvier, budget 2000 EUR. » L'agent doit choisir un
fournisseur **faisable** (MOQ, délai, budget), calculer le coût rendu (avec le change), et proposer un
bon de commande, **sans jamais inventer un chiffre** ni recommander une commande impossible.

## L'app, en vrai (sur un Odoo réel)

![L'app : demande en langage naturel, recommandation groundée (Acme, 100, 1000 EUR), explication, et le hook d'approbation Phase 2](/procurement-order-planner/proof/streamlit.png)

## Le pattern : Plan-and-Execute, mais le LLM ne décide pas

Le concept de ce projet est **Plan-and-Execute (ReWOO)** : le modèle écrit un plan **une fois**, du
code déterministe l'exécute, puis le modèle explique. Mais la vraie décision (quel fournisseur, quelle
quantité, faisable ou non) est **du code**, pas le modèle.

<div class="card">

**Le code décide, le modèle comprend et explique.** Chaque chiffre (coût rendu, quantité, livraison)
vient d'un **outil déterministe** ; un **garde-fou** rejette toute commande qui casse le MOQ, le délai
ou le budget → escalade. « Aucun chiffre inventé, aucune commande infaisable » est donc **structurel**.

</div>

## La preuve qui m'a surpris : un pipeline sans LLM donne la même réponse

J'ai gardé un **pipeline 100 % déterministe (sans LLM)** comme référence, et un test vérifie que la
recommandation de l'agent lui est **égale**. Autrement dit : le LLM n'apporte **pas** la décision. Je
l'ai aussi mesuré en tokens (ReWOO = planifier une fois, ReAct = raisonner à chaque étape) :

![Métriques : 0 reco infaisable, 100 % number-grounding, reco agent == pipeline sans LLM, ReWOO 222 tokens vs ReAct 484 vs pipeline 0](/procurement-order-planner/proof/metrics-card.png)

Donc le LLM sert à **comprendre le langage naturel** et à **expliquer**, pas à décider. Et **ReWOO**
(222 tokens, 2 appels) est à la fois **moins cher et plus sûr** que **ReAct** (484 tokens, 3 appels),
qui laisserait le modèle choisir.

## « Agent » ou workflow ?

<div class="card">

Un détail de vocabulaire qui a son importance : je dis « agent », mais techniquement c'est un
**workflow**, pas un agent autonome. Le critère : qui décide de l'étape suivante, le code ou le
modèle ? Ici, le **code** (le moteur déterministe). ReWOO est un *pattern d'agent*, mais le modèle ne
pilote pas le flux : il planifie une fois et explique. La gate d'équivalence (reco agent == pipeline
sans LLM) en est la preuve. Un agent vraiment autonome ne deviendrait utile que si le chemin était
imprévisible (par exemple un replan automatique), ce que je garde pour plus tard. Distinction
détaillée [ici](https://github.com/KanmegneTabouguie/quote-assistant/blob/main/docs/learning/concepts/workflow-vs-agent.md).

</div>

## Dès qu'un agent agit, il lui faut sa propre identité

C'est le premier projet du parcours avec une **vraie action d'écriture** : créer un bon de commande
dans Odoo. Ça force une histoire d'identité que les projets en lecture seule pouvaient ignorer.

<div class="card">

**Identité (authN) n'est pas autorité (authZ).** L'agent s'authentifie avec **sa propre identité à
moindre privilège** (un compte de service gouverné par **Authentik**, une clé Odoo qui peut créer un
**brouillon** mais **pas confirmer**). Il n'écrit que sur une **approbation humaine**, ne peut **pas
s'auto-approuver** (séparation des tâches), et c'est un **humain qui confirme** le brouillon dans Odoo
(draft → purchase). L'écriture est **idempotente** (pas de double commande) et attribuée.

</div>

![Sorties réelles : 38 tests, end-to-end live (NL → Odoo → reco), Phase 2 crée un PO brouillon idempotent, FinOps mesuré](/procurement-order-planner/proof/terminal.png)

## Comment c'est construit

- une architecture **hexagonale** : le cœur (calculs + grounding + moteur déterministe) ignore
  LangGraph / LiteLLM / Odoo ; on branche l'un ou l'autre via des **ports** ;
- **LangGraph** orchestre (et se justifie vraiment à la Phase 2 : la pause human-in-the-loop) ;
- des **gates hors-ligne déterministes** (reco infaisable = 0, number-grounding = 100 %, équivalence) ;
- l'intégration **Odoo réelle** (XML-RPC, module Buying) validée end-to-end, les fixtures restant le
  gate déterministe.

## Ce que j'en retire

Un bon agent, c'est savoir **ce que le modèle ne doit pas faire**. Ici il ne décide pas, ne calcule
pas, et n'agit que sous une identité à moindre privilège, derrière une approbation humaine. C'est là
que se rejoignent l'IA, le génie logiciel et la **gestion des identités**.
