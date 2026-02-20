# testing_special_terms

Test harness for the two **low-hanging fruit** improvements to pharmaceutical term handling:

| # | Strategy | File | Azure needed? |
|---|----------|------|---------------|
| 1 | **Phrase List** — boost STT recognition of pharma terms via `PhraseListGrammar` | `test_phrase_list.py` | ✅ Yes |
| 2 | **Post-Processing Glossary** — find-and-replace wrong translations before they reach the browser | `test_post_processing.py` | Unit tests: ❌ &nbsp; Live test: ✅ |

---

## Directory contents

```
testing_special_terms/
├── README.md                  ← you are here
├── pharma_glossary.yaml       ← shared glossary (term rules + phrase-list entries)
├── glossary.py                ← reusable glossary service (loads YAML, applies replacements)
├── test_phrase_list.py        ← A/B test: recognition with vs without phrase list
└── test_post_processing.py    ← unit tests + optional live test for glossary corrections
```

---

## Quick start

### 1. Install dependencies

```bash
cd backend
pip install -r requirements.txt   # includes azure-cognitiveservices-speech, pyyaml, etc.
pip install pyyaml                 # if not already installed
```

### 2. Run post-processing unit tests (no Azure needed)

```bash
cd testing_special_terms
python test_post_processing.py
```

This runs 10 unit-test cases that verify glossary term replacement locally — no credentials required.

### 3. Run phrase-list A/B test (requires Azure)

```bash
# Make sure you're authenticated
azd auth login

# With a WAV file (16 kHz, 16-bit PCM mono)
python test_phrase_list.py --wav ../samples/pharma_lecture.wav

# Or use your microphone (speaks for ~30 s, then stop)
python test_phrase_list.py
```

The script sends the same audio through Azure `TranslationRecognizer` twice:
- **Run A** — baseline (no phrase hints)
- **Run B** — with `PhraseListGrammar` loaded from `pharma_glossary.yaml`

Then prints a segment-by-segment comparison showing where the phrase list improved (or changed) recognition.

### 4. Run live post-processing test (requires Azure)

```bash
python test_post_processing.py --live --wav ../samples/pharma_lecture.wav
```

This runs Azure Translation and then applies glossary corrections, showing **before / after** for each segment.

---

## How the glossary works

`pharma_glossary.yaml` has two sections:

1. **`de:`** — replacement rules for German translations
   - `source`: the incorrect / generic term the MT model might output
   - `target`: the corrected pharmaceutical term
   - Matching is **case-insensitive**; single words use word-boundary matching

2. **`phrase_list_en:`** — English terms fed into `PhraseListGrammar`
   - These bias the STT decoder toward recognising pharma terms correctly
   - Up to 500 entries supported (we currently use ~40)

### Adding new terms

Edit `pharma_glossary.yaml`:

```yaml
de:
  # Add new translation corrections here
  - source: "falscher term"
    target: "Korrekter Term"

phrase_list_en:
  # Add new STT hints here
  - "New Pharmaceutical Term"
```

---

## How to record a test WAV

1. Open [Azure TTS demo](https://speech.microsoft.com/portal) or Audacity
2. Record / synthesise a pharma lecture snippet in English
3. Export as **WAV, 16 kHz, 16-bit PCM, mono**
4. Save to `../samples/pharma_lecture.wav` (or any path you pass via `--wav`)

---

## Integration into the main app

Once validated, both strategies can be integrated into the backend:

- **Phrase List**: Add `PhraseListGrammar` loading in `backend/app/services/translator.py` → `TranslationSession.start()`
- **Glossary**: Import `glossary.py` in `backend/app/api/routes/translation.py` and call `glossary.apply()` on `translated_text` before sending the WebSocket message
