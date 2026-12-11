IssueLens
=========

.. admonition:: CPU-first developer issue triage

   Paste an issue, review its suggested type, and trace relevant documentation
   to the original source lines. React is the case study. The experiment
   notebook shows how the classifiers and retrieval methods compared.

|demo| |ci| |python|

.. |demo| image:: https://img.shields.io/badge/Live_demo-IssueLens-284bc5
   :target: https://issuelens-ai.vercel.app/
   :alt: Open the live demo
.. |ci| image:: https://github.com/RenoX23/issuelens-ai/actions/workflows/ci.yml/badge.svg?branch=main
   :target: https://github.com/RenoX23/issuelens-ai/actions/workflows/ci.yml
   :alt: GitHub Actions verification
.. |python| image:: https://img.shields.io/badge/Python-3.11%2B-3776AB
   :target: https://www.python.org/
   :alt: Python 3.11 or later

`Open the live demo <https://issuelens-ai.vercel.app/>`_ ·
`API reference <https://issuelens-ai.vercel.app/docs>`_

A maintainer receives a report that an effect runs twice in Strict Mode. Before
deciding how to route it, they need to see what React documents about that
behavior. IssueLens puts the label suggestion, ranked passages, and source links
in one review. The maintainer decides whether the evidence applies to the report.

.. image:: docs/images/issue-triage.png
   :alt: IssueLens live issue intake with classification and retrieval results alongside it

Key features
------------

* **Issue intake.** Submit a title and optional description to get a suggested
  type of bug, feature, or question.
* **Source-linked search.** Rank matches across 7,392 passages from a pinned
  React documentation snapshot. Each match links to its source lines.
* **Evidence and abstention.** Show a supported excerpt for recognized question
  forms. When the excerpt policy abstains, keep candidate matches available for
  maintainer review.
* **Experiment notebook.** Compare macro-F1 and per-label F1 by split, inspect a
  retrieval miss, and load example cases into the live workspace. The UI
  supports mobile layouts and remembers the selected light or dark theme.

Repository structure
--------------------

.. code-block:: text

   app.py                 FastAPI app and triage endpoint
   web/                   Workspace UI, styles, and assets
   scripts/               Corpus builder, classifiers, retrieval, and evaluation
   data/                  Source manifests, documentation corpus, and case sets
   results/               Recorded classification and retrieval results
   docs/                  Methodology, release evidence, and screenshots
   tests/                 API, data, classification, and retrieval tests
   .github/workflows/     Lint, unit tests, Docker build, and Chrome smoke test
   Dockerfile             Application container
   compose.yaml           Local container entry point

Tech stack
----------

* **Live service:** Python 3.11+, FastAPI, Pydantic, Uvicorn, keyword rules,
  and a BM25-style ranker. Runs on CPU with the bundled corpus.
* **Evaluation:** scikit-learn for TF-IDF and logistic regression, and
  PyTorch, Transformers, and PEFT for BERT-tiny with LoRA. An earlier
  retrieval pilot compared keyword search with LlamaIndex.
* **Interface and delivery:** HTML, CSS, JavaScript, Docker Compose, GitHub
  Actions, Playwright, and Vercel.

Architecture
------------

.. code-block:: text

   Issue title + description
     -> FastAPI request validation
        |-> Keyword rules -> Suggested type
        |-> BM25-style ranking over pinned React docs -> Candidate passages
        |-> Excerpt policy over vetted passages -> Cited excerpt or abstention
     -> Triage workspace -> Maintainer review

   Offline evaluation scripts -> Recorded metrics -> Experiment notebook

The live service uses keyword rules for classification. The notebook loads
recorded model and retrieval comparisons. See the
`documentation manifest <data/documentation-manifest.json>`_ for the source
revision and the `search report <docs/react-search-rebuild.txt>`_ for corpus
construction and ranking details.

Getting started
---------------

With Docker running, clone the repository and start the app.

.. code-block:: console

   git clone https://github.com/RenoX23/issuelens-ai.git
   cd issuelens-ai
   docker compose up --build

Or run it with Python 3.11+ in an active virtual environment.

.. code-block:: console

   python -m pip install -r requirements-app.txt
   python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log

Open `localhost:8000 <http://127.0.0.1:8000/>`_. The app starts with the
bundled corpus and recorded results. It needs no API keys, training downloads,
or GPU. Interactive API docs live at ``/docs`` and the health check at
``/health``.

Example
-------

1. Under **Try a case**, select **Fragment wrapper**, then select **Load**.
2. Select **Analyze issue**. The issue asks whether a React Fragment adds a
   wrapper node. IssueLens suggests **question** and shows a supported excerpt.
3. Select **View source** to inspect the exact line in the pinned React
   documentation.

Try **Effect runs twice** for ranked matches that need review, or **Failing
pods** for a bug suggestion with an empty documentation search.

Evaluation
----------

**Classification.** TF-IDF with logistic regression scored highest among the
three evaluated classifiers. The test split has 1,500 issues from five
repositories, was used in earlier exploration, and contains a duplicate.
The validation split has 299 issues.

=============================  ==========  =====================
Classifier                     Validation  Previously seen test
=============================  ==========  =====================
Keyword rules                  0.474       0.453
TF-IDF + logistic regression    0.749       0.724
BERT-tiny + LoRA                0.408       0.401
=============================  ==========  =====================

Scores are macro-F1, which weights each issue type equally. The
`classification report <docs/phase-2-classification.txt>`_ covers the splits,
per-class results, and reproduction commands.

.. image:: docs/images/classification-evaluation.png
   :alt: Dark-mode classification comparison showing test macro-F1 for keyword rules, TF-IDF, and BERT-tiny with LoRA

**Retrieval.** Hit@3 counts cases where the expected page appeared among the
first three results. On five self-reviewed React issue paraphrases, word
overlap and BM25-style ranking each scored **4/5**. On ten synthetic
development cases, word overlap scored **3/10** and BM25-style ranking scored
**9/10**. See the `issue-level results <results/retrieval/real-issues.json>`_
and `synthetic results <results/retrieval/react-regression.json>`_.

The rule classifier has no calibrated confidence. The small retrieval samples
provide limited evidence of broader coverage. A matching page gives a
maintainer context, and the excerpt policy covers a limited set of question
forms. See the `retrieval follow-up <docs/phase-3-followup.txt>`_ for the
observed false refusal and regression check.

License and attribution
-----------------------

* **IssueLens code.** The repository currently has no project-level license.
* **React documentation.** Excerpts are attributed to React documentation
  contributors under `CC BY 4.0 <https://creativecommons.org/licenses/by/4.0/>`_.
  The corpus extracts prose from a pinned revision, and each result links
  back to the source.
* **Fonts.** Manrope and IBM Plex Mono use the SIL Open Font License 1.1. See
  the bundled `Manrope notice <web/fonts/manrope-license.txt>`_ and
  `IBM Plex Mono notice <web/fonts/plex-mono-license.txt>`_.
* **Benchmark data and weights.** Redistribution rights for the issue data
  remain unresolved. Raw issue text and trained weights are kept out of this
  repository. See the `benchmark manifest <data/benchmark-manifest.json>`_.
