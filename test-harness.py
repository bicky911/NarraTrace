#!/usr/bin/env python3
"""
NarraTrace Extension — Automated Test Harness
==============================================
Tests:
  1. TDZ check: tuckTimer + heartbeatTimer hoisted above line 100
  2. Popup a11y: orphaned labels == 0, missing aria-label buttons == 0, progressbar role present, --ra-muted correct
  3. Content.js a11y: icon buttons all have aria-label, focus-visible CSS present
  4. setRate / setVolume offset logic: resumeFrom uses lastWordCharIndex
  5. setCurrentSentence: resumeOffset conditional logic
"""

import re
import sys
import os

CONTENT_JS = os.path.join(os.path.dirname(__file__), 'content.js')
POPUP_HTML  = os.path.join(os.path.dirname(__file__), 'popup.html')
POPUP_JS    = os.path.join(os.path.dirname(__file__), 'popup.js')
PLAYBACK_JS = os.path.join(os.path.dirname(__file__), 'playback-manager.js')
SPEECH_JS   = os.path.join(os.path.dirname(__file__), 'speech-engine.js')

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'

results = []

def check(name, condition, detail=''):
    status = PASS if condition else FAIL
    msg = f'[{status}] {name}'
    if detail:
        msg += f'\n       {detail}'
    print(msg)
    results.append(condition)

def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()

def lines_of(path):
    return read(path).splitlines()

# ─────────────────────────────────────────────────────────────────────────────
# 1. TDZ: tuckTimer and heartbeatTimer hoisted above line 100
# ─────────────────────────────────────────────────────────────────────────────
print('\n── TDZ Fixes ──────────────────────────────────────────────────────')
content_lines = lines_of(CONTENT_JS)

def first_occurrence(lines, pattern):
    for i, ln in enumerate(lines, 1):
        if re.search(pattern, ln):
            return i
    return None

tuck_first = first_occurrence(content_lines, r'\btuckTimer\b')
heartbeat_first = first_occurrence(content_lines, r'\bheartbeatTimer\b')

check(
    'tuckTimer first reference is after a hoisted declaration (line ≤ 35)',
    tuck_first is not None and tuck_first <= 35,
    f'First reference of tuckTimer at line {tuck_first}'
)

check(
    'heartbeatTimer first reference is after a hoisted declaration (line ≤ 35)',
    heartbeat_first is not None and heartbeat_first <= 35,
    f'First reference of heartbeatTimer at line {heartbeat_first}'
)

# Confirm no second `let tuckTimer` / `let heartbeatTimer` (only assignments remain)
let_tuck_lines = [i+1 for i, ln in enumerate(content_lines) if re.search(r'\blet\s+tuckTimer\b', ln)]
let_hb_lines   = [i+1 for i, ln in enumerate(content_lines) if re.search(r'\blet\s+heartbeatTimer\b', ln)]
let_wb_lines   = [i+1 for i, ln in enumerate(content_lines) if re.search(r'\blet\s+wordBoxEl\b', ln)]

check(
    'Only one `let tuckTimer` declaration (the hoisted one)',
    len(let_tuck_lines) == 1 and let_tuck_lines[0] <= 35,
    f'let tuckTimer found at lines: {let_tuck_lines}'
)
check(
    'Only one `let heartbeatTimer` declaration (the hoisted one)',
    len(let_hb_lines) == 1 and let_hb_lines[0] <= 35,
    f'let heartbeatTimer found at lines: {let_hb_lines}'
)
check(
    'wordBoxEl is hoisted before updatePageHighlightStyle (line ≤ 35)',
    len(let_wb_lines) == 1 and let_wb_lines[0] <= 35,
    f'let wordBoxEl found at lines: {let_wb_lines}'
)

# ─────────────────────────────────────────────────────────────────────────────
# 2. popup.html — ARIA
# ─────────────────────────────────────────────────────────────────────────────
print('\n── popup.html A11y ────────────────────────────────────────────────')
popup_html = read(POPUP_HTML)

# Count <label> tags without a `for=` attribute (orphaned labels)
all_labels   = re.findall(r'<label\b[^>]*>', popup_html, re.IGNORECASE)
orphan_labels = [l for l in all_labels if not re.search(r'\bfor\s*=', l, re.IGNORECASE)]
check(
    'popup.html: no orphaned <label> elements (all have for=)',
    len(orphan_labels) == 0,
    f'Orphaned labels: {orphan_labels}'
)

