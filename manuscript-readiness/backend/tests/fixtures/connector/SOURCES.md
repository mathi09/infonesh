# Where the connector fixtures come from

The connector tests and the offline demo never call live websites. They read the files in this folder instead.

## Saved from the public web on 10 December 2026

These are unedited copies of public pages and API answers, saved once during development with an honest User-Agent, robots.txt obeyed and one request per second per host.

**API answers (`api/`)**

| File | Source |
|---|---|
| `crossref_journal_<ISSN>.json` | Crossref REST API, `https://api.crossref.org/journals/<ISSN>` |
| `crossref_journals_query_technology_management.json` | Crossref REST API, `https://api.crossref.org/journals?query=technology management` |
| `openalex_source_<ISSN>.json` | OpenAlex, `https://api.openalex.org/sources/issn:<ISSN>` |
| `openalex_sources_search_technovation.json` | OpenAlex, `https://api.openalex.org/sources?search=technovation` |
| `doaj_issn_1932-6203.json` | DOAJ API, `https://doaj.org/api/search/journals/issn:1932-6203` (a journal DOAJ lists) |
| `doaj_issn_2071-1050_empty.json` | DOAJ API, same query for ISSN 2071-1050. DOAJ returned no record on that day. |

**Publisher pages (`pages/`)**

| File | Page |
|---|---|
| `springer_11187_submission_guidelines.html` | Small Business Economics, submission guidelines, link.springer.com |
| `springer_11187_aims_and_scope.html` | Small Business Economics, aims and scope, link.springer.com |
| `mdpi_sustainability_instructions.html` | Sustainability, instructions for authors, mdpi.com |
| `mdpi_sustainability_about.html` | Sustainability, about the journal, mdpi.com |
| `ojs_mjlis_about_submissions.html` | Malaysian Journal of Library and Information Science, submissions page (OJS), mjlis.um.edu.my |
| `challenge_emerald_403.html` | The bot-challenge page emerald.com returned (HTTP 403) |
| `challenge_wiley_403.html` | The bot-challenge page onlinelibrary.wiley.com returned (HTTP 403) |
| `ieee_xplore_about_journal_js_only.html` | An IEEE Xplore journal page, whose content needs JavaScript |
| `ieee_authorcenter_200_with_bot_script.html` | An IEEE Author Center page that loads normally but carries a passive bot-detection script |

## Written by hand

`tests/connector_fakes.py` adds a few small pages inline: the MJLIS OJS homepage and "About" page, the robots.txt answers (allow everything, except the Taylor & Francis rule that disallows the instructions page, as seen on the live site), and the redirects. Any address not listed answers 404. That is why policy pages linked from the saved Springer guidelines show "Not found" in the offline demo.

## Before publishing this repository

The publisher pages are copies of other organisations' web content, kept here only so the tests can run offline. If the repository is made public, check each publisher's terms first. If in doubt, keep the repository private or replace the pages with short hand-written stand-ins that keep the same structure.
