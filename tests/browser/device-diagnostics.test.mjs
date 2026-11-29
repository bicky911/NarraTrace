import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPOSITORY_ROOT = path.resolve(TEST_DIR, '../..');
const ENGINE_DIR = path.join(TEST_DIR, 'fixtures', 'tts-engine');
const TEST_VOICE = 'NarraTrace Test Voice';
const SAMPLE = 'CONFIDENTIAL DIAGNOSTIC SAMPLE MUST NOT LEAK. Check Chrome TTS timing.';

async function closeBrowser(browser) {
  if (!browser) return;
  const process = browser.process();
  await Promise.race([
    browser.close().catch(() => {}),
    new Promise(resolve => setTimeout(resolve, 5000))
  ]);
  if (process && process.exitCode === null) process.kill('SIGKILL');
}

async function withTimeout(promise, timeoutMs, label) {
  let timer;
  try {
    return await Promise.race([
      promise,
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(`${label} timed out after ${timeoutMs}ms`)), timeoutMs);
      })
    ]);
  } finally {
    clearTimeout(timer);
  }
}

async function send(page, message) {
  return withTimeout(
    page.evaluate((payload) => chrome.runtime.sendMessage(payload), message),
    10000,
    `Extension message ${message.action}`
  );
}

async function waitForState(page, expected, timeout = 12000) {
  await page.waitForFunction(async (state) => {
    const response = await chrome.runtime.sendMessage({ action: 'GET_PLAYBACK_STATE' });
    return response?.success && response.state?.playbackState === state;
  }, { timeout }, expected);
}