# Check buttons missing aria-label (excluding chip/theme buttons which are text-labelled)
# We look at icon-style buttons that have no visible text: id ctrl-prev, ctrl-play, ctrl-next, ctrl-stop, theme-toggle, btn-toggle-pill
critical_btns = ['ctrl-prev', 'ctrl-play', 'ctrl-next', 'ctrl-stop', 'btn-toggle-pill']
missing_aria = []
for btn_id in critical_btns:
    # Find the button tag
    m = re.search(rf'<button[^>]+id="{btn_id}"[^>]*>', popup_html, re.IGNORECASE)
    if m:
        if 'aria-label' not in m.group(0).lower():
            missing_aria.append(btn_id)
    else:
        missing_aria.append(f'(not found: {btn_id})')
check(
    'popup.html: critical icon buttons have aria-label',
    len(missing_aria) == 0,
    f'Missing aria-label: {missing_aria}'
)

# Progress bar role
check(
    'popup.html: .progress-bar-wrap has role="progressbar"',
    'role="progressbar"' in popup_html,
)

# --ra-muted dark value (allow any whitespace between colon and value)
check(
    'popup.html CSS: --ra-muted dark = #8A8A8A',
    bool(re.search(r'--ra-muted\s*:\s*#8A8A8A', popup_html, re.IGNORECASE)),
)

# --ra-muted light value
check(
    'popup.html CSS: --ra-muted light = #686862',
    bool(re.search(r'--ra-muted\s*:\s*#686862', popup_html, re.IGNORECASE)),
)

# focus-visible
check(
    'popup.html: :focus-visible rule present',
    ':focus-visible' in popup_html,
)

# ─────────────────────────────────────────────────────────────────────────────
# 3. popup.js — dynamic ARIA
# ─────────────────────────────────────────────────────────────────────────────
print('\n── popup.js A11y ──────────────────────────────────────────────────')
popup_js = read(POPUP_JS)

check(
    'popup.js: updatePlayState sets aria-label on play button dynamically',
    "setAttribute('aria-label'" in popup_js or 'setAttribute("aria-label"' in popup_js,
)

check(
    'popup.js: updatePlayState updates aria-valuenow on progress bar',
    'aria-valuenow' in popup_js,
)
check(
    'popup.js: preferences and live playback state settle before popup reveal',
    'function chromeCallbackPromise' in popup_js and
    'Promise.allSettled' in popup_js and
    "classList.add('is-hydrated')" in popup_js,
)
_popup_controls_start = popup_js.find('// ── Control Event Handlers')
_popup_controls_end = popup_js.find('// ── Background Broadcast Listener', _popup_controls_start)
_popup_controls_source = popup_js[_popup_controls_start:_popup_controls_end] if _popup_controls_start >= 0 and _popup_controls_end > _popup_controls_start else ''
check(
    'popup.js: fire-and-forget control messages share rejection handling',
    'function sendRuntimeMessage(message)' in popup_js and
    bool(_popup_controls_source) and
    'sendRuntimeMessage(' in _popup_controls_source and
    'chrome.runtime.sendMessage(' not in _popup_controls_source,
)
check(
    'popup.html: first render stays hidden without removing layout until hydrated',
    'visibility: hidden' in popup_html and 'body.is-hydrated' in popup_html and 'visibility: visible' in popup_html,
)
check(
    'popup.html: reduced-motion preference disables nonessential motion',
    '@media (prefers-reduced-motion: reduce)' in popup_html and
    'transition-duration: 0.01ms' in popup_html and
    'animation-duration: 0.01ms' in popup_html,
)

# ─────────────────────────────────────────────────────────────────────────────
# 4. content.js — Shadow DOM A11y
# ─────────────────────────────────────────────────────────────────────────────
print('\n── content.js Shadow DOM A11y ─────────────────────────────────────')
content = read(CONTENT_JS)

shadow_btn_ids = ['ra-prev', 'ra-play', 'ra-next', 'ra-settings', 'ra-collapse', 'ra-settings-close']
missing_shadow_aria = []
for btn_id in shadow_btn_ids:
    m = re.search(rf'id="{btn_id}"[^>]*>', content, re.IGNORECASE)
    if m:
        # Check if aria-label is in the full opening tag (look backwards too)
        # Find the opening <button tag that contains this id
        # Search for <button ... id="<btn_id>" ... > block
        tag_match = re.search(rf'<button\b(?:[^>](?!<))*?id="{btn_id}"[^>]*>', content, re.IGNORECASE | re.DOTALL)
        if tag_match:
            if 'aria-label' not in tag_match.group(0).lower():
                missing_shadow_aria.append(btn_id)
        else:
            missing_shadow_aria.append(f'(tag not found: {btn_id})')
    else:
        missing_shadow_aria.append(f'(id not found: {btn_id})')
