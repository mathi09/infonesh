"""M4: English systematic literature review (synthetic). Target: Journal D (fictional, Harvard style, highlights
required, single-blind, any spelling as long as it is consistent).

The review, its numbers and its included studies are invented for testing. The nine cited works are real and were
checked against Crossref when this fixture was written.
"""

from tests.fixtures.build_fixtures import Planted, Spec

TITLE = "Artificial Intelligence in Small Business Accounting: A Systematic Literature Review"

BRAUN = (
    "Braun, V. and Clarke, V. (2006) 'Using thematic analysis in psychology', Qualitative Research in "
    "Psychology, 3(2), pp. 77-101. doi:10.1191/1478088706qp063oa."
)
SNYDER = (
    "Snyder, H. (2019) 'Literature review as a research methodology: an overview and guidelines', Journal of "
    "Business Research, 104, pp. 333-339. doi:10.1016/j.jbusres.2019.07.039."
)

REFERENCES = [
    BRAUN,
    "Davis, F.D. (1989) 'Perceived usefulness, perceived ease of use, and user acceptance of information "
    "technology', MIS Quarterly, 13(3), pp. 319-340. doi:10.2307/249008.",
    "Donthu, N., Kumar, S., Mukherjee, D., Pandey, N. and Lim, W.M. (2021) 'How to conduct a bibliometric analysis: "
    "an overview and guidelines', Journal of Business Research, 133, pp. 285-296. doi:10.1016/j.jbusres.2021.04.070.",
    "Dwivedi, Y.K. et al. (2021) 'Artificial intelligence (AI): multidisciplinary perspectives on emerging "
    "challenges, opportunities, and agenda for research, practice and policy', International Journal of Information "
    "Management, 57, 101994. doi:10.1016/j.ijinfomgt.2019.08.002.",
    "Page, M.J. et al. (2021) 'The PRISMA 2020 statement: an updated guideline for reporting systematic reviews', "
    "BMJ, 372, n71. doi:10.1136/bmj.n71.",
    SNYDER,
    "Tornatzky, L.G. and Fleischer, M. (1990) The processes of technological innovation. Lexington, MA: Lexington Books.",
    "Tranfield, D., Denyer, D. and Smart, P. (2003) 'Towards a methodology for developing evidence-informed "
    "management knowledge by means of systematic review', British Journal of Management, 14(3), pp. 207-222. "
    "doi:10.1111/1467-8551.00375.",
    "Venkatesh, V., Morris, M.G., Davis, G.B. and Davis, F.D. (2003) 'User acceptance of information technology: "
    "toward a unified view', MIS Quarterly, 27(3), pp. 425-478. doi:10.2307/30036540.",
]

SYNTHESIS = (
    "Findings were coded inductively and then grouped into themes (Braun and Clarke, 2006). Two reviewers "
    "coded a sample of ten studies independently and resolved differences by discussion before the "
    "remaining studies were coded."
)

