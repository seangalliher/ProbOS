import { defineConfig } from '@playwright/test';

const port = Number(process.env.PROBOS_AD1308S3B_PORT ?? '5207');
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error('PROBOS_AD1308S3B_PORT must be an integer between 1024 and 65535');
}
const origin = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './e2e',
  testMatch: 'ad1308s3b-shells.spec.ts',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  outputDir: './test-results/ad1308s3b',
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
    { name: 'c390', use: { viewport: { width: 390, height: 844 }, isMobile: false, hasTouch: false } },
    { name: 'c768', use: { viewport: { width: 768, height: 1024 }, isMobile: false, hasTouch: false } },
    { name: 'c1440', use: { viewport: { width: 1440, height: 1000 }, isMobile: false, hasTouch: false } },
    // AD-1308 S3e-D2: the declared wide desktop (as #1369's matrix).
    { name: 'c1920', use: { viewport: { width: 1920, height: 1080 }, isMobile: false, hasTouch: false } },
    // A touch phone: a coarse pointer, so a width of 768 or less routes to Mobile.
    { name: 'padd390', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
    { name: 'padd768', use: { viewport: { width: 768, height: 1024 }, isMobile: true, hasTouch: true } },
  ],
  webServer: {
    command: 'npm run dev -- --config vite.ad1308s3b.config.ts',
    url: origin,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