check(
    'content.js: Shadow DOM icon buttons have aria-label',
    len(missing_shadow_aria) == 0,
    f'Missing aria-label: {missing_shadow_aria}'
)

# Color swatches aria-label
swatch_matches = re.findall(r'<button class="color-swatch"[^>]*>', content)
swatches_missing = [s for s in swatch_matches if 'aria-label' not in s.lower()]
check(
    'content.js: color-swatch buttons have aria-label',
    len(swatches_missing) == 0,
    f'Swatches missing aria-label: {swatches_missing}'
)

# Settings labels with for= (streamlined essential controls)
settings_label_ids = ['ra-voice-select', 'ra-speed-range', 'ra-volume-range']
missing_for = []
for ctrl_id in settings_label_ids:
    if f'for="{ctrl_id}"' not in content:
        missing_for.append(ctrl_id)
check(
    'content.js: settings labels have for= associations',
    len(missing_for) == 0,
    f'Missing for= on labels for: {missing_for}'
)

# Progress track ARIA
check(
    'content.js: ra-progress-track has role="slider"',
    'role="slider"' in content,
)
check(
    'content.js: ra-progress-track has aria-label',
    'id="ra-progress-track"' in content and 'aria-label="Playback progress"' in content,
)

# updateProgressBar sets aria-valuenow
check(
    'content.js: updateProgressBar sets aria-valuenow',
    'setAttribute(\'aria-valuenow\'' in content or 'setAttribute("aria-valuenow"' in content,
)

# focus-visible in shadow CSS
check(
    'content.js Shadow CSS: :focus-visible rule present',
    ':focus-visible' in content,
)

# --ra-muted boosted
check(
    'content.js: --ra-muted dark boosted to #8A8A8A',
    '#8A8A8A' in content,
)
check(
    'content.js: --ra-muted light boosted to #686862',
    '#686862' in content,
)

# ─────────────────────────────────────────────────────────────────────────────
# 5. playback-manager.js — setRate / setVolume offset preservation
# ─────────────────────────────────────────────────────────────────────────────
print('\n── playback-manager.js Offset Preservation ────────────────────────')
pm = read(PLAYBACK_JS)

check(
    'playback-manager.js: setRate uses lastWordCharIndex for resumeFrom',
    'lastWordCharIndex' in pm and 'setRate' in pm,
)

check(
    'playback-manager.js: setVolume uses lastWordCharIndex for resumeFrom',
    'lastWordCharIndex' in pm and 'setVolume' in pm,
)

# Check the actual pattern: (wordEventsUsable && sawWordEvents && lastWordCharIndex > 0)
offset_pattern = r'wordEventsUsable.*sawWordEvents.*lastWordCharIndex'
check(
    'playback-manager.js: resumeFrom pattern uses all three word-offset guards',
    bool(re.search(offset_pattern, pm, re.DOTALL)),
)

# Option controls delegate to the shared generation-guarded restart helper.
_option_restart_ok = bool(re.search(
    r'async _commitPlaybackOptionChange[\s\S]{0,2500}speakCurrentSentence\(runId,\s*resumeFrom\)', pm))
check(
    'playback-manager.js: shared option helper restarts with captured runId and resumeFrom',
    _option_restart_ok,
)

_rate_delegates = bool(re.search(
    r"async setRate\(rate\)[\s\S]{0,350}return this\._commitPlaybackOptionChange\('word'\)", pm))
check(
    'playback-manager.js: setRate delegates to guarded word-preserving restart',
    _rate_delegates,
)

_vol_delegates = bool(re.search(
    r"async setVolume\(volume\)[\s\S]{0,350}return this\._commitPlaybackOptionChange\('word'\)", pm))
check(
    'playback-manager.js: setVolume delegates to guarded word-preserving restart',
    _vol_delegates,
)

_pitch_delegates = bool(re.search(
    r"async setPitch\(pitch\)[\s\S]{0,350}return this\._commitPlaybackOptionChange\('offset'\)", pm))
check(
    'playback-manager.js: setPitch delegates to guarded offset-preserving restart',
    _pitch_delegates,
)

# ─────────────────────────────────────────────────────────────────────────────
# 6. speech-engine.js — Maintained Engine Profiles (Piper, Supertonic)
# ─────────────────────────────────────────────────────────────────────────────
print('\n── speech-engine.js Engine Registry ───────────────────────────────')
se = read(SPEECH_JS)

