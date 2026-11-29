# NarraTrace browser regression tests

The browser suite runs the real Manifest V3 extension in Chromium and installs a small deterministic Chrome TTS engine fixture. The fixture is not a production voice engine and does not generate audio; it emits real `chrome.ttsEngine` events with controlled timing.

## Run locally

Requires Node.js 22 or later and a Chromium/Chrome binary supported by Puppeteer.

From the repository root:

```bash
npm install --prefix tests/browser --no-save --no-package-lock puppeteer@25.17.0
node --test tests/browser/service-worker-recovery.test.mjs tests/browser/content-extraction.test.mjs tests/browser/accessibility.test.mjs tests/browser/device-diagnostics.test.mjs
node --test tests/browser/performance-profile.test.mjs
node --test tests/browser/extension-runtime-profile.test.mjs
```

The Chromium browser tests cover:

- **Service-worker recovery:** starts a two-sentence session, forcibly closes the NarraTrace service-worker target during the first utterance, and verifies the restored queue submits the second sentence exactly once.
- **Content extraction:** parses a structured research article, verifies site chrome is excluded, executes the production content-block selector and references cutoff, and checks sentence and word ranges across nested DOM text nodes.
- **Accessibility:** validates Focus Reader keyboard navigation, dialog dismissal, focus trapping and focus restoration, including the compact/auto-tucked player state.
- **Real-engine diagnostics:** checks selected-voice validation, access restrictions, playback isolation, event timing, manual audibility gating and sample-text redaction—including provider errors that echo the utterance.
- **Diagnostic worker lifetime:** holds a single-word silent utterance for 35 seconds—past Chrome's approximately 30-second MV3 idle window—and requires the terminal event to reach NarraTrace.
- **Large-page performance:** profiles production block selection and sentence-range mapping for 1,200 paragraphs, records renderer heap/script-duration deltas, and applies a coarse CI regression ceiling.

The browser suite is separate from the deterministic VM tests in `tests/playback-manager.test.mjs`, the tokenizer tests in `tests/sentence-tokenizer.test.mjs`, and the resource-lifecycle unit tests in `tests/resource-lifecycle.test.mjs`. The TTS fixture exercises Chrome's event API but does not validate the audio quality or latency of a user's installed neural voice engines.


## Extension renderer workload profile

Run the real-extension idle/playback profile with:

```bash
node --test tests/browser/extension-runtime-profile.test.mjs
```

The test serves a repeatable 240-paragraph article on localhost, lets the real Manifest V3 content script initialise, samples Chromium renderer script/task time and heap during an idle window, then starts narration through the extension and samples again during active playback. Its deterministic TTS fixture emits word-boundary events throughout each utterance so the active interval includes word-highlighting work.

Results are diagnostic baselines only. They are not a full device CPU benchmark, and no performance budget is claimed until repeated runs on representative user hardware are compared.
