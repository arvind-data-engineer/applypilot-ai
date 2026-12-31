# ApplyPilot AI Frontend

Next.js App Router frontend for ApplyPilot AI (Phase 1 foundation).

```bash
npm install
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` (default:
`http://127.0.0.1:8000/api/v1`).

Checks:

```bash
npm test
npm run typecheck
npm run lint
```

See the root `README.md` and `docs/` for full setup instructions.
