# LiveT v2 — FAQ: Pharmaceutical Terminology & Data Handling

Prepared for customer demo discussions. Covers customisation of pharmaceutical terms, model capabilities, and data residency.

---

## Q1: "How do we make sure this supports specific pharmaceutical terms?"

The Azure Speech SDK already handles common medical/pharmaceutical terms well out of the box. For proprietary or rare terms, there are **two tiers of customisation** — one instant and lightweight, the other a deeper fine-tuning path.

Our pipeline has **three stages** where terminology matters:

| Stage | What could go wrong | Customisation available |
|---|---|---|
| **1. Speech Recognition (STT)** | Lecturer says "Acetylsalicylsäure" but the model hears "acid cell Sally sure" | Phrase List, Custom Speech Model |
| **2. Translation** | STT is correct, but translation mangles the term (e.g., translates literally instead of keeping the standard pharmaceutical name) | Custom Translation (via Translator Custom Model / category ID) |
| **3. TTS Synthesis** | Translation is correct, but the voice mispronounces the German pharmaceutical term | Custom Lexicon (pronunciation rules in XML) |

**Important nuance**: Most pharmaceutical terms (drug names like Amoxicillin, Ibuprofen, Metformin) are **international** — they're spelled nearly identically across languages. The Speech SDK's base model handles these well because they appear in its training data. The risk is with **proprietary compound names, internal product codes, or rare formulations** that don't appear in public datasets.

---

## Q2: "How do we add these terms?"

There are **three mechanisms**, from lightest to heaviest:

### Option A: Phrase List (Recommended starting point)

- **What**: A list of up to 500 words/phrases passed to the recogniser at session start. No training required.
- **How it works**: Boosts the probability of those terms being recognised correctly. It's **just-in-time** — applied per session, no model retraining.
- **Effort**: Minimal — a few lines of Python code added to `translator.py` right after creating the `TranslationRecognizer`:

```python
# This is all it takes — no model training, no deployment
phrase_list = speechsdk.PhraseListGrammar.from_recognizer(self._recognizer)
phrase_list.addPhrase("Acetylsalicylsäure")
phrase_list.addPhrase("Pharmakokinetik")
phrase_list.addPhrase("Amoxicillin")
# ... up to 500 phrases
```

- **Limit**: Max 500 phrases. If more are needed, escalate to Custom Speech.
- **Supported**: Works with `TranslationRecognizer` (confirmed in the Python SDK docs for SDK v1.47.0).

### Option B: Custom Speech Model (for large vocabulary or audio-specific tuning)

