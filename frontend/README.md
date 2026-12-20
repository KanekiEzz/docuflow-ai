# DocuFlow AI Frontend

Standalone invoice operations workspace built with Next.js App Router, TypeScript, Tailwind CSS 4, shadcn/ui-compatible local components, and lucide-react. The backend API is not exposed yet. All simulated backend interactions live in `src/lib/api.ts`; UI components call the typed service methods and do not make direct network requests.

## Start

```bash
pnpm install
cp .env.example .env.local
pnpm dev
```

Open `http://localhost:3000`. `NEXT_PUBLIC_API_URL` is reserved for future API wiring. Current interactions run against realistic in-memory mock records and reset on a page reload.

## Included screens

- `/` — processing overview, queue metrics, recent activity, and PDF drop zone.
- `/invoices` — three-column invoice queue, document preview, editable extraction and validation panels, workflow trace, review actions, and Co-Pilot drawer.
- `/invoices/[id]` — the same workspace focused on a specific invoice.

The upload flow simulates an invoice moving through ingestion, extraction, validation, and review. Invoice edits, approve/reject actions, queue filters, search, J/K navigation, command search (`⌘K`), theme toggle, evidence links, and grounded Co-Pilot replies are local mock behavior. The PDF viewer renders a sample invoice preview; it does not load the uploaded file.

## Project structure

```text
src/
├── app/                 # App Router pages and theme tokens
├── components/
│   ├── dashboard/       # Overview KPIs and upload area
│   ├── layout/          # Command bar and application frame
│   ├── ui/              # Local shadcn/ui-style primitives
│   └── workspace/       # Queue, preview, validation, trace, and Co-Pilot
├── lib/
│   ├── api.ts            # Typed async mock service; future fetch boundary
│   ├── mock-data.ts      # Sample invoices and execution states
│   └── utils.ts
└── types/invoice.ts      # Invoice, finding, evidence, and workflow types
```

## Commands

```bash
pnpm dev
pnpm lint
pnpm typecheck
pnpm build
```

Tailwind is configured with CSS-first v4 tokens. Local primitives follow the shadcn/ui component pattern and are configured in `components.json`; use the shadcn CLI to add additional components when registry access is available.