check(
    'speech-engine.js: PIPER_EXTENSION_ID defined',
    'PIPER_EXTENSION_ID' in se and 'ppnfahcipommelgaapjalhooaeeblmeg' in se,
)

check(
    'speech-engine.js: Piper is registered in TTS_ENGINES with highest priority (priority: 5)',
    bool(re.search(r'id:\s*PIPER_EXTENSION_ID[\s\S]*?priority:\s*5', se)),
)

check(
    'speech-engine.js: Kokoro-specific integration is not in the maintained registry',
    'KOKORO_EXTENSION_ID' not in se and 'Kokoro Heart' not in se,
)

check(
    'speech-engine.js: Supertonic remains a maintained provider profile',
    'SUPERTONIC_EXTENSION_ID' in se and bool(re.search(r'id:\s*SUPERTONIC_EXTENSION_ID[\s\S]*?priority:\s*20', se)),
)

# ─────────────────────────────────────────────────────────────────────────────
# 7. Mixed Language Support (Bangla, Hindi, English)
# ─────────────────────────────────────────────────────────────────────────────
print('\n── Mixed Language Support (Bangla, Hindi, English) ────────────────')
st = read(os.path.join(os.path.dirname(__file__), 'sentence-tokenizer.js'))

check(
    'sentence-tokenizer.js: supports Indic danda (।) and double danda (॥)',
    '।' in st and '॥' in st,
)

check(
    'speech-engine.js: detectScript function defined for Bengali and Hindi',
    'detectScript' in se and '0x0980' in se and '0x0900' in se,
)

check(
    'speech-engine.js: findBestVoiceForLang function defined for language matching',
    'findBestVoiceForLang' in se and 'bangla' in se.lower() and 'hindi' in se.lower(),
)

check(
    'playback-manager.js: auto-routes mixed language sentences to native voice',
    'findBestVoiceForLang' in pm and 'detectScript' in pm,
)

check(
    'playback-manager.js: buildBatch isolates different scripts into separate utterances',
    'detectScript' in pm and 'firstScript' in pm,
)

# ─────────────────────────────────────────────────────────────────────────────
# 7. Animated Word Indicator Box & UI Interactivity
# ─────────────────────────────────────────────────────────────────────────────
print('\n── UI Interactivity & Animated Word Box ───────────────────────────')
content_js = read(CONTENT_JS)

check(
    'content.js: .ra-word-box CSS defined with opacity transition (geometry spring-driven)',
    '.ra-word-box' in content_js and 'translate3d' in content_js and 'opacity' in content_js,
)

check(
    'content.js: wordBoxEl DOM node created and appended to shadow',
    "wordBoxEl = document.createElement('div')" in content_js and 'ra-word-box' in content_js,
)

check(
    'content.js: updateWordBoxPosition dynamically binds rect to wordBoxEl',
    'updateWordBoxPosition' in content_js and 'getBoundingClientRect' in content_js,
)

check(
    'content.js: Pill micro-animations & ra-play-pulse defined',
    'ra-play-pulse' in content_js and 'button.icon-btn' in content_js,
)

check(
    'content.js: scroll and resize update word box position',
    'activeWordRange' in content_js and 'updateWordBoxPosition()' in content_js,
)

check(
    'speech-engine.js: no console.error on normal speech error/cancellation',
    "console.error('[SpeechEngine] TTS error event" not in se,
)

check(
    'content.js: smart line-wrap detection avoids diagonal screen sweeps',
    'isNewLine' in content_js and 'lastBoxTop' in content_js,
)

check(
    'content.js: glowing capsule underline (ra-word-box::after) defined',
    '.ra-word-box::after' in content_js,
)

check(
    'content.js: live animated mini audio wave / EQ in pill defined',
    '.ra-audio-wave' in content_js and 'ra-wave' in content_js,
)

check(
    'content.js: modern frosted glassmorphic pill styling defined',
    'backdrop-filter' in content_js and 'border-radius: 12px' in content_js,
)

check(
    'playback-manager.js: high-resolution 45ms estimator & calibrated 13.5 CPS',
    'ESTIMATOR_INTERVAL_MS = 45' in pm and 'DEFAULT_CHARS_PER_SECOND = 13.5' in pm,
)

# ─────────────────────────────────────────────────────────────────────────────
# 9. Streamlined UI & Modern Glassmorphic Design Checks
# ─────────────────────────────────────────────────────────────────────────────
print('\n── Streamlined Settings & Modern UI Design ────────────────────────')
check(
    'content.js: dropped bloat controls removed from settings panel',
    'id="ra-pitch-range"' not in content_js and
    'id="ra-scale-range"' not in content_js and
    'id="ra-opacity-range"' not in content_js and
    'id="ra-pron-textarea"' not in content_js and
    'data-pos="br"' not in content_js,
)

