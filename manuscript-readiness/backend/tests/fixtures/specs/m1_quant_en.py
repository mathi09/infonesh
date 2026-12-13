"""M1: English quantitative PLS-SEM paper (synthetic). Target: Journal A (fictional, Emerald-style, double-blind)."""

from tests.fixtures.build_fixtures import Planted, Spec

TITLE = (
    "Artificial Intelligence Adoption among Malaysian Micro, Small and Medium Enterprises: "
    "A Technology-Organisation-Environment Perspective"
)

REFERENCES = [
    "Ajzen, I. (1991). The theory of planned behavior. Organizational Behavior and Human Decision Processes, 50(2), "
    "179–211. https://doi.org/10.1016/0749-5978(91)90020-T",
    "Barney, J. (1991). Firm resources and sustained competitive advantage. Journal of Management, 17(1), 99–120. "
    "https://doi.org/10.1177/014920639101700108",
    "Davis, F. D. (1989). Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
    "MIS Quarterly, 13(3), 319–340. https://doi.org/10.2307/249008",
    "DiMaggio, P. J., & Powell, W. W. (1983). The iron cage revisited: Institutional isomorphism and collective "
    "rationality in organizational fields. American Sociological Review, 48(2), 147–160. "
    "https://doi.org/10.2307/2095101",
    "Faul, F., Erdfelder, E., Lang, A.-G., & Buchner, A. (2007). G*Power 3: A flexible statistical power analysis "
    "program for the social, behavioral, and biomedical sciences. Behavior Research Methods, 39(2), 175–191. "
    "https://doi.org/10.3758/BF03193146",
    "Fornell, C., & Larcker, D. F. (1981). Evaluating structural equation models with unobservable variables and "
    "measurement error. Journal of Marketing Research, 18(1), 39–50. https://doi.org/10.1177/002224378101800104",
    "Hair, J. F., Hult, G. T. M., Ringle, C. M., & Sarstedt, M. (2022). A primer on partial least squares structural "
    "equation modeling (PLS-SEM) (3rd ed.). Sage.",
    "Hair, J. F., Risher, J. J., Sarstedt, M., & Ringle, C. M. (2019). When to use and how to report the results of "
    "PLS-SEM. European Business Review, 31(1), 2–24. https://doi.org/10.1108/EBR-11-2018-0203",
    "Henseler, J., Ringle, C. M., & Sarstedt, M. (2015). A new criterion for assessing discriminant validity in "
    "variance-based structural equation modeling. Journal of the Academy of Marketing Science, 43(1), 115–135. "
    "https://doi.org/10.1007/s11747-014-0403-8",
    "Kock, N. (2015). Common method bias in PLS-SEM: A full collinearity assessment approach. International Journal "
    "of e-Collaboration, 11(4), 1–10. https://doi.org/10.4018/ijec.2015100101",
    "Krejcie, R. V., & Morgan, D. W. (1970). Determining sample size for research activities. Educational and "
    "Psychological Measurement, 30(3), 607–610. https://doi.org/10.1177/001316447003000308",
    "Podsakoff, P. M., MacKenzie, S. B., Lee, J.-Y., & Podsakoff, N. P. (2003). Common method biases in behavioral "
    "research: A critical review of the literature and recommended remedies. Journal of Applied Psychology, 88(5), "
    "879–903. https://doi.org/10.1037/0021-9010.88.5.879",
    "Teece, D. J., Pisano, G., & Shuen, A. (1997). Dynamic capabilities and strategic management. Strategic "
    "Management Journal, 18(7), 509–533. https://doi.org/10.1002/(SICI)1097-0266(199708)18:7<509::AID-SMJ882>3.0.CO;2-Z",
    "Tornatzky, L. G., & Fleischer, M. (1990). The processes of technological innovation. Lexington Books.",
    "Venkatesh, V., Morris, M. G., Davis, G. B., & Davis, F. D. (2003). User acceptance of information technology: "
    "Toward a unified view. MIS Quarterly, 27(3), 425–478. https://doi.org/10.2307/30036540",
    "Venkatesh, V., Thong, J. Y. L., & Xu, X. (2012). Consumer acceptance and use of information technology: "
    "Extending the unified theory of acceptance and use of technology. MIS Quarterly, 36(1), 157–178. "
    "https://doi.org/10.2307/41410412",
]