- **What**: Train a custom STT model on top of Microsoft's base model using domain-specific text data (and optionally audio + transcripts).
- **How**: Upload plain text files with pharmaceutical sentences, pronunciation data for terms with unusual pronunciation, or audio recordings with human-labelled transcripts.
- **Where**: Via [Speech Studio](https://speech.microsoft.com) or the Microsoft Foundry portal.
- **Integration**: After training and deploying, set `config.endpoint_id = "<your-custom-endpoint-id>"` on the `SpeechTranslationConfig`. The Python SDK's `SpeechTranslationConfig` has an `endpoint_id` property specifically for this.
- **Training data examples**: Provide sentences like:
  - "Die empfohlene Dosis von Amoxicillin beträgt 500mg dreimal täglich"
  - "Pharmakokinetische Studien zeigen eine Bioverfügbarkeit von 95%"
- **Effort**: Medium — requires data preparation, training (can take hours), deployment, and periodic retraining as base models expire (lifecycle is ~2 years per custom model).

### Option C: Custom Lexicon for TTS pronunciation

- **What**: An XML file that tells the TTS voice exactly how to pronounce specific terms using IPA phonetic notation.
- **When**: If the TTS voice mispronounces a pharmaceutical term in the target language.
- **How**: Create a PLS (Pronunciation Lexicon Specification) XML file, host it publicly (e.g., Azure Blob Storage), and reference it in SSML when calling speech synthesis.
- **Supported for our voice**: Yes — works with standard Azure neural voices including `de-DE-Seraphina:DragonHDLatestNeural`.

### Recommendation

Start with **Phrase Lists** — zero training, instant results. If testing reveals that more terms need coverage or there are accent-specific issues, escalate to a **Custom Speech model**. For any TTS pronunciation issues, add a **Custom Lexicon**.

---

## Q3: "Is the model customisable?"

**Yes, at every stage of the pipeline.**

| Pipeline stage | Base model | Customisable? | Method |
|---|---|---|---|
| **Speech Recognition** | Microsoft Universal Language Model | Yes | Phrase List (lightweight) or Custom Speech Model (deep) |
| **Translation** | Microsoft Neural Translation | Partially | `set_custom_model_category_id()` on `SpeechTranslationConfig` — points to a custom translation category |
| **TTS Synthesis** | Neural Voice (Seraphina DragonHD) | Yes | Custom Lexicon (pronunciation), SSML phoneme hints, or a fully Custom Neural Voice |

Key details:

- **Custom Speech models** can be trained with **plain text** (domain sentences), **structured text** (patterns), **pronunciation data** (phonetic mappings), or **audio + human-labelled transcripts**. For pharmaceutical terms, plain text is usually enough.
- The `SpeechTranslationConfig` class explicitly exposes `set_custom_model_category_id()` and `endpoint_id` — Microsoft designed this for exactly this use case.
- Custom models are **versioned and have a lifecycle** — they expire ~2 years after creation. Periodic retraining is needed when Microsoft releases new base models.

---

## Q4: "Where is the model deployed? How does Microsoft handle the data?"

This is the critical compliance question. Answers sourced directly from Microsoft's official documentation.

### Data Residency

> **"Azure Speech doesn't store or process your data outside the region of your Azure Speech resource. The data is stored or processed only in the region where the resource is created."**
> — [Microsoft docs: Supported regions for Azure Speech](https://learn.microsoft.com/azure/ai-services/speech-service/regions)

### Our Setup

| Aspect | Answer |
|---|---|
| **Resource location** | `swedencentral` (Europe) |
| **Where audio is processed** | Sweden Central Azure data centre — audio sent to the Speech SDK endpoint is processed **in-region** and not moved elsewhere |
| **Data at rest** | If audio logging is enabled or Custom Speech models are trained, that data is stored **only in swedencentral** |
| **Data in transit** | Audio flows: Browser → our backend (wherever hosted) → Azure Speech endpoint in swedencentral. All over TLS |
| **Does Microsoft store the audio?** | **No** — by default, audio is processed in real-time and **not retained**. Microsoft does not store customer audio data unless audio logging is explicitly enabled via `enable_audio_logging()` |
| **Does Microsoft use the data for training?** | **No** — customer data is not used to improve Microsoft's base models |
| **EU Data Boundary** | Sweden Central is within the EU Data Boundary. For EU/EFTA customers, Microsoft ensures customer data stays within EU/EFTA boundaries |
| **Compliance** | Azure AI Services is covered by SOC 1/2/3, ISO 27001, HIPAA BAA, GDPR, and more |

### Custom Speech Training Regions

**swedencentral does NOT have dedicated hardware for Custom Speech training.** If a Custom Speech model needs to be trained, it would be done in a nearby European region that supports it (e.g., `westeurope`, `northeurope`, `francecentral`, `uksouth`). After training, the model can be **copied to swedencentral** using the `Models_CopyTo` REST API. All data stays in Europe.

### What to Say at the Demo

> "Our Azure AI Services resource is deployed in Sweden Central. All audio processing — speech recognition, translation, and synthesis — happens entirely within that Azure data centre. Microsoft does not retain or store any audio after processing, and customer data is never used to train Microsoft's models. Sweden is within the EU Data Boundary, so all data stays in the EU. If we need to train custom models with your specific terminology, that training also happens in European data centres."

---

## Quick Reference — Demo Cheat Sheet

| Question | Quick Answer |
|---|---|
| "Does it support our terms?" | Yes — base model handles common pharma terms. For proprietary terms, we add a Phrase List (instant, up to 500 terms). |
| "How do we add terms?" | Phrase List = a text file of terms, applied per session, zero training. For 500+ terms or accent issues, we train a Custom Speech model via Speech Studio. |
| "Is it customisable?" | Yes — recognition (Phrase List / Custom Speech), translation (custom category ID), and TTS pronunciation (Custom Lexicon) are all customisable. |
| "Where's the data?" | Sweden Central. Audio is processed in-region, not stored, not used for training. EU Data Boundary compliant. |
| "What about GDPR?" | Covered. No data leaves the EU. No retention by default. SOC/ISO/HIPAA certified. |

---

## Sources

- [Improve recognition accuracy with phrase list](https://learn.microsoft.com/azure/ai-services/speech-service/improve-accuracy-phrase-list)
- [What is Custom Speech?](https://learn.microsoft.com/azure/ai-services/speech-service/custom-speech-overview)
- [Supported regions for Azure Speech](https://learn.microsoft.com/azure/ai-services/speech-service/regions)
- [Custom Lexicon for TTS](https://learn.microsoft.com/azure/ai-services/speech-service/speech-synthesis-markup-pronunciation#custom-lexicon)
- [SpeechTranslationConfig Python API](https://learn.microsoft.com/python/api/azure-cognitiveservices-speech/azure.cognitiveservices.speech.translation.speechtranslationconfig?view=azure-python)
- [Data and Privacy for Speech to text](https://learn.microsoft.com/azure/ai-foundry/responsible-ai/speech-service/speech-to-text/data-privacy-security)