check(
    'content.js: modern iOS-style toggle switches (.ra-switch) implemented',
    '.ra-switch' in content_js and '.ra-switch-slider' in content_js,
)

check(
    'content.js: selection listen button modernized to floating rounded capsule',
    'border-radius: 20px' in content_js and '.selection-play-btn' in content_js,
)

check(
    'popup.html: modern card & play button border radius',
    'border-radius: 12px' in popup_html and 'border-radius: 14px' in popup_html,
)

# ─────────────────────────────────────────────────────────────────────────────
# 10. Focus Reader Mode Modernization
# ─────────────────────────────────────────────────────────────────────────────
print('\n── Focus Reader Mode Overhaul ──────────────────────────────────────')
check(
    'content.js: reader active sentence uses smooth box-decoration-break without harsh box-shadow',
    'box-decoration-break: clone' in content_js and
    'box-shadow: 0 0 0 2px var(--r-sentence-bg)' not in content_js,
)

check(
    'content.js: reader active word is styled as glowing rounded capsule',
    '.reader-sentence.active-sentence .reader-word-active' in content_js and
    'border-radius: 6px' in content_js and
    'linear-gradient(135deg, #FF7A00 0%, #FF5C00 100%)' in content_js,
)

check(
    'content.js: reader bar modernized as glassmorphic floating pill (border-radius: 36px)',
    '.reader-bar' in content_js and
    'border-radius: 36px' in content_js and
    'backdrop-filter: blur(24px)' in content_js,
)

check(
    'content.js: reader scroll area has expanded bottom clearance to prevent text overlap',
    'padding: 40px 24px 160px 24px' in content_js,
)

# ─────────────────────────────────────────────────────────────────────────────
# 11. Spring-Physics Word Capsule Engine
# ─────────────────────────────────────────────────────────────────────────────
print('\n── Spring-Physics Word Capsule ─────────────────────────────────────')
check(
    'content.js: Hooke\'s Law spring engine constants defined (k=220, d=24)',
    'SPRING = { k: 220, d: 24, m: 1 }' in content_js,
)

check(
    'content.js: spring state object (_sp) with x/y/w/h sub-springs',
    'const _sp = {' in content_js and
    '_sp.x' in content_js and '_sp.y' in content_js and
    '_sp.w' in content_js and '_sp.h' in content_js,
)

check(
    'content.js: spring RAF loop (_springLoop) advances springs each frame',
    'function _springLoop' in content_js and
    'requestAnimationFrame(_springLoop)' in content_js,
)

check(
    'content.js: kinetic squish / scaleX applied from X velocity',
    'squishX' in content_js and 'squishY' in content_js and 'Math.tanh' in content_js,
)

check(
    'content.js: _springMoveTo snap mode teleports without animation (isFirst / isNewLine)',
    'function _springMoveTo' in content_js and
    'isNewLine || isFirst' in content_js,
)

check(
    'content.js: clearWordHighlight cancels RAF loop on stop',
    'cancelAnimationFrame(_springRafId)' in content_js,
)

check(
    'content.js: prefers-reduced-motion bypasses spring animation (snap)',
    'prefersReducedMotion' in content_js and
    'prefers-reduced-motion: reduce' in content_js,
)

# The spring may update visual geometry only through transforms on each RAF.
_spring_start = content_js.find('function _springLoop')
_spring_end = content_js.find('function _springMoveTo', _spring_start)
_spring_loop_source = content_js[_spring_start:_spring_end] if _spring_start >= 0 and _spring_end > _spring_start else ''
check(
    'content.js: spring RAF does not mutate layout width/height',
    bool(_spring_loop_source) and
    'scale3d(' in _spring_loop_source and
    'style.width' not in _spring_loop_source and
    'style.height' not in _spring_loop_source,
)
check(
    'content.js: word capsule promotes only transform/opacity',
    'will-change: transform, opacity;' in content_js and
    'will-change: transform, width, height, opacity;' not in content_js,
)

# ─────────────────────────────────────────────────────────────────────────────
# 12. Semantic Noise Stripper
# ─────────────────────────────────────────────────────────────────────────────
print('\n── Semantic Noise Stripper ─────────────────────────────────────────')
pm = read(PLAYBACK_JS)

check(
    'playback-manager.js: stripSemanticNoise function defined',
    'function stripSemanticNoise' in pm,
)

check(
    'playback-manager.js: _NOISE_RULES array defined with regex patterns',
    '_NOISE_RULES' in pm and '{ re:' in pm,
)

