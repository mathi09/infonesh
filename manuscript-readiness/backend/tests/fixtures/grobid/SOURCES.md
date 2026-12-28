# GROBID answer used in tests

`citation_list.xml` is hand-written, not captured from a running GROBID (no Docker daemon was available when
Phase 3 was built). It follows the format GROBID 0.9.1 documents and produces for `/api/processCitationList`:

- the TEI envelope written by `GrobidRestProcessString.processCitationList` in the GROBID source
  (`<TEI>` ... `<back><div><listBibl>`, one `<biblStruct xml:id="bN">` per citation sent, an empty
  `<biblStruct/>` where GROBID could not parse the citation);
- the `<biblStruct>` content shown in the GROBID service documentation for `/api/processCitation`
  (`analytic`, `monogr`, `title level="a|j|m"`, `persName/forename|surname`, `biblScope unit="volume|issue|page"`,
  `date type="published" when=...`, `idno type="DOI"`, `publisher`).

Sources read on 11 December 2026:
https://grobid.readthedocs.io/en/latest/Grobid-service/ and
https://github.com/kermitt2/grobid (master: grobid-service/.../GrobidRestProcessString.java, GrobidRestService.java,
GrobidPaths.java; grobid-core/.../BiblioItem.java).

⚠ VERIFY: run one PDF through a real GROBID container (`docker compose -f docker/docker-compose.dev.yml
--profile grobid up -d`) and compare its answer with this file before relying on GROBID in production.
