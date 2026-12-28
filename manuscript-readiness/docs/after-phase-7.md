# Changes after Phase 7

Work done after the seven phases were merged. Each item fills a gap that the phase notes listed as not done. Nothing here adds a requirement that the master prompt does not contain.

## Web of Science through the Clarivate API (Section 6.2)

Section 6.2 asks for Web of Science coverage from a Clarivate journal API when the university licenses one, and from the Master Journal List file otherwise. Until now only the file was used. The Clarivate Web of Science Journals API is now connected.

### How it works

- **Key:** set `CLARIVATE_API_KEY` in `backend/.env`, or save it on the Admin page (Settings and keys). Without a key the system makes no Clarivate call and behaves as before.
- **Lookup:** for each of the journal's ISSNs, the system searches the API by ISSN, then opens up to three of the matching journal records.
- **Coverage rule:** a journal counts as covered only when a record's ISSN or eISSN equals one of the journal's ISSNs. A record with a similar title and a different ISSN does not count, so a clone journal that borrows a real journal's name is not reported as covered.
- **What the report shows:**
  - Listed, Not listed or Could not check;
  - the editions from the record (SCIE, SSCI, AHCI, ESCI), for example "Clarivate Web of Science Journals API: SSCI";
  - the retrieval date.
- **No metrics:** the system does not read Journal Impact Factor or other JCR values from the API.
- **Errors:**
  - A refused key gives "The API key was refused".
  - A rate limit is retried three times with backoff, then reported.
  - If a Master Journal List file is loaded, the system then uses the file and says that the API could not be used.
  - It never guesses coverage.
- **Rate:** the API allows 5 requests a second. The system's polite client sends at most 1 a second per host.

### Files

- `backend/app/connectors/apis/clarivate.py` is the new client.
- `backend/app/connectors/indexing.py` now chooses between the API and the list file.
- `backend/app/i18n/en.json` and `ms.json` have four new reason messages.
- `backend/tests/test_clarivate.py` has 15 tests.
- `backend/tests/fixtures/connector/api/clarivate_*.json` holds the saved API answers.

### Tests

- `tests/test_clarivate.py`: 15 passed. They cover:
  - coverage by ISSN, with editions, source and date;
  - a look-alike record with another ISSN refused;
  - an unknown ISSN;
  - no key, so no call;
  - a refused key, with and without a list file;
  - rate-limit retries;
  - reason messages in English and Malay.
- Full backend suite: see the commit message for the count.

### Not checked here

- **No live call.** No Clarivate key is set in this environment, and the API needs a paid licence.
- **Synthetic test answers.** The test answers are built from the published API schema around a made-up journal. Each file says so in its `_note` field.
- ⚠ VERIFY with a real key:
  - the field names `hits`, `matches`, `issn`, `eIssn` and `categories[].edition`;
  - the base URL `https://api.clarivate.com/apis/wos-journals/v1`.

### Points to check (⚠ VERIFY)

- **Licence:** access needs a paid licence (an add-on to Journal Citation Reports or InCites) and approval from Clarivate. The university library should confirm that the licence allows showing coverage to other users of this system.
- **Dropped titles:** the journal record has no "active" or "discontinued" field. Clarivate's yearly reports carry "delisted" and "onHold" flags, which the system does not read. Check whether the API still returns titles that were dropped from coverage. If it does, a dropped title would show as Listed.

### Options I did not add

- **Journal Impact Factor and JCR quartile.** The API offers these. The master prompt asks Clarivate only for coverage, so they are not shown. Displaying them may also need licence terms that allow it.
- **The "delisted" and "onHold" flags,** from the yearly report call.