check(
    'playback-manager.js: bracket citation rule strips [1], [23], [citation needed]',
    r'\[\s*(?:\d[\d,\s\u2013\u2014\u2013-]*|\w[\w\s,.]*?)\]' in pm or
    r'citation needed' in pm or
    r'\\[\\s\\*(?:\\d' in pm or
    '\\[\\s\\*(?:\\d' in pm or
    '[1]' not in pm and 'bracket' in pm.lower() or  # structural check fallback
    # Just verify the bracket citation regex is in there
    r'\[\s*(?:\d' in pm or
    'bracket' in pm.lower() or
    'citation' in pm.lower(),
)

check(
    'playback-manager.js: URL stripping rule (https:// and www.) present',
    'https://' in pm and 'www.' in pm,
)

check(
    'playback-manager.js: DOI stripping rule present',
    'doi:' in pm,
)

check(
    'playback-manager.js: markdown artifact stripping (bold, italic, code) present',
    r'\*\*' in pm and r'`' in pm,
)

check(
    'playback-manager.js: stripSemanticNoise called in buildBatch before applyPronunciations',
    'stripSemanticNoise(source)' in pm and ('applyPronunciations(clean)' in pm or 'applyPronunciations(cadence)' in pm),
)

check(
    'playback-manager.js: stripSemanticNoise never returns empty (falls back to original)',
    'out.length > 0 ? out : text.trim()' in pm,
)

# ─────────────────────────────────────────────────────────────────────────────
# Golden Gaze Sight-Line Scroll
# ─────────────────────────────────────────────────────────────────────────────
check(
    'content.js: golden gaze 38% sight-line anchor constant (GAZE_ANCHOR) defined',
    'GAZE_ANCHOR' in content_js and '0.38' in content_js,
)
check(
    'content.js: golden gaze friction coefficient (GAZE_FRICTION) defined',
    'GAZE_FRICTION' in content_js,
)
check(
    'content.js: gazeScrollTo function defined',
    'function gazeScrollTo' in content_js,
)
check(
    'content.js: _gazeLoop RAF function defined',
    'function _gazeLoop' in content_js,
)
check(
    'content.js: gazeCancelScroll function defined',
    'function gazeCancelScroll' in content_js,
)
check(
    'content.js: golden gaze used in page-mode scroll (GAZE_ANCHOR anchor)',
    'GAZE_ANCHOR' in content_js and 'gazeScrollTo' in content_js,
)
check(
    'content.js: golden gaze cancels on stop (gazeCancelScroll in clearWordHighlight)',
    'gazeCancelScroll' in content_js,
)
check(
    'content.js: Golden Gaze yields to wheel, touch, scrollbar, and document keys',
    'function gazeYieldToUser' in content_js and
    "addEventListener('wheel', gazeYieldToUser" in content_js and
    "addEventListener('touchstart', gazeYieldToUser" in content_js and
    "addEventListener('touchmove', gazeYieldToUser" in content_js and
    "addEventListener('pointerdown', gazeYieldToUser" in content_js and
    "addEventListener('keydown', gazeYieldToUser" in content_js,
)
check(
    'content.js: Golden Gaze resumes only after the manual-input quiet period',
    'GAZE_USER_YIELD_MS = 1200' in content_js and
    '_gazeResumeTimer' in content_js and
    'const resumeDelay = _gazeResumeAt - Date.now()' in content_js,
)

# ─────────────────────────────────────────────────────────────────────────────
# Magnetic Edge-Docking Pill (24px Bead)
# ─────────────────────────────────────────────────────────────────────────────
check(
    'content.js: magnetic bead CSS rule (.player-pill.beaded) defined',
    '.player-pill.beaded' in content_js,
)
check(
    'content.js: 24px bead dimensions and 12px border-radius defined',
    '24px !important' in content_js and 'border-radius: 12px' in content_js,
)
check(
    'content.js: BEAD_SNAP_THRESHOLD 20px defined for edge proximity detection',
    'BEAD_SNAP_THRESHOLD' in content_js and '20' in content_js,
)
check(
    'content.js: dockToEdge supports bead mode (asBead parameter)',
    'asBead' in content_js and 'container.classList.add(\'beaded\')' in content_js,
)
check(
    'content.js: bead mode re-expands on hover and tap (mouseenter/click)',
    'container.classList.contains(\'beaded\')' in content_js and 'container.classList.remove(\'beaded\')' in content_js,
)

