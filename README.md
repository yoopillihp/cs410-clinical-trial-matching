# Clinical trial finder

CS 410 Text Information Systems project by Phillip Yoo (hyoo16)

This Flask app searches a small subset of the TREC Clinical Trials collection. Enter a patient case and it ranks studies with Lucene. Each match shows the study title, conditions, age and sex limits, and part of its eligibility criteria.

## Run the demo

The repository includes a prebuilt index and five example topics. You need Python 3.12, Java 21, and an internet connection to install Python dependencies. The first startup may take a little while.

On macOS, install Python and Java with Homebrew and expose Java to the current terminal:

```bash
brew install python@3.12 openjdk@21
export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
```

On Ubuntu 24.04 (including Windows users running Ubuntu in WSL), install the prerequisites and select Java 21:

```bash
sudo apt update
sudo apt install python3.12 python3.12-venv openjdk-21-jdk
export JAVA_HOME="/usr/lib/jvm/java-21-openjdk-$(dpkg --print-architecture)"
export PATH="$JAVA_HOME/bin:$PATH"
```

Other Linux distributions need Python 3.12 with `venv` and a Java 21 JDK installed through their package manager. Native Windows setup has not been tested; use WSL with Ubuntu instead. Verify `python3.12 --version` and `java -version` before continuing. Run the following commands in the same terminal so the Java settings remain in effect.

Then, from the project root, install the Python packages and start the app:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENAI_API_KEY="${OPENAI_API_KEY:-not-used-by-this-app}"
python app.py
```

Pyserini 0.44 imports the OpenAI SDK through its encoder package. This app does not use the SDK or make API calls. The dummy environment variable satisfies the SDK import-time credential check and can remain unset for unrelated commands.

Open http://127.0.0.1:5000. Choose an example case or enter a description, select a ranking method, and submit. Search results link to the corresponding ClinicalTrials.gov record.

To use another port:

```bash
python app.py --port 5050
```

The repository includes `data/corpus/trials_demo.jsonl.gz`, `data/topics_demo.xml`, and the prebuilt `indexes/demo/` directory. If the index is missing or needs to be rebuilt, with the virtual environment and Java environment above active, run:

```bash
bash build_index.sh data/corpus indexes/demo
```

## Ranking methods

- `bm25` searches the full trial text.
- `bm25_fields` combines scores from the full text, title/conditions, and eligibility fields.
- `qld` uses query likelihood with Dirichlet smoothing (`mu = 1000`).
- `bm25_fields_demo` runs the fielded search over up to 1,000 candidates, then removes trials whose recorded age or sex limits conflict with the parsed patient details.

The field weights are in `field_weights.json`. The demographic parser recognizes common numeric forms such as “66-year-old woman,” “3-month-old infant,” and “52 yo male.” If it cannot identify a value, that filter is skipped.

## Files

| Path | Purpose |
| --- | --- |
| `app.py` | Flask routes and command-line options |
| `trial_search.py` | Patient parsing, Lucene search, and demographic filtering |
| `templates/` | Search and error page markup |
| `static/` | Page styles and example-button behavior |
| `data/topics_demo.xml` | Five example patient topics |
| `data/corpus/` | Compressed demo collection used to rebuild the index |
| `indexes/demo/` | Prebuilt Lucene index used by the app |
| `field_weights.json` | Weights for the fielded BM25 methods |

The demo contains 5,795 trials: judged records for five 2022 topics and 3,000 randomly selected records. It is intended for setup and demonstration; its evaluation scores are not comparable to results on the full collection.

## Implementation

`build_index.sh` indexes each JSON document's `contents`, `title`, and `eligibility` fields with Pyserini. The app sends queries to module-level Lucene searchers and joins ranked document IDs to records read from the compressed JSONL file. The XML file supplies the example cases. The filtered method checks up to 1,000 fielded matches against the parsed age and sex before returning the requested number of studies.

The app uses lexical retrieval and makes no external API calls.

## Data and citations

The source collection and topics come from the [TREC Clinical Trials Track](https://www.trec-cds.org/2022.html). Search is provided by [Pyserini](https://github.com/castorini/pyserini). ClinicalTrials.gov records are linked from each result.
