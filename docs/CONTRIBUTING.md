# Contributing to Shanaya App

Thank you for contributing to the Shanaya App companion platform. Please adhere to these team standards when authoring changes.

---

## 1. Development Principles

1. **Modern Romantic Noir Design System:** Preserve the established visual direction (background `#17131E`, elevated surface `#35253F`, primary accent `#C77D96`, text `#F2EDE9`, premium accent `#D5AE78`).
2. **TypeScript Strict Mode:** Maintain strict type definitions across all frontend components and contracts.
3. **Smallest Reasonable Changes:** Keep pull requests focused, concise, and modular.
4. **Zero-Knowledge Privacy:** Never add administrative endpoints that inspect private consumer dialogue or unencrypted personal memories.
5. **No Canned Fallbacks:** Never mask AI inference failures with canned conversation replies. Return structured HTTP 503 errors when the local model is offline.

---

## 2. Pull Request Workflow

1. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```
2. Make your changes and run the local verification suite:
   ```bash
   # 1. Pre-commit security scan
   npm run security:scan

   # 2. Frontend Vitest unit tests
   npm test

   # 3. TypeScript strict check
   npm run typecheck

   # 4. Next.js production build
   npm run build

   # 5. Backend unit tests (1,008 tests)
   uv run --project apps/api pytest apps/api/tests/unit
   ```
3. Commit with standard conventional commit messages (`feat: ...`, `fix: ...`, `docs: ...`, `test: ...`).
4. Push to the private repository and open a Pull Request for review.