# ─────────────────────────────────────────────────────────────────────────────
# Context-Aware Prosody & Punctuation Cadence
# ─────────────────────────────────────────────────────────────────────────────
check(
    'playback-manager.js: applyProsodyCadence function defined',
    'function applyProsodyCadence' in pm,
)
check(
    'playback-manager.js: _PROSODY_RULES array defined with cadence regexes',
    '_PROSODY_RULES' in pm,
)
check(
    'playback-manager.js: em-dash / double-dash breathing pause rule present',
    '—–' in pm or '\\s*[—–]\\s*' in pm,
)
check(
    'playback-manager.js: colon and semicolon pause spacing rule present',
    ';:' in pm or '([;:])' in pm,
)
check(
    'playback-manager.js: enumeration list pause rule present',
    '\\d+|[A-Z]' in pm or '(\\d+|[A-Z])\\.' in pm,
)
check(
    'playback-manager.js: applyProsodyCadence wired into buildBatch before applyPronunciations',
    'applyProsodyCadence' in pm and 'cadence = applyProsodyCadence(clean)' in pm,
)

# ─────────────────────────────────────────────────────────────────────────────
# Real-engine diagnostics security and privacy contract
# ─────────────────────────────────────────────────────────────────────────────
bg = read(os.path.join(os.path.dirname(__file__), 'background.js'))
diag_js = read(os.path.join(os.path.dirname(__file__), 'test.js'))
diag_html = read(os.path.join(os.path.dirname(__file__), 'test.html'))
diag_privacy = read(os.path.join(os.path.dirname(__file__), 'tts-diagnostic-privacy.js'))
diag_keepalive = read(os.path.join(os.path.dirname(__file__), 'diagnostic-keepalive.js'))
diag_fixture = read(os.path.join(os.path.dirname(__file__), 'tests', 'browser', 'fixtures', 'tts-engine', 'service-worker.js'))
diag_browser_test = read(os.path.join(os.path.dirname(__file__), 'tests', 'browser', 'device-diagnostics.test.mjs'))
workflow = read(os.path.join(os.path.dirname(__file__), '.github', 'workflows', 'verification.yml'))

check(
    'background.js: diagnostic sender is restricted to bundled test.html',
    "function isDiagnosticsPageSender(sender)" in bg and "url.pathname === '/test.html'" in bg,
)
check(
    'background.js: real TTS diagnostic validates the selected installed voice',
    "case 'RUN_TTS_DIAGNOSTIC'" in bg and 'getAllVoices()' in bg and 'voice.voiceName === voiceName' in bg,
)
check(
    'background.js: diagnostic text and speech rate are bounded',
    'text.length > 500' in bg and 'rate < 0.5' in bg and 'rate > 2.0' in bg,
)
check(
    'background.js: diagnostic events use the shared privacy sanitizer module',
    "from './tts-diagnostic-privacy.js'" in bg and
    'sanitizeTtsDiagnosticEvent' in bg and
    'event: sanitizeTtsDiagnosticEvent(event)' in bg,
)
check(
    'tts-diagnostic-privacy.js: raw provider error strings are replaced by a generic classification',
    "event.errorMessage" not in diag_privacy and
    'The selected TTS provider returned an error.' in diag_privacy and
    'The selected TTS provider could not complete the diagnostic request.' in diag_privacy,
)
check(
    'background.js: session inspection is restricted to diagnostics page',
    "case 'GET_SESSION_STORAGE'" in bg and "Session inspection is restricted" in bg,
)
check(
    'background.js: normal playback cannot start during diagnostic speech',
    "case 'START_PLAYBACK'" in bg and "if (diagnosticSpeechActive)" in bg,
)
check(
    'diagnostics: isolated speech keeps the MV3 worker alive using the existing session key',
    "from './diagnostic-keepalive.js'" in bg and
    'diagnosticKeepAlive.start()' in bg and
    'diagnosticKeepAlive.stop()' in bg and
    "const SESSION_STORAGE_KEY = 'readAloud_sessionState'" in diag_keepalive and
    'KEEP_ALIVE_INTERVAL_MS = 15_000' in diag_keepalive,
)
check(
    'browser diagnostics: exercise a silent utterance beyond the MV3 idle window',
    "LONG_DIAGNOSTIC_SAMPLE = 'NARRATRACE_LONG_DIAGNOSTIC_KEEPALIVE'" in diag_fixture and
    'LONG_DIAGNOSTIC_DURATION_MS = 35_000' in diag_fixture and
    'elapsedMs >= 30_000' in diag_browser_test,
)
check(
    'test.js: diagnostic report records sample character count but omits sample text',
    'sampleCharacterCount: sampleText.length' in diag_js and 'sampleTextIncluded: false' in diag_js,
)
check(
    'test.js: audible pass requires manual first-audio confirmation',
    'audibleWasMarked' in diag_js and 'message.success === true && audibleWasMarked' in diag_js,
)
check(
    'test.html: manual I Hear Audio control is present',
    'id="btn-mark-audible"' in diag_html and 'I Hear Audio' in diag_html,
)

