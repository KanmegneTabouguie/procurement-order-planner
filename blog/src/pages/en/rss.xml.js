import rss from '@astrojs/rss';

// English feed for the procurement-order-planner article. Consumed by the portfolio
// (kanmegne.com/en/blog) for its English locale; links back to the English post.
export function GET(context) {
  return rss({
    title: 'Andre Kanmegne — Engineering notes',
    description:
      'Engineering notes: AI, software engineering, security and platform, explained simply.',
    site: context.site,
    items: [
      {
        title: 'I gave an AI agent its own identity, and the safest design keeps the LLM from deciding',
        description:
          'A Plan-and-Execute procurement agent: it understands natural language, but a deterministic engine decides, and a no-LLM pipeline gives the same answer. Then it writes a real Purchase Order in Odoo, under its own least-privilege identity, on a human approval (separation of duties).',
        pubDate: new Date('2026-12-11'),
        link: '/procurement-order-planner/en/',
        categories: ['ai', 'supply-chain', 'odoo', 'identity', 'langgraph'],
        content: `
          <p>I built a procurement agent that turns a natural-language request into a purchase order and
          then actually writes it into Odoo. The concept: Plan-and-Execute (ReWOO), but the LLM does not
          decide. Code decides (feasible supplier, quantity, landed cost via FX) and a guard rejects any
          order breaking MOQ, lead time or budget.</p>
          <p>Surprising proof: a fully deterministic pipeline (no LLM) gives the same recommendation (an
          equivalence test). The LLM is there to understand natural language and to explain, not to
          decide. Measured: ReWOO 222 tokens in 2 calls vs ReAct 484 in 3; ReWOO is cheaper AND safer.</p>
          <p>The moment an agent acts, it needs its own identity: the agent writes a draft PO in Odoo
          under a least-privilege service account (governed by Authentik), only on a human approval,
          cannot self-approve (separation of duties), and a human confirms the draft. The write is
          idempotent and attributed. Validated end-to-end against a live Odoo 17; all public and open
          source.</p>
        `,
      },
    ],
  });
}