BLOCKS = [
    ("title", TITLE),
    ("h1", "Highlights"),
    ("bullet", "Reviews 46 studies of artificial intelligence in small business accounting."),
    ("bullet", "Invoice processing and bookkeeping are the most studied uses."),
    ("bullet", "Owner digital skills and data quality matter more than cost."),
    ("bullet", "Few studies are set in developing economies such as Malaysia."),
    ("h1", "Abstract"),
    (
        "p",
        "Small businesses keep their accounts with few staff and little time, and artificial intelligence (AI) "
        "tools now promise to automate much of this work. This review examines what is known about the use of AI "
        "in small business accounting. Following the Preferred Reporting Items for Systematic Reviews and "
        "Meta-Analyses (PRISMA) guideline, searches of two databases returned 612 records, of which 46 studies met "
        "the inclusion criteria. The studies were analysed thematically. Most examine invoice processing and "
        "bookkeeping, followed by fraud and anomaly detection and cash flow forecasting. Owner digital skills and "
        "the quality of transaction data were reported more often than cost as conditions for adoption. Few "
        "studies measure outcomes such as time saved or error rates, and few are set in developing economies. The "
        "review proposes an agenda for research on outcomes, on small firms in Southeast Asia and on the role of "
        "accountants who serve small clients.",
    ),
    (
        "p",
        "Keywords: Artificial intelligence; Accounting; Small business; Systematic literature review; Technology adoption",
    ),
    ("h1", "Introduction"),
    (
        "p",
        "Small businesses must record transactions, prepare tax returns and monitor cash, often without a trained "
        "accountant. Artificial intelligence (AI) tools now read invoices, match bank transactions and flag "
        "unusual entries, and they are sold to small firms as part of cloud accounting packages (Dwivedi et al., "
        "2021).",
    ),
    (
        "p",
        "Research on technology adoption explains why individuals and firms take up such tools. At the individual "
        "level, perceived usefulness and ease of use shape intention (Davis, 1989), as do performance expectancy "
        "and social influence (Venkatesh et al., 2003). At the firm level, the technology, organisation and "
        "environment framework links adoption to internal resources and outside pressure (Tornatzky and "
        "Fleischer, 1990).",
    ),
    (
        "p",
        "Studies of AI in small business accounting are spread across accounting, information systems and "
        "entrepreneurship journals, and no review has yet brought them together. This review asks three "
        "questions: which accounting tasks AI supports in small businesses, which conditions shape its adoption "
        "and what outcomes have been measured.",
    ),
    ("h1", "Methodology"),
    (
        "p",
        "The review followed the guidance of Tranfield, Denyer and Smart (2003) and Snyder (2019) and is "
        "reported according to the PRISMA 2020 statement (Page et al., 2021).",
    ),
    (
        "p",
        "Searches of Scopus and Web of Science in January 2026 combined terms for AI, "
        "accounting and small business, and returned 612 records. After 141 duplicates were removed, 471 titles "
        "and abstracts were screened, 118 full texts were assessed and 46 studies met the inclusion criteria. "
        "Figure 1 summarises the selection process.",
    ),
    ("figure", None),
    ("caption", "Figure 1. Selection of studies"),
    ("p", SYNTHESIS),
    (
        "p",
        "Publication trends were described with simple bibliometric indicators such as the number of studies per "
        "year and per journal (Donthu et al., 2021).",
    ),
    ("h1", "Results"),
    ("p", "Table 1 groups the 46 studies by the accounting task that the AI tool supports."),
    ("caption", "Table 1. Included studies by accounting task"),
    (
        "table",
        [
            ["Accounting task", "Number of studies"],
            ["Invoice processing and bookkeeping", "17"],
            ["Fraud and anomaly detection", "11"],
            ["Cash flow forecasting", "8"],
            ["Tax and compliance", "6"],
            ["Audit support", "4"],
        ],
    ),
    (
        "p",
        "Three themes describe the conditions for adoption. The first is the owner's digital skills, reported in "
        "29 studies. The second is the quality and completeness of transaction data, reported in 24 studies. The "
        "third is cost, reported in 15 studies, usually as a concern about subscription fees rather than as a "
        "barrier.",
    ),
    (
        "p",
        "Only nine studies measured outcomes such as time saved, error rates or the timeliness of reports. Five "
        "studies were set in developing economies, two of them in Malaysia.",
    ),
    ("h1", "Discussion"),
    (
        "p",
        "The weight of evidence on owner skills and data quality fits firm-level explanations of adoption that "
        "stress internal resources (Tornatzky and Fleischer, 1990). It also suggests that individual-level "
        "models should treat skills as an antecedent of perceived ease of use (Davis, 1989; Venkatesh et al., "
        "2003).",
    ),
    (
        "p",
        "The small number of outcome studies is the main gap. Without measures of time saved or errors avoided, "
        "small firms and their advisers cannot judge whether the tools are worth their cost. Research in "
        "Southeast Asia is also scarce, although small firms there are adopting cloud accounting quickly.",
    ),
    (
        "p",
        "The review has limitations. It covered two databases and English-language studies only, and the "
        "themes depend on the reviewers' coding (Snyder, 2019).",
    ),
    ("h1", "Conclusion"),
    (
        "p",
        "This review brought together 46 studies of AI in small business accounting. The tools are used mainly "
        "for invoice processing, bookkeeping and fraud detection, and their adoption depends more on owner skills "
        "and data quality than on cost. Future studies should measure outcomes and examine small firms in "
        "developing economies.",
    ),
    ("h1", "Funding"),
    ("p", "This research received no specific grant from any funding agency."),
    ("h1", "Declaration of competing interest"),
    ("p", "The authors declare no competing interests."),
    ("h1", "Data availability"),
    ("p", "The list of included studies and the coding sheet are available from the corresponding author on request."),
    ("h1", "CRediT authorship contribution statement"),
    (
        "p",
        "Conceptualisation and methodology: Author 1. Screening and coding: Author 1 and Author 2. Writing, "
        "original draft: Author 1. Writing, review and editing: Author 2.",
    ),
    ("h1", "Declaration of generative AI"),
    ("p", "During the preparation of this work the authors did not use generative AI tools to write the text."),
    ("h1", "References"),
    *[("p", r) for r in REFERENCES],
]

