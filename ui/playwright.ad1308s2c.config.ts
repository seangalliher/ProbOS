import { defineConfig } from '@playwright/test';

const port = Number(process.env.PROBOS_AD1308S2C_PORT ?? '5205');
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error('PROBOS_AD1308S2C_PORT must be an integer between 1024 and 65535');
}
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './e2e',
  testMatch: 'ad1308s2c-canvas-miss.spec.ts',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  outputDir: './test-results/ad1308s2c',
  reporter: [['list']],
  use: {
    baseURL: origin,
    browserName: 'chromium',
    launchOptions: { args: process.platform === 'win32' ? ['--use-angle=d3d11'] : [] },
    serviceWorkers: 'block',
    permissions: [],
    deviceScaleFactor: 1,
    locale: 'en-US',
    timezoneId: 'UTC',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'w390', use: { viewport: { width: 390, height: 844 }, isMobile: false, hasTouch: false } },
    { name: 'w768', use: { viewport: { width: 768, height: 1024 }, isMobile: false, hasTouch: false } },
    { name: 'w1440', use: { viewport: { width: 1440, height: 1000 }, isMobile: false, hasTouch: false } },
    // AD-1308 S3e-D2: the declared wide desktop (as #1369's matrix).
    { name: 'w1920', use: { viewport: { width: 1920, height: 1080 }, isMobile: false, hasTouch: false } },
    // The same shell as w390 (isMobile stays false), with touch input.
    { name: 'w390-touch', use: { viewport: { width: 390, height: 844 }, isMobile: false, hasTouch: true } },
  ],
  webServer: {
    command: 'npm run dev -- --config vite.ad1308s2c.config.ts',
    url: origin,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
