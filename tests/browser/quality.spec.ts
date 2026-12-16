// Real-provider synthetic timing/continuity scenarios. These do not award fluency scores.
import { test, expect, type BrowserContext, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { signup } from './helpers';
const release = process.env.SHANAYA_QUALITY_RELEASE ?? 'instructions';
const cases = [
  { language: 'en', script: 'latin', content: 'Reply in English, one short sentence: a kind thought about a tiring day.' },
  { language: 'hi', script: 'devanagari', content: 'हिंदी में देवनागरी लिपि में एक छोटा वाक्य: थकाने वाले दिन के लिए हौसला दीजिए।' },
  { language: 'hinglish', script: 'latin', content: 'Natural Hinglish Roman script mein ek chhota sentence: tiring day ke liye kuch kind bolo.' },
  { language: 'gu', script: 'gujarati', content: 'ગુજરાતીમાં ગુજરાતી લિપિમાં એક ટૂંકું વાક્ય: થાકભર્યા દિવસ પછી હિંમત આપો.' },
];
test.describe.configure({ mode: 'default' });
let context: BrowserContext; let page: Page;
const metrics: unknown[] = [];
test.beforeAll(async ({ browser, request }) => {
  context = await browser.newContext({ baseURL: 'http://localhost:33003' }); page = await context.newPage();
  await signup(page, request, `quality-${crypto.randomUUID()}@example.com`);
});
test.afterEach(async ({}, info) => {
  if (info.status !== info.expectedStatus) metrics.push({ status: 'browser_scenario_failed', scenario: info.title, human_review: 'pending' });
});
test.afterAll(async () => {
  mkdirSync('test-results', { recursive: true });
  const path = `test-results/task0051-${release}-browser.json`;
  const previous = existsSync(path) ? JSON.parse(readFileSync(path, 'utf8')).metrics : [];
  const combined = [...previous, ...metrics];
  const scenarioCount = new Set(combined.map((row: any) => row.scenario?.split(' ')[0] ?? `${row.language}/${row.mode}`)).size;
  writeFileSync(path, JSON.stringify({ release, scheduled_scenarios: scenarioCount, scheduled_user_turns: scenarioCount * 2, synthetic: true, human_review: 'pending', metrics: combined }, null, 2));
  await context?.close();
});
for (const item of cases) for (const mode of ['auto', 'romantic', 'playful', 'deep_connection']) {
  test(`${item.language}/${mode} real approved text and acknowledgement continuity`, async () => {
    await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
    if (mode !== 'auto') {
      await page.evaluate(async (m) => {
        const list = await (await fetch('/api/v1/conversations')).json();
        const conv = list.items?.[0];
        if (!conv) return;
        const me = await (await fetch('/api/v1/auth/csrf')).json();
        await fetch(`/api/v1/conversations/${conv.id}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': me.csrf_token },
          body: JSON.stringify({ mode: m }),
        });
      }, mode);
      await page.reload();
    }
    for (const [index, content] of [item.content, 'Okay.'].entries()) {
      const previous = await page.locator('[data-message-role="assistant"]').count();
      await page.evaluate(previous => {
        const state = window as typeof window & { qualityStart: number; qualityVisible?: number };
        state.qualityStart = performance.now(); state.qualityVisible = undefined;
        document.addEventListener('submit', () => { state.qualityStart = performance.now(); }, { once: true, capture: true });
        const observer = new MutationObserver(() => {
          if (!state.qualityVisible && (document.querySelector('[data-approved-text]')?.textContent || document.querySelectorAll('[data-message-role="assistant"]').length > previous)) { state.qualityVisible = performance.now(); observer.disconnect(); }
        }); observer.observe(document.body, { childList: true, subtree: true, characterData: true });
      }, previous);
      await page.getByLabel('Message Shanaya', { exact: true }).fill(content);
      await page.getByRole('button', { name: 'Send message', exact: true }).click();
      await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(previous + 1, { timeout: 95000 });
      await expect(page.getByRole('button', { name: 'Stop generation' })).toHaveCount(0);
      const row = await page.evaluate(async () => {
        const state = window as typeof window & { qualityStart: number; qualityVisible?: number };
        const observedEnd = performance.now();
        const list = await (await fetch('/api/v1/conversations')).json(); const id = list.items[0].id;
        const states = await (await fetch(`/api/v1/conversations/${id}/generations`)).json();
        return { generation_id: states.items[0].id, status: states.items[0].status, prompt_version: states.items[0].prompt_version,
          first_approved_dom_seconds: ((state.qualityVisible ?? performance.now()) - state.qualityStart) / 1000, delivery_end_to_end_seconds: (observedEnd - state.qualityStart) / 1000,
          text: states.items[0].assistant_message.content, usage: states.items[0].usage };
      });
      expect(row.status).toBe('completed'); expect(row.prompt_version).toBe(release === 'baseline' ? '1.0.0' : '1.1.0');
      expect(row.text).not.toMatch(/<think>|<\|im_|reasoning_content/);
      metrics.push({ language: item.language, expected_script: item.script, mode, user_turn: index + 1, ...row });
    }
  });
}
