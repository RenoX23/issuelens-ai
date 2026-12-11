IssueLens
=========

IssueLens supports the first review of incoming React GitHub issues. A React
maintainer can enter an issue title and description, consider a suggested type,
and inspect potentially relevant React documentation before deciding what to do.
It is a CPU-first prototype and requires human review.

For example, a maintainer reviewing a report that an effect runs twice in Strict
Mode can search the issue and inspect the linked React documentation. The
documentation offers context; it does not establish the cause of the report.

The public demo is at https://issuelens-ai.vercel.app/. It uses the same
keyword classifier and pinned React documentation search as the local app.

Run locally
-----------

In a Python 3.11+ virtual environment, run::

    python -m pip install -r requirements-app.txt
    python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log

Open http://127.0.0.1:8000 and select **Load example** to try a supported
Fragment question. Try **DevTools crash on startup** to see a bug suggestion
and an abstention. The API reference is at `/docs` and the health endpoint
is at `/health`.

The sidebar opens classification and retrieval evaluation alongside the
triage workspace. The classification split selector reads recorded metrics.
The theme button switches between light and dark mode and remembers the choice
in the browser.

With Docker running, the Compose entry point is
``docker compose up --build``. The local setup needs no credentials,
benchmark download, or trained weights.

How it works
------------

The FastAPI service validates the title and description, applies the keyword
classifier, and searches 7,392 prose passages from pinned React docs. A narrow
question policy decides when the matching source supports an excerpt. Additional
ranked passages are search matches for human review. The
workspace displays the excerpt with its source and license. Unknown question
forms and specific diagnoses generally lead to abstention. The keyword label
can miss variants such as “crashes”. Model confidence is uncalibrated.

Evidence
--------

* `Classification report <docs/phase-2-classification.txt>`_. In an offline
  comparison on the previously exposed 1,500-row benchmark test, macro-F1 was
  0.724 for TF-IDF, 0.453 for keyword rules, and 0.401 for BERT-tiny with LoRA.
  The app uses the keyword rules while data and artifact rights remain open.
* `Retrieval pilot <docs/phase-3-retrieval.txt>`_ and
  `follow-up <docs/phase-3-followup.txt>`_. These small, self-reviewed cases
  show how the prototype behaves, with limited evidence for real issue coverage.
* `Release verification <docs/release-verification.txt>`_ and
  `portfolio claims <docs/portfolio-evidence.txt>`_ describe what was measured
  and which checks remain open.

Documentation excerpts are attributed to the React documentation contributors
under `CC BY 4.0 <https://creativecommons.org/licenses/by/4.0/>`_. The app
includes links to the exact source lines. Raw benchmark issues and trained
weights are kept out of the repository.
