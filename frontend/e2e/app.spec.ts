import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

async function createAnalysis(page: Page): Promise<string> {
  await page.goto('/preferences');
  await page.getByRole('button', { name: 'Run Analysis' }).click();
  await expect(page).toHaveURL(/\/analyses\/[0-9a-f-]+\/results$/);
  await expect(page.getByRole('heading', { name: 'Recommendation Stability' })).toBeVisible();
  return page.url();
}

async function expectNoSeriousAccessibilityViolations(page: Page) {
  await page.waitForTimeout(1_600);
  const results = await new AxeBuilder({ page }).analyze();
  const serious = results.violations.filter(
    (violation) => violation.impact === 'serious' || violation.impact === 'critical',
  );
  expect(serious, JSON.stringify(serious, null, 2)).toEqual([]);
}

test('simple analysis survives refresh and opens related analysis routes', async ({ page }) => {
  const resultUrl = await createAnalysis(page);

  await page.reload();
  await expect(page).toHaveURL(resultUrl);
  await expect(page.getByText('Method: Direct Weighting + TOPSIS')).toBeVisible();

  await page.getByRole('button', { name: 'All Rankings' }).click();
  await expect(page).toHaveURL(/\/rankings$/);
  await expect(page.getByRole('heading', { name: /Full Rankings/i })).toBeVisible();

  await page.goto(resultUrl);
  await page.getByRole('button', { name: 'Compare Top 3' }).click();
  await expect(page).toHaveURL(/\/compare$/);
  await expect(page.getByRole('heading', { name: /Compare/i })).toBeVisible();

  await page.goto(resultUrl);
  await page.getByRole('button', { name: 'AI Explanation' }).click();
  await expect(page).toHaveURL(/\/explain$/);
  await expect(page.getByRole('heading', { name: /AI Ranking Explanation/i })).toBeVisible();
});

test('camera availability can be exercised without physical media hardware', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: async () => new MediaStream(),
      },
    });
    class MockWebSocket {
      static OPEN = 1;
      readyState = MockWebSocket.OPEN;
      onopen: (() => void) | null = null;
      onmessage: ((event: MessageEvent) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: (() => void) | null = null;
      constructor() {
        setTimeout(() => this.onopen?.(), 0);
      }
      send() {}
      close() {
        this.onclose?.();
      }
    }
    Object.defineProperty(window, 'WebSocket', { configurable: true, value: MockWebSocket });
  });

  await page.goto('/identify');
  await page.getByRole('button', { name: 'Use Camera' }).click();
  await expect(page.getByRole('button', { name: 'Capture' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Cancel' })).toBeVisible();
});

for (const route of ['/', '/phones', '/preferences', '/identify']) {
  test(`primary page ${route} has no serious accessibility violations`, async ({ page }) => {
    await page.goto(route);
    await expect(page.locator('main')).toBeVisible();
    await expectNoSeriousAccessibilityViolations(page);
  });
}

test('landing page desktop screenshot', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Find Your Perfect Smartphone/i })).toBeVisible();
  await page.waitForTimeout(1_200);
  await expect(page).toHaveScreenshot('landing-desktop.png', { fullPage: true });
});

test('landing page mobile screenshot and keyboard-operable navigation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Find Your Perfect Smartphone/i })).toBeVisible();
  const menu = page.getByRole('button', { name: 'Toggle navigation' });
  await menu.focus();
  await page.keyboard.press('Enter');
  await expect(menu).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByRole('link', { name: 'Analyze' })).toBeVisible();
  await page.waitForTimeout(1_200);
  await expect(page).toHaveScreenshot('landing-mobile-menu.png', { fullPage: true });
});
