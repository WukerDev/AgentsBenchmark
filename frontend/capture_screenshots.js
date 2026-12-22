import puppeteer from 'puppeteer-core';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const currentFilePath = fileURLToPath(import.meta.url);
const currentDirPath = path.dirname(currentFilePath);

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const APP_URL = 'http://127.0.0.1:8000';
const OUTPUT_DIR = path.resolve(currentDirPath, '..', 'docs', 'screenshots');

const SCREENSHOT_PLAN = [
  {
    file: '01_dashboard_control_center.png',
    tabKeywords: ['centrum sterowania'],
    height: 1020,
    delayMs: 900,
  },
  {
    file: '02_task_lab_debate.png',
    tabKeywords: ['laboratorium'],
    height: 1060,
    delayMs: 1200,
  },
  {
    file: '08_analytics_hypotheses.png',
    tabKeywords: ['analityka', 'graf roju'],
    height: 1050,
    delayMs: 1000,
  },
  {
    file: '03_agents_configuration.png',
    tabKeywords: ['konfiguracja agentów'],
    height: 1020,
    delayMs: 900,
  },
  {
    file: '04_results_and_charts.png',
    tabKeywords: ['wyniki', 'wykresy'],
    height: 1380,
    delayMs: 1500,
    scrolledFile: '04b_publication_figures_gallery.png',
    scrollOffsetY: 340,
  },
  {
    file: '05_thesis_chapter_draft.png',
    tabKeywords: ['praca', 'rozdział', 'latex', 'podgląd'],
    height: 1050,
    delayMs: 900,
  },
];

async function run() {
  ensureDirectory(OUTPUT_DIR);

  console.log('Launching Chrome from:', CHROME_PATH);
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    defaultViewport: {
      width: 1600,
      height: 1050,
      deviceScaleFactor: 2,
    },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  try {
    const page = await browser.newPage();
    console.log('Navigating to:', APP_URL);
    await page.goto(APP_URL, { waitUntil: 'networkidle2' });
    await wait(2000);

    const detectedTabs = await getTabLabels(page);
    console.log('Detected tabs:', detectedTabs);

    for (const step of SCREENSHOT_PLAN) {
      await captureTabStep(page, step);
    }

    await captureOllamaDialog(page);
    await captureLightTheme(page);

    console.log('All screenshots captured successfully in:', OUTPUT_DIR);
  } finally {
    await browser.close();
  }
}

async function captureTabStep(page, step) {
  const clicked = await clickTabByKeywords(page, step.tabKeywords);
  if (!clicked) {
    console.warn(`Tab not found for ${step.file} (keywords: ${step.tabKeywords.join(', ')})`);
    return;
  }

  await page.setViewport({ width: 1600, height: step.height, deviceScaleFactor: 2 });
  await resetScroll(page);
  await wait(step.delayMs);

  console.log(`Capturing ${step.file} ...`);
  await page.screenshot({ path: path.join(OUTPUT_DIR, step.file) });

  if (step.scrolledFile) {
    await page.evaluate((offsetY) => window.scrollBy(0, offsetY), step.scrollOffsetY);
    await wait(800);
    console.log(`Capturing ${step.scrolledFile} ...`);
    await page.screenshot({ path: path.join(OUTPUT_DIR, step.scrolledFile) });
    await resetScroll(page);
  }
}

async function captureOllamaDialog(page) {
  await clickTabByKeywords(page, ['centrum sterowania']);
  await wait(600);

  const opened = await page.evaluate(() => {
    const buttons = Array.from(document.querySelectorAll('button'));
    const target = buttons.find((button) => {
      const text = (button.textContent || '').toLowerCase();
      return text.includes('modele ollama') || text.includes('pobierz model ollama');
    });
    if (!target) {
      return false;
    }
    target.click();
    return true;
  });

  if (!opened) {
    console.warn('Ollama dialog button not found.');
    return;
  }

  await page.setViewport({ width: 1600, height: 1050, deviceScaleFactor: 2 });
  await wait(1200);
  console.log('Capturing 07_ollama_model_manager.png ...');
  await page.screenshot({ path: path.join(OUTPUT_DIR, '07_ollama_model_manager.png') });
  await page.keyboard.press('Escape');
  await wait(600);
}

async function captureLightTheme(page) {
  await clickTabByKeywords(page, ['centrum sterowania']);
  await page.setViewport({ width: 1600, height: 1020, deviceScaleFactor: 2 });
  await resetScroll(page);

  const themeButton = await page.$('button[title*="Tryb"], button .mdi-weather-sunny, button .mdi-weather-night');
  if (!themeButton) {
    console.warn('Theme toggle button not found.');
    return;
  }

  await themeButton.click();
  await wait(800);
  console.log('Capturing 06_dashboard_light_theme.png ...');
  await page.screenshot({ path: path.join(OUTPUT_DIR, '06_dashboard_light_theme.png') });
}

async function clickTabByKeywords(page, keywords) {
  return page.evaluate((searchTerms) => {
    const tabs = Array.from(document.querySelectorAll('.v-tab'));
    const matched = tabs.find((tab) => {
      const text = (tab.textContent || '').toLowerCase();
      return searchTerms.some((term) => text.includes(term));
    });
    if (!matched) {
      return false;
    }
    matched.scrollIntoView({ behavior: 'instant', inline: 'center' });
    matched.click();
    return true;
  }, keywords);
}

async function getTabLabels(page) {
  return page.evaluate(() =>
    Array.from(document.querySelectorAll('.v-tab')).map((tab) => (tab.textContent || '').trim())
  );
}

async function resetScroll(page) {
  await page.evaluate(() => window.scrollTo(0, 0));
}

function ensureDirectory(directoryPath) {
  if (!fs.existsSync(directoryPath)) {
    fs.mkdirSync(directoryPath, { recursive: true });
  }
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

run().catch((error) => {
  console.error('Error during screenshot capture:', error);
  process.exit(1);
});