PLANTED = [
    Planted(
        "m4-p01",
        "highlight_too_long",
        "One highlight is longer than 85 characters.",
        ["A02.highlight_too_long"],
        [
            (
                "replace",
                "Invoice processing and bookkeeping are the most studied uses.",
                "Invoice processing and bookkeeping are by far the most frequently studied uses of these tools.",
            )
        ],
    ),
    Planted(
        "m4-p02",
        "reference_order",
        "A reference is out of alphabetical order.",
        ["A06.order_alphabetical"],
        [("move_after", BRAUN[:30], SNYDER[:30])],
    ),
    Planted(
        "m4-p03",
        "doi_format_mixed",
        "One DOI is written as a URL while the others use 'doi:'.",
        ["A06.doi_format_mixed"],
        [("replace", "doi:10.2307/249008.", "https://doi.org/10.2307/249008.")],
    ),
    Planted(
        "m4-p04",
        "year_mismatch",
        "An in-text citation gives a different year from the reference list.",
        ["A05.year_mismatch"],
        [("replace", "coding (Snyder, 2019)", "coding (Snyder, 2018)")],
    ),
    Planted(
        "m4-p05",
        "undefined_acronym",
        "PRISMA is used without being defined.",
        ["A09.undefined"],
        [
            (
                "replace",
                "Following the Preferred Reporting Items for Systematic Reviews and Meta-Analyses (PRISMA) guideline,",
                "Following the PRISMA guideline,",
            )
        ],
    ),
    Planted(
        "m4-p06",
        "figure_cited_late",
        "Figure 1 is first mentioned after it appears.",
        ["A08.cited_after"],
        [
            ("replace", " Figure 1 summarises the selection process.", ""),
            ("insert_after", "Figure 1. Selection of studies", ("p", "Figure 1 summarises the selection process.")),
        ],
    ),
    Planted(
        "m4-p07",
        "missing_declaration",
        "The generative AI declaration is missing.",
        ["A04.declaration_missing.ai_use"],
        [("delete", "During the preparation of this work"), ("delete", "Declaration of generative AI")],
    ),
    Planted(
        "m4-p08",
        "spelling_mixed",
        "One US spelling in a manuscript otherwise written in UK spelling.",
        ["A11.mixed_variants"],
        [("replace", "The studies were analysed thematically.", "The studies were analyzed thematically.")],
    ),
    Planted(
        "m4-p09",
        "stock_phrase",
        "A phrase from the overused-phrasing list.",
        ["A12.stock_phrase"],
        [
            (
                "replace",
                "The small number of outcome studies is the main gap.",
                "The small number of outcome studies sheds light on the main gap.",
            )
        ],
    ),
    Planted(
        "m4-p10",
        "duplicate_paragraph",
        "A paragraph is repeated in the results.",
        ["A14.duplicate_paragraph"],
        [("insert_after", "Only nine studies measured outcomes", ("p", SYNTHESIS))],
    ),
]

SPEC = Spec(
    id="m4_slr_en",
    title=TITLE,
    language="en",
    article_type="systematic_review",
    profile="journal_d",
    author_names=["Farah Lim", "Rizal Hamzah"],
    blocks=BLOCKS,
    planted=PLANTED,
)
