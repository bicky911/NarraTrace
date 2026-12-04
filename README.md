# NarraTrace

NarraTrace is a Chrome extension that reads webpage text aloud and highlights the word being spoken. It also has a Focus Reader view and a floating playback control.

It was renamed from **Read Aloud** in version 1.4.0. The internal storage identifiers were kept so existing settings could carry over.

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Manifest: V3](https://img.shields.io/badge/Manifest-V3-orange.svg)

## Features

- Follow along with a word highlight while the page is read aloud.
- Use Focus Reader to read in a less cluttered view.
- Choose native Chrome voices or use the available Piper, Supertonic, and Kokoro integrations.
- Route Bangla, Hindi, and Latin-script text to a matching voice.
- Use the floating player to control playback and position it near the edge of the screen.

## Install for local testing

1. Clone this repository:

   ```sh
   git clone https://github.com/bicky911/NarraTrace.git
   ```
2. In Chrome, open `chrome://extensions` and turn on **Developer mode**.
3. Choose **Load unpacked** and select the cloned folder.

## Run the checks

```sh
python test-harness.py
```

## Project notes

NarraTrace is a Manifest V3 extension written in plain JavaScript. The project does not use a bundler or npm dependencies. The extension UI is isolated from page styles with Shadow DOM.