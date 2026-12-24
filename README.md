# Slopper

A fully local, ethically sourced AI that you train yourself, from random weights, to produce dreamlike text and images in the style of 2022–2023 "AI slop": the uncanny, over-saturated, half-coherent output of early generative models, recreated on purpose as an aesthetic.

Every generated asset carries metadata that links it back to the model checkpoint and to the exact data manifest that produced it.

> **This repository ships no data and no weights.** It contains an untrained, runnable AI and the tools to build your own corpus. What you train it on is your choice and your responsibility (see [Responsibility](#responsibility)).

---

## Principles

Slopper rests on three constraints that are not negotiable.

### 1. Self-trained
Every weight starts from random initialization. Slopper uses no external checkpoint, weight file or tokenizer, and no hidden pre-trained network. That excludes pretrained `torchvision` weights, LPIPS, CLIP, FID, external captioners, background removers, pretrained upscalers and pretrained tokenizers. The tokenizer, the image codec, the models and the captioner are all trained from your own data.

### 2. Ethical data
- **Allowed licenses:** Public Domain, CC0, CC BY and CC BY-SA, plus data you generate yourself. The manifest schema enforces this list: a file with any other license cannot be registered.
- **Public domain means public domain in the EU.** Every listed person, including translators and editors, must have died more than 70 years ago. A text that is free in the US but still protected in the EU is excluded.
- **Every file is traceable.** It has a row in a SQLite manifest with its source, source URL, author, license, license URL, retrieval date and SHA-256 hash. Cleaned files are recorded as *derived* files that point back to their source row. Each checkpoint records the hash of the manifest it was trained on.
- **Exclusion is recorded.** A file that fails a check is not deleted from the manifest: it gets an `excluded_reason`, so it is always clear what was left out and why.
- **When in doubt, exclude.** The cleaning step screens every text for grey zones and excludes, among others:
  - texts marked as copyrighted and published with permission;
  - non-commercial-only editions;
  - modern copyright notices (e.g. a recent foreword inside an old book);
  - "reprinted by permission" notices;
  - anthologies whose individual contributors cannot be verified;
  - editions superseded by a better copy already in the corpus.

**Known limitation:** automated screening cannot catch everything. For example, an anthology that shows none of the signals above may still contain a contributor whose work is protected in the EU. The checks are deliberately conservative and their rules are in the code for anyone to inspect and improve.

### 3. Local
Slopper uses no cloud, no remote APIs and no telemetry. Training and generation run on your machine; the generation tool listens only on `127.0.0.1`.

---

## Respecting sources

The archives that make projects like this possible are run by volunteers and funded by donations. Slopper treats them as **donors to thank, not resources to exploit**.

- **Official channels only.** Downloads use the method each source publishes for bulk access: dumps, weekly archives, rsync mirrors or official APIs. Slopper never scrapes websites.
- **Respect the policies.** If a source in their policies and robotx.txt explicitly reports that its content cannot be used, or has a limited use, for AI-Training this rule must be respected even if the content is public domain.
- **Polite pace.** Requests are sequential, with cooldowns and no parallel connections.
- **Local first.** Data already on disk is reused instead of downloaded again.
- **Visible credits.** Every source is credited, with a link to it and to its donation page, even where the license does not require it. The volunteers' production credits found in the texts are preserved in the manifest so they can be credited too.

If you use Slopper with a source, please consider supporting it.

| Source | Used for | Support |
|---|---|---|
| [Project Gutenberg](https://www.gutenberg.org/) | Public domain texts | [Donate](https://www.gutenberg.org/donate/) |
| [Wikisource (Italian)](https://it.wikisource.org/) | Public domain texts, transcriptions under CC BY-SA 4.0 | [Donate to Wikimedia](https://donate.wikimedia.org/) |
| [Wikidata](https://www.wikidata.org/) | Death years of authors, translators and editors, to verify the public domain term (CC0) | [Donate to Wikimedia](https://donate.wikimedia.org/) |

More sources (for images, among others) will be added together with their own policy checks. A source whose terms reserve its content against AI training is not used, even when the underlying works are in the public domain.

---

## Architecture

```
sources ──▶ manifest (SQLite) ──▶ cleaning & screening ──▶ corpus
                                                            │
                         ┌──────────────────────────────────┼──────────────────────────┐
                         ▼                                  ▼                          ▼
               bilingual BPE tokenizer             VQ-VAE image codec          captions & tags
                   (sentencepiece)              256 px → 32×32 tokens
                         │                                  │
                         ▼                                  ▼
               "Poet": small GPT        ──weights──▶  "Painter": unified transformer
               text generation, GGUF             [tag][text][image tokens]
                         │                                  │
                         └──────────────┬───────────────────┘
                                        ▼
                     local generation tool (Gradio, 127.0.0.1)
                                        ▼
                     PNG + JSON metadata export
```

- **Tokenizer:** a bilingual (Italian and English) BPE vocabulary trained with `sentencepiece`, with language tags.
- **Poet:** a small decoder-only transformer (RMSNorm, RoPE, SwiGLU), from a few million to about a hundred million parameters, written from scratch. Its layout is compatible with llama.cpp, so it can be exported to GGUF.
- **Image codec:** a VQ-VAE trained with an L1 loss and its own discriminator (no perceptual losses from pretrained networks). It turns 256 px images into 32×32 discrete tokens.
- **Painter:** a transformer that reads tags, text and image tokens in one sequence. It can start from the Poet's weights, which are self-trained as well.
- **The slop knob:** classifier-free guidance scale. Small models plus guidance give the characteristic dreamlike, almost-right look. The guidance scale is exposed as a control.

Model sizes are chosen to train on a single consumer GPU (about 10 GB of VRAM) while keeping the machine usable.

---

## Asset export

The generation tool writes each image as a PNG plus a JSON sidecar. The sidecar holds the prompt, tags, seed, guidance scale, model checkpoint and manifest hash, so every asset can be traced back to the data that shaped it. Icons and UI elements are generated on a solid magenta background for chroma-key transparency.

### A possible use: game development

Slopper's creator is a game developer, and one of the reasons for starting the project was to bring this aesthetic into games. Game engines are therefore a natural place to use it, but they are **not part of Slopper's core**. Two optional integrations are in sight:
- pointing the export folder at a Unity project (for example `Assets/Generated/`), so assets arrive with their metadata;
- converting the Poet to GGUF and running it through a local LLM runtime inside the game, for text generated on the player's machine.

The `game/` folder is reserved for such experiments.

---

## Status

| Step | Description | State |
|---|---|---|
| 0 | Environment and offline training test | Done |
| 1 | Text pipeline: sources, license filtering, screening, cleaning, manifest | Done |
| 2 | Bilingual tokenizer | Done |
| 3 | Poet (small GPT), GGUF export | In progress |
| 4 | Image pipeline | Planned |
| 5–7 | Image codec, pre-tokenization, Painter | Planned |
| 8–9 | Optional judge and upscaler, both self-trained | Planned |
| 10 | Generation tool and asset export | Planned |

---

## Getting started

Requirements: Linux, Python 3.12, [uv](https://docs.astral.sh/uv/), an NVIDIA GPU with CUDA, and `rsync`.

```bash
git clone <this repository>
cd Slopper/ml
uv sync
```

### Where data lives
All data, manifests and checkpoints go in a single data directory, `artifacts/` inside the repository by default (it is git-ignored). To keep data elsewhere:

```bash
export SLOPPER_DATA_DIR=/path/to/your/slopper-data
```

The manifest stores paths relative to this directory, so you can move it without breaking the manifest.

### Identify yourself to sources
Some sources (Wikimedia, for example) require automated clients to send a User-Agent with a way to contact the operator. Set your own contact, such as an email address or a URL, before downloading:

```bash
export SLOPPER_CONTACT="https://example.org/your-contact-page"
```

### Building a text corpus from Project Gutenberg
1. **Download the official weekly archive** of plain-text books (about 11 GB). This is one of the bulk methods Project Gutenberg offers in its [robot access policy](https://www.gutenberg.org/policy/robot_access.html):
   ```bash
   mkdir -p "$SLOPPER_DATA_DIR/raw/gutenberg/archive"   # or artifacts/raw/gutenberg/archive
   cd "$SLOPPER_DATA_DIR/raw/gutenberg/archive"
   curl -L -C - -o txt-files.tar.zip https://www.gutenberg.org/cache/epub/feeds/txt-files.tar.zip
   ```
2. **(Optional) Write your own curation file** at `<data dir>/curation/gutenberg.toml`. Without it, every book in the catalog that is public domain in the EU, in the supported languages, is selected. A book is kept if it matches any of the rules:
   ```toml
   languages_taken_whole = []          # languages to take in full, e.g. ["it"]
   bookshelves = ["Category: Poetry"]  # Gutenberg bookshelves to include
   subject_patterns = ['Folklore']     # case-insensitive regular expressions on subjects
   ```
   Manual exclusions go in `<data dir>/curation/gutenberg_exclusions.toml`:
   ```toml
   [[exclusions]]
   id = 12345
   note = "why this book is excluded"
   ```
3. **Extract, screen and clean:**
   ```bash
   uv run python -m slopper.data.gutenberg        # select from the catalog and extract from the archive
   uv run python -m slopper.data.gutenberg_clean  # screen for grey zones, strip boilerplate, normalize
   uv run python -m slopper.data.manifest         # row counts and manifest hash
   ```
   - Books missing from the weekly archive are fetched from an official rsync mirror in a single connection.
   - Each run resumes where it stopped and never duplicates rows.

### Building a text corpus from Italian Wikisource
Texts come from the official [Wikimedia dump](https://dumps.wikimedia.org/) of Italian Wikisource; author dates come from Wikidata. Set `SLOPPER_CONTACT` first (see above).

```bash
uv run python -m slopper.data.wikisource_download  # download the latest dump (one connection, SHA-1 verified)
uv run python -m slopper.data.wikisource_index     # index the dump into a local SQLite database
uv run python -m slopper.data.wikisource_authors   # ask Wikidata for author dates (a few batched queries, cached)
uv run python -m slopper.data.wikisource_extract   # rebuild each text from its scanned pages and check its rights
uv run python -m slopper.data.wikisource_clean     # convert wiki markup to plain text
```

- **Proofreading:** only texts proofread to at least 75% are kept.
- **Public domain term:** every person credited on a text (author, translator, editor) must have died at least 70 years ago. A person without a known death date is accepted only if born or active so long ago that this is certain.
- **Anonymous works:** they count from the year of publication.
- **Modern editions:** texts scanned from editions published within the protection term are excluded.
- **Attribution:** each cleaned text keeps its Wikisource title, link, license and a note of the changes made, as CC BY-SA requires.

### Credits for your corpus
```bash
uv run python -m slopper.data.credits
```
This writes `<data dir>/credits/`: a `CREDITS.md` summary with every source and its donation page, plus the full list of texts used (Markdown for reading, TSV for tools), with authors, links, licenses and the volunteers who produced each text. Keep it next to anything you build or share from your corpus.

### Training the tokenizer
```bash
uv run python -m slopper.tokenizer.sample   # balanced Italian/English sample, with a held-out test set
uv run python -m slopper.tokenizer.train    # train candidate vocabulary sizes and compare them
uv run python -m slopper.tokenizer.train --vocab 28000   # or train a single size
```
The tokenizer is a byte-fallback BPE trained from scratch with SentencePiece on your own corpus: no external vocabulary. Both languages get the same weight in the sample, so neither is split into smaller pieces than the other. Each model is saved with a JSON file holding its settings, its test results and the hash of the manifest it was trained from.

### The Poet family
The Poet comes in three sizes, all with the same architecture and all trained from scratch on your own corpus. Each one is a ready-made recipe: model shape plus matching training settings.

| Name | Parameters | Layers × width | Context | Purpose | Training time on an RTX 3080 |
|---|---|---|---|---|---|
| **Cyanide** | 4.4M | 4 × 128 | 256 tokens | Sanity checks, fast experiments | ~7 minutes |
| **Opium** | 18M | 10 × 288 | 512 tokens | Everyday experiments | ~70 minutes |
| **Absinthe** | ~120M | planned | ~1024 tokens | The final model | planned |

Choose one with `--preset cyanide` or `--preset opium`.

### Training the Poet
```bash
uv run python -m slopper.train.overfit --dashboard   # sanity check: the model must memorize one batch
uv run python -m slopper.train.pretokenize           # encode the whole corpus once into binary shards
uv run python -m slopper.train.pretrain --dashboard  # pretrain, with a live terminal dashboard
uv run python -m slopper.train.dashboard             # follow the latest run from another terminal
uv run python -m slopper.train.evolution             # how each probe sample evolved, step by step
```
- The trainer writes every measurement to `<data dir>/runs/<run>/events.jsonl`; the dashboard and the evolution view only read that file, so a run can be watched live or replayed later.
- Checkpoints go to `<data dir>/checkpoints/<run>/` and record the manifest and tokenizer hashes.
- The prompts used to probe the model during training can be set in `<data dir>/curation/probes.toml`:
  ```toml
  [[prompts]]
  lang = "en"
  text = "Once upon a time"

  [guess]
  lang = "en"
  text = "The"
  ```

### Talking with the Poet
```bash
uv run python -m slopper.talk.console --model opium --lang it
```
Write the start of a text and the poet continues it in a few variants; an empty line lets it start from nothing. Commands such as `/temp`, `/topk`, `/topp`, `/rep`, `/len`, `/n` and `/seed` change how it writes, `/model` switches poet, `/again` rolls new variants and `/save N` keeps one in `<data dir>/favorites/favorites.jsonl`. `/help` lists them all.

### Running the Poet outside Python
```bash
uv run python -m slopper.export.gguf_export   # latest checkpoint → <data dir>/gguf/<model>-step<N>.gguf
```
The GGUF file holds the weights, the architecture and the tokenizer vocabulary, and runs in [llama.cpp](https://github.com/ggml-org/llama.cpp) (built separately from its official source) and in the tools based on it. Start the prompt with a language tag, `<it>` or `<en>`:
```bash
llama-completion -m poet-5m-step12000.gguf -p "<en>Once upon a time" -n 80 --temp 0.8 -no-cnv
```

### Privacy defaults
```bash
export HF_HUB_DISABLE_TELEMETRY=1
export GRADIO_ANALYTICS_ENABLED=False
```

---

## Responsibility

Slopper ships **without any corpus and without any trained weights**, on purpose. Anyone can build their own dataset and train their own models.

- **You are solely responsible** for the data you collect, for checking that its licenses allow your use in your jurisdiction, for respecting each source's terms and access policies, and for what you train and generate.
- The screening tools in this repository help, but they are **not legal advice** and **not a guarantee**. They are conservative heuristics with known limitations (see [Principles](#2-ethical-data)).
- The authors of Slopper are not responsible for datasets built, models trained or content generated by others with this code.

---

## License

The Slopper **code** is released under the [MITNC-1.1 License](LICENSE).

The license covers the code only. Data you collect keeps its own license (public domain, CC0, CC BY, CC BY-SA…), as recorded in your manifest, and models you train inherit the obligations of the data they were trained on (for example, attribution for CC BY and CC BY-SA sources).