BLOCKS = [
    ("title", TITLE),
    ("h1", "Abstract"),
    (
        "p",
        "Purpose: This study examines how technological, organisational and environmental factors shape the "
        "intention of micro, small and medium enterprises (MSMEs) in Malaysia to adopt artificial intelligence (AI) "
        "tools for routine business tasks.",
    ),
    (
        "p",
        "Design/methodology/approach: A cross-sectional survey collected data from 312 owner-managers of MSMEs in "
        "northern Peninsular Malaysia. The data were analysed with partial least squares structural equation "
        "modelling (PLS-SEM).",
    ),
    (
        "p",
        "Findings: Relative advantage, top management support and competitive pressure had positive effects on "
        "adoption intention, while compatibility had no significant effect. The model explained 58% of the variance "
        "in adoption intention (R² = 0.58).",
    ),
    (
        "p",
        "Research limitations/implications: The sample covers one region and uses self-reported intention, so "
        "future studies should test actual use over time.",
    ),
    (
        "p",
        "Practical implications: Owner-managers and agencies that support small firms should pair access to AI "
        "tools with training and visible leadership commitment.",
    ),
    (
        "p",
        "Originality/value: The study tests the technology-organisation-environment framework on AI adoption by "
        "Malaysian MSMEs, a group that earlier adoption research has rarely examined.",
    ),
    ("p", "Keywords: Artificial intelligence; Technology adoption; TOE framework; MSMEs; PLS-SEM; Malaysia"),
    ("h1", "Introduction"),
    (
        "p",
        "Artificial intelligence (AI) tools are now sold as subscription services that small firms can use without "
        "in-house programmers. Chat assistants draft customer replies, forecasting tools plan stock levels and image "
        "tools prepare marketing material. For micro, small and medium enterprises (MSMEs), these services lower the "
        "cost of tasks that once required specialist staff.",
    ),
    (
        "p",
        "Adoption among MSMEs remains uneven. Owner-managers often lack time to assess new tools, and many firms "
        "depend on a few staff who already carry several roles. Classic adoption models explain individual "
        "acceptance through perceived usefulness and ease of use (Davis, 1989; Venkatesh et al., 2003), but a "
        "firm-level decision also depends on resources inside the organisation and pressure from outside it "
        "(Tornatzky & Fleischer, 1990).",
    ),
    (
        "p",
        "Studies of AI adoption have concentrated on large firms in developed economies. Evidence on Malaysian "
        "MSMEs is limited, although these firms make up most business establishments in the country. This gap "
        "matters for policy, because support programmes designed for large firms may not suit owner-managed "
        "businesses.",
    ),
    (
        "p",
        "This study therefore asks which technological, organisational and environmental factors explain the "
        "intention of Malaysian MSMEs to adopt AI tools. It applies the technology-organisation-environment (TOE) "
        "framework and tests the model with survey data. The paper reviews the literature and develops hypotheses, "
        "describes the method, reports the results and discusses the implications.",
    ),
    ("h1", "Literature Review and Hypotheses"),
    (
        "p",
        "The TOE framework holds that adoption decisions in firms reflect three contexts: the technology itself, the "
        "organisation that adopts it and the environment in which the firm operates (Tornatzky & Fleischer, 1990). "
        "Unlike individual-level models such as the theory of planned behaviour (Ajzen, 1991) or the unified theory "
        "of acceptance and use of technology (Venkatesh et al., 2003, 2012), the framework treats the firm as the "
        "unit of analysis. Resource-based reasoning adds that firms adopt technologies that build on resources they "
        "can deploy and protect (Barney, 1991; Teece et al., 1997).",
    ),
    ("h2", "Relative advantage"),
    (
        "p",
        "Relative advantage is the degree to which owner-managers see AI tools as better than current practice. It "
        "mirrors perceived usefulness at the individual level (Davis, 1989). When managers expect time savings or "
        "better decisions, they are more willing to commit money and staff time to a new tool.",
    ),
    ("p", "H1: Relative advantage has a positive effect on AI adoption intention."),
    ("h2", "Compatibility"),
    (
        "p",
        "Compatibility refers to the fit between AI tools and the firm's existing processes, values and systems. "
        "Tools that require major changes to routines create switching costs, which small firms find hard to absorb "
        "(Tornatzky & Fleischer, 1990).",
    ),
    ("p", "H2: Compatibility has a positive effect on AI adoption intention."),
    ("h2", "Top management support"),
    (
        "p",
        "In MSMEs, the owner-manager usually makes adoption decisions alone. Support from the top signals "
        "commitment, releases resources and reduces resistance among staff (Venkatesh et al., 2003). Firms whose "
        "leaders invest time in learning a technology are more likely to adopt it.",
    ),
    ("p", "H3: Top management support has a positive effect on AI adoption intention."),
    ("h2", "Competitive pressure"),
    (
        "p",
        "Institutional theory suggests that firms imitate peers to maintain legitimacy (DiMaggio & Powell, 1983). "
        "When competitors or customers start to use AI tools, MSMEs face pressure to follow so that they are not "
        "left behind.",
    ),
    ("p", "H4: Competitive pressure has a positive effect on AI adoption intention."),
    ("p", "Accordingly, four hypotheses are proposed. Figure 1 shows the research model."),
    ("figure", None),
    ("caption", "Figure 1. Research model"),
    ("h1", "Methodology"),
    (
        "p",
        "The study used a cross-sectional survey. The population comprised MSMEs registered in three northern states "
        "of Peninsular Malaysia. Following Krejcie and Morgan (1970), a population of this size requires at least "
        "384 responses for a simple random sample; a power analysis in G*Power (Faul et al., 2007) for four "
        "predictors, a medium effect size and a power of 0.80 indicated a minimum of 85.",
    ),
    (
        "p",
        "Questionnaires were distributed to 450 owner-managers through business associations, and 312 usable "
        "responses were returned, a response rate of 69.3%. Respondents gave informed consent before answering, and "
        "no identifying information was collected.",
    ),
    (
        "p",
        "All items were adapted from established scales and measured on a five-point Likert scale. Relative "
        "advantage and compatibility items came from adoption studies based on the TOE framework, top management "
        "support items from Venkatesh et al. (2003), and adoption intention items from Venkatesh et al. (2012). A "
        "pilot test with 30 owner-managers led to minor wording changes.",
    ),
    (
        "p",
        "Because all variables came from one respondent per firm, procedural remedies recommended by Podsakoff et "
        "al. (2003) were applied, and a full collinearity test was run (Kock, 2015). The data were analysed with "
        "PLS-SEM in SmartPLS 4, following the reporting guidelines of Hair et al. (2019) and Hair et al. (2022).",
    ),
    ("h1", "Results"),
    (
        "p",
        "The measurement model was assessed first. All indicator loadings exceeded 0.70, composite reliability "
        "values ranged from 0.84 to 0.91 and the average variance extracted (AVE) exceeded 0.50 for every construct "
        "(Table 1). Discriminant validity was confirmed with the heterotrait-monotrait ratio of correlations (HTMT), "
        "with all values below 0.85 (Henseler et al., 2015). The Fornell and Larcker (1981) criterion gave the same "
        "conclusion.",
    ),
    ("caption", "Table 1. Measurement model results"),
    (
        "table",
        [
            ["Construct", "Items", "Loadings", "Composite reliability", "AVE"],
            ["Relative advantage", "4", "0.78–0.86", "0.89", "0.67"],
            ["Compatibility", "4", "0.74–0.83", "0.86", "0.61"],
            ["Top management support", "4", "0.80–0.88", "0.91", "0.71"],
            ["Competitive pressure", "3", "0.76–0.84", "0.84", "0.64"],
            ["Adoption intention", "3", "0.82–0.89", "0.90", "0.75"],
        ],
    ),
    (
        "p",
        "Collinearity was not a concern, as every variance inflation factor (VIF) was below 3.3, which also "
        "suggests that common method bias is unlikely (Kock, 2015). The structural model was then tested with "
        "bootstrapping using 5,000 subsamples (n = 312). Table 2 reports the path coefficients.",
    ),
    ("caption", "Table 2. Structural model results"),
    (
        "table",
        [
            ["Hypothesis", "Path", "β", "t-value", "p-value", "Decision"],
            ["H1", "Relative advantage → Adoption intention", "0.31", "5.12", "<0.001", "Supported"],
            ["H2", "Compatibility → Adoption intention", "0.06", "1.02", "0.308", "Not supported"],
            ["H3", "Top management support → Adoption intention", "0.27", "4.40", "<0.001", "Supported"],
            ["H4", "Competitive pressure → Adoption intention", "0.22", "3.65", "<0.001", "Supported"],
        ],
    ),
    (
        "p",
        "Relative advantage (H1), top management support (H3) and competitive pressure (H4) had significant "
        "positive effects on adoption intention, while the effect of compatibility (H2) was not significant. "
        "Together, the four predictors explained 58% of the variance in adoption intention (R² = 0.58).",
    ),
    ("h1", "Discussion"),
    (
        "p",
        "The positive effect of relative advantage supports the view that managers adopt tools whose benefits they "
        "can see (Davis, 1989). The strong role of top management support reflects the central position of "
        "owner-managers in small firms. Competitive pressure also mattered, which is consistent with institutional "
        "explanations of adoption (DiMaggio & Powell, 1983).",
    ),
    (
        "p",
        "Compatibility did not predict adoption intention. One explanation is that current AI tools are offered as "
        "stand-alone web services that require few changes to existing systems, so fit with current processes may "
        "matter less than it did for earlier enterprise systems.",
    ),
    (
        "p",
        "For agencies that support small firms, the results suggest pairing access to AI tools with training for "
        "owner-managers. Programmes that show concrete time savings in tasks such as customer service may be more "
        "persuasive than general awareness campaigns.",
    ),
    (
        "p",
        "The study has limitations. The sample covers one region, the design is cross-sectional and intention may "
        "not lead to actual use. Future studies could follow firms over time and compare sectors.",
    ),
    ("h1", "Conclusion"),
    (
        "p",
        "This study used the TOE framework to explain AI adoption intention among Malaysian MSMEs. Relative "
        "advantage, top management support and competitive pressure explained most of the variance, while "
        "compatibility did not. Support programmes should therefore focus on demonstrating benefits and building "
        "leadership commitment.",
    ),
    ("h1", "Declarations"),
    ("h2", "Funding"),
    ("p", "This research received no specific grant from any funding agency."),
    ("h2", "Conflict of interest"),
    ("p", "The authors declare no conflict of interest."),
    ("h2", "Data availability statement"),
    (
        "p",
        "The data that support the findings of this study are available from the corresponding author on "
        "reasonable request.",
    ),
    ("h2", "Ethics approval"),
    (
        "p",
        "The study was approved by the research ethics committee of the authors' institution. Details are withheld "
        "for blind review.",
    ),
    ("h2", "Informed consent"),
    ("p", "Informed consent was obtained from all respondents."),
    ("h1", "References"),
    *[("p", r) for r in REFERENCES],
]