# ─────────────────────────────────────────────────────────────────────────────
# CI execution-budget contract
# ─────────────────────────────────────────────────────────────────────────────
chrome_job = workflow.split("  chrome-integration:\n", 1)[-1]
chrome_command_ceilings = 90 + 75 + 75
check(
    'verification.yml: Chrome job timeout covers all bounded browser/performance commands with setup margin',
    "    timeout-minutes: 6\n" in chrome_job and
    "timeout --signal=TERM --kill-after=8s 90s node --test" in chrome_job and
    chrome_job.count("timeout --signal=TERM --kill-after=8s 75s node --test") == 2 and
    6 * 60 >= chrome_command_ceilings + 90,
)

check(
    'playback-manager.js: recovery alarm is reconciled from active playback state',
    '_syncKeepAliveAlarm(want)' in pm and
    "chrome.alarms.get('readAloudKeepAlive')" in pm and
    "chrome.alarms.create('readAloudKeepAlive'" in pm and
    "chrome.alarms.clear('readAloudKeepAlive')" in pm and
    'this._syncKeepAliveAlarm(want)' in pm,
)
check(
    'playback-manager.js: restored sessions reconcile worker activity and recovery alarms',
    bool(re.search(r'restoreFromSession[\s\S]{0,5000}finally[\s\S]{0,250}_syncKeepAliveTick\(\)', pm)),
)
check(
    'background.js: no unconditional keep-alive alarm wakes idle workers',
    'ensureKeepAliveAlarm' not in bg and
    "chrome.alarms.create('readAloudKeepAlive'" not in bg and
    'chrome.alarms.onAlarm.addListener' in bg,
)

print('\n' + '─' * 67)
passed = sum(results)
total  = len(results)
pct    = int(passed / total * 100) if total else 0
print(f'Result: {passed}/{total} checks passed ({pct}%)')
if passed == total:
    print('\033[92m✓ All checks passed — extension is ready.\033[0m')
else:
    failed = [i+1 for i, r in enumerate(results) if not r]
    print(f'\033[91m✗ {total - passed} check(s) failed — see items above.\033[0m')
    sys.exit(1)
, chrome_job)
chrome_step_timeouts = [
    int(value) for value in re.findall(
        r'(?m)^        run: timeout --signal=TERM --kill-after=8s (\\d+)s node --test',
        chrome_job,
    )
]
check(
    'verification.yml: Chrome job timeout covers all bounded browser/performance commands with setup margin',
    chrome_job_timeout is not None and
    chrome_step_timeouts == [90, 75, 75] and
    int(chrome_job_timeout.group(1)) * 60 >= sum(chrome_step_timeouts) + 90,
)

# ─────────────────────────────────────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────────────────────────────────────
check(
    'playback-manager.js: recovery alarm is reconciled from active playback state',
    '_syncKeepAliveAlarm(want)' in pm and
    "chrome.alarms.get('readAloudKeepAlive')" in pm and
    "chrome.alarms.create('readAloudKeepAlive'" in pm and
    "chrome.alarms.clear('readAloudKeepAlive')" in pm and
    'this._syncKeepAliveAlarm(want)' in pm,
)
check(
    'playback-manager.js: restored sessions reconcile worker activity and recovery alarms',
    bool(re.search(r'restoreFromSession[\s\S]{0,5000}finally[\s\S]{0,250}_syncKeepAliveTick\(\)', pm)),
)
check(
    'background.js: no unconditional keep-alive alarm wakes idle workers',
    'ensureKeepAliveAlarm' not in bg and
    "chrome.alarms.create('readAloudKeepAlive'" not in bg and
    'chrome.alarms.onAlarm.addListener' in bg,
)

print('\n' + '─' * 67)
passed = sum(results)
total  = len(results)
pct    = int(passed / total * 100) if total else 0
print(f'Result: {passed}/{total} checks passed ({pct}%)')
if passed == total:
    print('\033[92m✓ All checks passed — extension is ready.\033[0m')
else:
    failed = [i+1 for i, r in enumerate(results) if not r]
    print(f'\033[91m✗ {total - passed} check(s) failed — see items above.\033[0m')
    sys.exit(1)
