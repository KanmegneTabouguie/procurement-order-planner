import rss from '@astrojs/rss';

// Single-post feed for the procurement-order-planner article. Consumed by the
// portfolio (kanmegne.com/en/blog), which aggregates this feed and links back here.
export function GET(context) {
  return rss({
    title: 'Andre Kanmegne — Engineering notes',
    description:
      "Notes d'ingénierie : IA, génie logiciel, sécurité et plateforme, expliquées simplement.",
    site: context.site,
    items: [
      {
        title: "J'ai donné à un agent IA sa propre identité, et le design le plus sûr empêche le LLM de décider",
        description:
          "Un agent d'achats Plan-and-Execute : il comprend le langage naturel, mais un moteur déterministe décide, et un pipeline sans LLM donne la même réponse. Puis il écrit un vrai bon de commande dans Odoo, sous sa propre identité à moindre privilège, sur approbation humaine (séparation des tâches).",
        pubDate: new Date('2026-12-11'),
        link: '/procurement-order-planner/',
        categories: ['ai', 'supply-chain', 'odoo', 'identity', 'langgraph'],
        content: `
          <p>J'ai construit un agent d'achats qui transforme une demande en langage naturel en un bon de
          commande, puis l'ecrit reellement dans Odoo. Le concept : Plan-and-Execute (ReWOO), mais le
          LLM ne decide pas. Le code decide (fournisseur faisable, quantite, cout rendu via FX) et un
          garde-fou rejette toute commande qui casse le MOQ, le delai ou le budget.</p>
          <p>Preuve surprenante : un pipeline 100 pour cent deterministe (sans LLM) donne la meme
          recommandation (test d'equivalence). Le LLM sert a comprendre le langage naturel et a
          expliquer, pas a decider. Mesure : ReWOO 222 tokens en 2 appels vs ReAct 484 en 3 ; ReWOO est
          moins cher ET plus sur.</p>
          <p>Des qu'un agent agit, il lui faut sa propre identite : l'agent ecrit un PO brouillon dans
          Odoo sous un compte de service a moindre privilege (gouverne par Authentik), seulement sur
          approbation humaine, sans pouvoir s'auto-approuver (separation des taches), et un humain
          confirme le brouillon. Ecriture idempotente et attribuee. Valide end-to-end sur un Odoo 17
          reel ; tout est public et open source.</p>
        `,
      },
    ],
  });
}
