# API contracts

`client.ts` preserves the existing future-feature/domain interface. It does not connect speculative catalog, media, subscription or AI endpoints.

`generated/transport.d.ts` is generated from FastAPI's `contracts/openapi.json`; it includes operational, approved authentication/account, and private conversation and persona-preview DTOs. `account-client.ts` consumes those generated types, sends same-origin HttpOnly cookies, keeps synchronizer tokens in memory, and cancels/invalidates account requests across identity changes. `lib/auth-context.tsx` owns account lifecycle. Existing UI/domain types remain in `lib/types.ts`; browser demo state stays separate.

Run `npm run api:generate` after approved API changes; `npm run api:check` rejects drift in either artifact. Generation requires locked npm/uv dependencies but no services or secrets. See [architecture and security boundaries](../../docs/AUTH_CONVERSATIONS.md).