FAKE_REF = (
    "Halim, R., & Teoh, K. (2019). Digital readiness and cloud accounting adoption among Malaysian "
    "microenterprises. Journal of Asian Small Business Studies, 7(2), 45–61."
)
FREY = (
    "Frey, C. B., & Osborne, M. A. (2017). The future of employment: How susceptible are jobs to "
    "computerisation? Technological Forecasting and Social Change, 114, 254–280. "
    "https://doi.org/10.1016/j.techfore.2016.08.019"
)

PLANTED = [
    Planted(
        "m1-p01",
        "missing_cited_reference",
        "A cited work is missing from the reference list.",
        ["A05.citation_without_reference"],
        [("replace", "once required specialist staff.", "once required specialist staff (Nguyen & Ortiz, 2020).")],
    ),
    Planted(
        "m1-p02",
        "uncited_reference",
        "A reference entry is never cited.",
        ["A05.reference_not_cited"],
        [("insert_after", "Fornell, C., & Larcker", ("p", FREY))],
    ),
    Planted(
        "m1-p03",
        "abstract_over_limit",
        "The abstract exceeds the 250-word limit.",
        ["A02.abstract_over_max"],
        [
            (
                "insert_after",
                "Findings: Relative advantage",
                (
                    "p",
                    "The effect of top management support was stronger in micro firms than in medium-sized firms, "
                    "which suggests that the personal commitment of the owner carries more weight where there are "
                    "fewer layers of management. Competitive pressure was felt most strongly by firms that sell "
                    "through their own websites, where rivals' use of chat assistants and automated product "
                    "descriptions is visible to customers. Firms that had already used cloud accounting software "
                    "reported higher intention to adopt the tools, although this variable was not part of the "
                    "hypothesised model and is reported for information only. These patterns point to differences "
                    "between subgroups that later studies could test with larger samples and multigroup analysis.",
                ),
            )
        ],
    ),
    Planted(
        "m1-p04",
        "structured_heading_missing",
        "The 'Practical implications' heading is missing.",
        ["A03.heading_missing"],
        [("replace", "Practical implications: ", "")],
    ),
    Planted(
        "m1-p05",
        "figure_not_cited",
        "Figure 1 is never mentioned in the text.",
        ["A08.not_cited"],
        [("replace", " Figure 1 shows the research model.", "")],
    ),
    Planted(
        "m1-p06",
        "undefined_acronym",
        "The acronym ERP is never defined.",
        ["A09.undefined"],
        [
            (
                "insert_after",
                "Compatibility refers to the fit",
                ("p", "Many firms in the sample already run ERP software for accounting and stock control."),
            )
        ],
    ),
    Planted(
        "m1-p07",
        "n_mismatch",
        "The abstract says n = 348, the methods and results say 312.",
        ["A10.sample_size_mismatch"],
        [("replace", "data from 312 owner-managers", "data from 348 owner-managers")],
    ),
    Planted(
        "m1-p08",
        "hypothesis_without_argument",
        "H5 is reported in the results but never developed in the literature review.",
        ["A10.hypothesis_label_mismatch"],
        [
            (
                "replace",
                "compatibility (H2) was not significant.",
                "compatibility (H2) was not significant. Perceived cost (H5) had no significant effect either.",
            )
        ],
        note="Rule-based check finds a hypothesis label with no development in the literature review. Judging "
        "whether the argument for a hypothesis is adequate is AI module C4 (Phase 4).",
    ),
    Planted(
        "m1-p09",
        "author_name_double_blind",
        "Author names left under the title of a double-blind manuscript.",
        ["A13.author_name_in_text"],
        [("insert_after", "Artificial Intelligence Adoption among", ("p", "Aminah Rahman and Lim Wei Jie"))],
    ),
    Planted(
        "m1-p10",
        "docx_metadata_author",
        "The .docx core properties contain the author names.",
        ["A13.metadata_identity"],
        [
            ("meta", "author", "Aminah Rahman"),
            ("meta", "last_modified_by", "Lim Wei Jie"),
            ("meta", "company", "Universiti Contoh Malaysia"),
        ],
    ),
    Planted(
        "m1-p11",
        "nonexistent_reference",
        "A cited reference that does not exist (fictional journal).",
        ["B2.not_found"],
        [
            (
                "replace",
                "Evidence on Malaysian MSMEs is limited,",
                "Evidence on Malaysian MSMEs is limited (Halim & Teoh, 2019),",
            ),
            ("insert_after", "Hair, J. F., Risher", ("p", FAKE_REF)),
        ],
        phase=3,
        note="Detected by Crossref and OpenAlex lookup (B2 and B4) in Phase 3.",
    ),
    Planted(
        "m1-p12",
        "stock_phrase",
        "A stock phrase ('sheds light on').",
        ["A12.stock_phrase"],
        [("replace", "This study therefore asks which", "This study sheds light on this gap and asks which")],
    ),
    Planted(
        "m1-p13",
        "spelling_variant",
        "US spelling in a journal that requires UK spelling.",
        ["A11.variant_against_preference"],
        [("replace", "resources inside the organisation and pressure", "resources inside the organization and pressure")],
    ),
    Planted(
        "m1-p14",
        "et_al_misuse",
        "'et al.' used for a two-author work.",
        ["A05.et_al_misuse"],
        [("replace", "The Fornell and Larcker (1981) criterion", "The Fornell et al. (1981) criterion")],
    ),
    Planted(
        "m1-p15",
        "duplicate_sentence",
        "A sentence from the introduction is repeated in the conclusion.",
        ["A14.duplicate_sentence"],
        [
            (
                "replace",
                "building leadership commitment.",
                "building leadership commitment. Owner-managers often lack time to assess new tools, and many firms "
                "depend on a few staff who already carry several roles.",
            )
        ],
    ),
]

SPEC = Spec(
    id="m1_quant_en",
    title=TITLE,
    language="en",
    article_type="quantitative",
    profile="journal_a",
    author_names=["Aminah Rahman", "Lim Wei Jie"],
    blocks=BLOCKS,
    planted=PLANTED,
)