test('bundled diagnostics are isolated, verify audibility, and never export sample text', {
  timeout: 75000
}, async (t) => {
  let browser;
  try {
    browser = await puppeteer.launch({
      headless: true,
      pipe: true,
      timeout: 20000,
      enableExtensions: true,
      args: ['--no-sandbox', '--disable-setuid-sandbox']
    });
  } catch (error) {
    assert.fail(`Could not launch Chromium for diagnostics checks: ${error.message}`);
  }

  t.after(async () => closeBrowser(browser));

  console.log('[diagnostics-test] Installing extensions');
  const narraTraceId = await browser.installExtension(REPOSITORY_ROOT);
  const testEngineId = await browser.installExtension(ENGINE_DIR);

  const diagnostics = await browser.newPage();
  await diagnostics.goto(`chrome-extension://${narraTraceId}/test.html`, {
    waitUntil: 'domcontentloaded',
    timeout: 10000
  });
  await diagnostics.waitForSelector('#btn-run-engine-diagnostic', { timeout: 10000 });
  diagnostics.setDefaultTimeout(10000);
  diagnostics.on('console', message => console.log('[diagnostics-page]', message.text()));
  diagnostics.on('pageerror', error => console.log('[diagnostics-page-error]', error.message));
  console.log('[diagnostics-test] Diagnostics page loaded');

  const popup = await browser.newPage();
  await popup.goto(`chrome-extension://${narraTraceId}/popup.html`, {
    waitUntil: 'domcontentloaded',
    timeout: 10000
  });

  // The popup exposes its visual toggle states to assistive technology.
  await popup.waitForFunction(() => document.body.classList.contains('is-hydrated'));

  // The popup's compact instrument-panel identity must not come at the cost
  // of legibility or undersized controls.
  const popupVisualMetrics = await popup.evaluate(() => {
    const measure = (selector) => {
      const element = document.querySelector(selector);
      const rect = element.getBoundingClientRect();
      const style = getComputedStyle(element);
      return {
        width: Math.round(rect.width),
        height: Math.round(rect.height),
        fontSize: parseFloat(style.fontSize),
        fontFamily: style.fontFamily,
        outlineWidth: style.outlineWidth
      };
    };
    return {
      bodyWidth: Math.round(document.body.getBoundingClientRect().width),
      bodyFont: getComputedStyle(document.body).fontFamily,
      sentence: measure('#sentence-box'),
      previous: measure('#ctrl-prev'),
      play: measure('#ctrl-play'),
      voice: measure('#popup-voice-select'),
      speedChip: measure('.speed-chips .chip'),
      footer: measure('#btn-toggle-pill')
    };
  });
  assert.equal(popupVisualMetrics.bodyWidth, 360);
  assert.match(popupVisualMetrics.bodyFont, /sans/i);
  assert.doesNotMatch(popupVisualMetrics.bodyFont, /mono/i);
  assert.equal(popupVisualMetrics.sentence.fontSize, 13);
  assert.ok(popupVisualMetrics.previous.width >= 40 && popupVisualMetrics.previous.height >= 40);
  assert.ok(popupVisualMetrics.play.width >= 48 && popupVisualMetrics.play.height >= 48);
  assert.ok(popupVisualMetrics.voice.height >= 42);
  assert.ok(popupVisualMetrics.speedChip.height >= 36);
  assert.ok(popupVisualMetrics.footer.height >= 42);

  // Keyboard focus must remain visibly discoverable after the visual refresh.
  await popup.keyboard.press('Tab');
  const popupFocus = await popup.evaluate(() => ({
    id: document.activeElement?.id,
    outlineStyle: getComputedStyle(document.activeElement).outlineStyle,
    outlineWidth: parseFloat(getComputedStyle(document.activeElement).outlineWidth)
  }));
  assert.ok(popupFocus.id, 'Tab should move focus to an interactive popup control');
  assert.equal(popupFocus.outlineStyle, 'solid');
  assert.ok(popupFocus.outlineWidth >= 3);

  const initialPopupState = await popup.evaluate(() => ({
    playPressed: document.getElementById('ctrl-play')?.getAttribute('aria-pressed'),
    speedGroupLabel: document.querySelector('.speed-chips')?.getAttribute('aria-label'),
    speedPressed: Array.from(document.querySelectorAll('.speed-chips .chip'), button => button.getAttribute('aria-pressed')),
    themeLabel: document.getElementById('theme-toggle')?.getAttribute('aria-label'),
    pillPressed: document.getElementById('btn-toggle-pill')?.getAttribute('aria-pressed'),
    pillLabel: document.getElementById('btn-toggle-pill')?.getAttribute('aria-label')
  }));
  assert.deepEqual(initialPopupState, {
    playPressed: 'false',
    speedGroupLabel: 'Playback speed presets',
    speedPressed: ['true', 'false', 'false', 'false'],
    themeLabel: 'Switch to light theme',
    pillPressed: 'true',
    pillLabel: 'Hide floating player'
  });

  await popup.click('.speed-chips button[data-speed="1.5"]');
  await popup.waitForFunction(() => document.querySelector('.speed-chips button[data-speed="1.5"]')?.getAttribute('aria-pressed') === 'true');
  await popup.click('#theme-toggle');
  await popup.waitForFunction(() => document.getElementById('theme-toggle')?.getAttribute('aria-label') === 'Switch to dark theme');
  await popup.click('#btn-toggle-pill');
  await popup.waitForFunction(() => document.getElementById('btn-toggle-pill')?.getAttribute('aria-pressed') === 'false');
  const toggledPopupState = await popup.evaluate(() => ({
    speedPressed: document.querySelector('.speed-chips button[data-speed="1.5"]')?.getAttribute('aria-pressed'),
    themeLabel: document.getElementById('theme-toggle')?.getAttribute('aria-label'),
    pillPressed: document.getElementById('btn-toggle-pill')?.getAttribute('aria-pressed'),
    pillLabel: document.getElementById('btn-toggle-pill')?.getAttribute('aria-label')
  }));
  assert.deepEqual(toggledPopupState, {
    speedPressed: 'true',
    themeLabel: 'Switch to dark theme',
    pillPressed: 'false',
    pillLabel: 'Show floating player'
  });
  // Restore defaults so the remainder of this integration test is isolated.
  await popup.click('.speed-chips button[data-speed="1.0"]');
  await popup.click('#theme-toggle');
  await popup.click('#btn-toggle-pill');

  // Only the bundled diagnostics page may inspect the session or start a
  // diagnostic utterance. The popup must be rejected at the background boundary.
  const deniedDiagnostic = await send(popup, {
    action: 'RUN_TTS_DIAGNOSTIC',
    requestId: 'popup-must-not-run',
    text: 'This should never be spoken.',
    voiceName: TEST_VOICE,
    extensionId: testEngineId,
    lang: 'en-US',
    rate: 1
  });
  console.log('[diagnostics-test] Popup diagnostic request rejected');
  assert.equal(deniedDiagnostic?.success, false);
  assert.match(deniedDiagnostic?.error || '', /restricted to the bundled diagnostics page/i);

  const deniedSessionInspection = await send(popup, { action: 'GET_SESSION_STORAGE' });
  console.log('[diagnostics-test] Popup session inspection rejected');
  assert.equal(deniedSessionInspection?.success, false);
  assert.match(deniedSessionInspection?.error || '', /restricted to the bundled diagnostics page/i);

  // Chrome may install a ttsEngine provider after the diagnostics page's
  // initial GET_VOICES request. Poll the background voice report first, then
  // reload the page so its normal UI hydration sees the registered provider.
  await diagnostics.waitForFunction(async (voiceName, extensionId) => {
    const response = await chrome.runtime.sendMessage({ action: 'GET_VOICES' });
    const engines = response?.success ? (response.data?.engines || []) : [];
    return engines.some(engine => (engine.voices || []).some(voice =>
      voice.voiceName === voiceName && voice.extensionId === extensionId
    ));
  }, { timeout: 20000, polling: 250 }, TEST_VOICE, testEngineId);
  await diagnostics.reload({ waitUntil: 'domcontentloaded', timeout: 10000 });
  await diagnostics.waitForSelector('#btn-run-engine-diagnostic', { timeout: 10000 });
  await diagnostics.waitForFunction((voiceName, extensionId) => {
    const select = document.getElementById('voice-select');
    return Array.from(select?.options || []).some(option =>
      option.value === voiceName && option.dataset.extensionId === extensionId
    );
  }, { timeout: 10000, polling: 100 }, TEST_VOICE, testEngineId);
  await diagnostics.select('#voice-select', TEST_VOICE);
  console.log('[diagnostics-test] Test voice selected');

  const selected = await diagnostics.$eval('#voice-select option:checked', option => ({
    voiceName: option.value,
    extensionId: option.dataset.extensionId || null,
    lang: option.dataset.lang || null
  }));
  assert.deepEqual(selected, {
    voiceName: TEST_VOICE,
    extensionId: testEngineId,
    lang: 'en-US'
  });

  // First prove that diagnostics refuses to interrupt a normal narration.
  const started = await send(diagnostics, {
    action: 'START_PLAYBACK',
    sentences: ['Normal playback owns the speech channel until it is stopped.']
  });
  assert.equal(started?.success, true);
  await waitForState(diagnostics, 'PLAYING');
  console.log('[diagnostics-test] Normal queue entered PLAYING');

  const blockedByQueue = await send(diagnostics, {
    action: 'RUN_TTS_DIAGNOSTIC',
    requestId: 'blocked-during-queue',
    text: SAMPLE,
    voiceName: selected.voiceName,
    extensionId: selected.extensionId,
    lang: selected.lang,
    rate: 1
  });
  console.log('[diagnostics-test] Diagnostic correctly blocked during normal playback');
  assert.equal(blockedByQueue?.success, false);
  assert.match(blockedByQueue?.error || '', /stop normal narratrace playback/i);

  await send(diagnostics, { action: 'STOP_PLAYBACK' });
  await waitForState(diagnostics, 'STOPPED');
  console.log('[diagnostics-test] Normal queue stopped');

  // Run the actual diagnostics page workflow. The CI provider is deliberately
  // silent, so the report must not claim an audible pass without user marking.
  await withTimeout(diagnostics.evaluate((value) => {
    const element = document.getElementById('diagnostic-sample-text');
    if (!element) throw new Error('Diagnostic sample textarea is missing.');
    element.value = value;
    element.dispatchEvent(new Event('input', { bubbles: true }));
  }, SAMPLE), 8000, 'Populate diagnostic sample');
  console.log('[diagnostics-test] Diagnostic sample populated');

  await withTimeout(diagnostics.evaluate(() => {
    const button = document.getElementById('btn-run-engine-diagnostic');
    if (!button || button.disabled) throw new Error('Run Audible Test button is unavailable.');
    button.click();
  }), 8000, 'Activate Run Audible Test');
  console.log('[diagnostics-test] Diagnostic start clicked');
  await diagnostics.waitForFunction(() =>
    document.getElementById('btn-stop-engine-diagnostic')?.disabled === false,
    { timeout: 15000, polling: 100 }
  );

  console.log('[diagnostics-test] Diagnostic request accepted by background');

  // A second diagnostic and normal queue playback must both be rejected while
  // the isolated utterance owns Chrome TTS.
  const overlappingDiagnostic = await send(diagnostics, {
    action: 'RUN_TTS_DIAGNOSTIC',
    requestId: 'second-diagnostic',
    text: 'A second utterance must be refused.',
    voiceName: selected.voiceName,
    extensionId: selected.extensionId,
    lang: selected.lang,
    rate: 1
  });
  console.log('[diagnostics-test] Concurrent diagnostic rejected');
  assert.equal(overlappingDiagnostic?.success, false);
  assert.match(overlappingDiagnostic?.error || '', /already running/i);

  const blockedNormalPlayback = await send(diagnostics, {
    action: 'START_PLAYBACK',
    sentences: ['Normal playback must not overlap diagnostic speech.']
  });
  console.log('[diagnostics-test] Normal queue blocked during diagnostic');
  assert.equal(blockedNormalPlayback?.success, false);
  assert.match(blockedNormalPlayback?.error || '', /diagnostic is active/i);

  // Wait for a terminal diagnostic state, then inspect the exact outcome.
  // This distinguishes clean completion from interruption or a missing event.
  await diagnostics.waitForFunction(() => {
    const run = document.getElementById('btn-run-engine-diagnostic');
    const stop = document.getElementById('btn-stop-engine-diagnostic');
    const exportButton = document.getElementById('btn-export-engine-diagnostic');
    return run?.disabled === false && stop?.disabled === true && exportButton?.disabled === false;
  }, { timeout: 15000, polling: 100 });
  console.log('[diagnostics-test] Diagnostic reached a terminal state');

  console.log('[diagnostics-test] Diagnostic completed without audible mark');
  const result = await diagnostics.evaluate(() => ({
    log: document.getElementById('engine-diagnostic-log')?.textContent || '',
    status: document.getElementById('engine-diagnostic-status')?.textContent || '',
    exportEnabled: !document.getElementById('btn-export-engine-diagnostic')?.disabled,
    // test.js is a classic page script with a top-level lexical binding;
    // expose only its completed, text-free report through the explicit
    // diagnostics state snapshot for deterministic browser verification.
    report: window.__NARRATRACE_DIAGNOSTIC_STATE?.report || null
  }));

  console.log('[diagnostics-test] Terminal report summary', JSON.stringify({
    status: result.status,
    resultType: result.report?.resultType,
    eventTypes: result.report?.events?.map(entry => entry.event?.type)
  }));
  assert.match(result.log, /start/i);
  assert.match(result.log, /word/i);
  assert.match(result.log, /end/i);
  assert.equal(result.report?.resultType, 'end', 'silent test provider should still deliver a clean TTS end event');
  assert.equal(result.log.includes(SAMPLE), false, 'event log must never include the diagnostic sample');
  assert.equal(result.exportEnabled, true, 'a completed diagnostic report should be exportable');
  assert.equal(result.report?.test?.sampleTextIncluded, false);
  assert.equal(JSON.stringify(result.report).includes(SAMPLE), false, 'the diagnostic report must not contain the spoken sample text');
  assert.equal(result.report?.test?.sampleCharacterCount, SAMPLE.length);
  assert.equal(result.report?.success, false, 'silent CI output must not be reported as an audible pass');
  assert.equal(result.report?.test?.audibleStartMarkedMs, null, 'the test must not invent a human audible mark');
  console.log('[diagnostics-test] Report privacy and audibility assertions passed');

  // Keep the NarraTrace diagnostic silent for 35 seconds after its initial
  // events. This crosses Chrome's ~30-second MV3 idle window and proves that
  // the diagnostic-specific session-storage heartbeat preserves the terminal
  // TTS event without relying on intermediate provider callbacks.
  const longSample = 'NARRATRACE_LONG_DIAGNOSTIC_KEEPALIVE';
  await diagnostics.evaluate((value) => {
    const element = document.getElementById('diagnostic-sample-text');
    if (!element) throw new Error('Diagnostic sample textarea is missing.');
    element.value = value;
    element.dispatchEvent(new Event('input', { bubbles: true }));
  }, longSample);

  const longStartedAt = Date.now();
  await diagnostics.evaluate(() => {
    const button = document.getElementById('btn-run-engine-diagnostic');
    if (!button || button.disabled) throw new Error('Long diagnostic button is unavailable.');
    button.click();
  });
  await diagnostics.waitForFunction(() =>
    document.getElementById('btn-stop-engine-diagnostic')?.disabled === false,
  { timeout: 15000, polling: 100 });
  await diagnostics.waitForFunction(() => {
    const run = document.getElementById('btn-run-engine-diagnostic');
    const stop = document.getElementById('btn-stop-engine-diagnostic');
    const exportButton = document.getElementById('btn-export-engine-diagnostic');
    return run?.disabled === false && stop?.disabled === true && exportButton?.disabled === false;
  }, { timeout: 45000, polling: 100 });

  const elapsedMs = Date.now() - longStartedAt;
  assert.ok(elapsedMs >= 30_000, `long diagnostic should cross the MV3 idle window (observed ${elapsedMs}ms)`);
  const longReport = await diagnostics.evaluate(() =>
    window.__NARRATRACE_DIAGNOSTIC_STATE?.report || null
  );
  assert.equal(longReport?.resultType, 'end', 'long diagnostic should receive its terminal TTS event');
  assert.equal(longReport?.success, false, 'silent fixture must not be reported as an audible pass');
  assert.equal(longReport?.test?.sampleTextIncluded, false);
  assert.equal(JSON.stringify(longReport).includes(longSample), false);
  assert.ok(
    longReport?.events?.some(entry => entry.event?.type === 'end'),
    'long diagnostic report should contain the terminal end event'
  );
  console.log('[diagnostics-test] 35-second diagnostic survived the MV3 idle window');
});
