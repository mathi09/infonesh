"""M2: English conceptual paper (synthetic). Target: Journal B (fictional, numbered Vancouver citations, US spelling,
double-blind)."""

from tests.fixtures.build_fixtures import Planted, Spec

TITLE = "Generative AI as a Co-founder: A Conceptual Model of Opportunity Recognition in Digital Start-ups"

REFERENCES = [
    "1. Shane S, Venkataraman S. The promise of entrepreneurship as a field of research. Acad Manage Rev. "
    "2000;25(1):217-26. doi:10.5465/amr.2000.2791611",
    "2. Frey CB, Osborne MA. The future of employment: how susceptible are jobs to computerisation? Technol Forecast "
    "Soc Change. 2017;114:254-80. doi:10.1016/j.techfore.2016.08.019",
    "3. Rogers EM. Diffusion of innovations. 5th ed. New York: Free Press; 2003.",
    "4. Davis FD. Perceived usefulness, perceived ease of use, and user acceptance of information technology. MIS Q. "
    "1989;13(3):319-40. doi:10.2307/249008",
    "5. Venkatesh V, Morris MG, Davis GB, Davis FD. User acceptance of information technology: toward a unified "
    "view. MIS Q. 2003;27(3):425-78. doi:10.2307/30036540",
    "6. Barney J. Firm resources and sustained competitive advantage. J Manage. 1991;17(1):99-120. "
    "doi:10.1177/014920639101700108",
    "7. Teece DJ, Pisano G, Shuen A. Dynamic capabilities and strategic management. Strateg Manag J. "
    "1997;18(7):509-33. doi:10.1002/(SICI)1097-0266(199708)18:7<509::AID-SMJ882>3.0.CO;2-Z",
    "8. Dwivedi YK, Hughes L, Ismagilova E, Aarts G, Coombs C, Crick T, et al. Artificial intelligence (AI): "
    "multidisciplinary perspectives on emerging challenges, opportunities, and agenda for research, practice and "
    "policy. Int J Inf Manage. 2021;57:101994. doi:10.1016/j.ijinfomgt.2019.08.002",
    "9. Ries E. The lean startup. New York: Crown Business; 2011.",
    "10. Tornatzky LG, Fleischer M. The processes of technological innovation. Lexington (MA): Lexington Books; 1990.",
    "11. Braun V, Clarke V. Using thematic analysis in psychology. Qual Res Psychol. 2006;3(2):77-101. "
    "doi:10.1191/1478088706qp063oa",
    "12. Hair JF, Risher JJ, Sarstedt M, Ringle CM. When to use and how to report the results of PLS-SEM. Eur Bus "
    "Rev. 2019;31(1):2-24. doi:10.1108/EBR-11-2018-0203",
]

BLOCKS = [
    ("title", TITLE),
    ("h1", "Abstract"),
    (
        "p",
        "Generative artificial intelligence (AI) tools can now draft business plans, test product ideas and "
        "simulate customer responses. This paper develops a conceptual model that explains how such tools change "
        "opportunity recognition in digital start-ups. Drawing on the resource-based view and research on "
        "entrepreneurial cognition, the paper proposes that generative AI widens the search for opportunities, "
        "speeds up early testing and shifts the founder's role from producing ideas to judging them. The model "
        "identifies founder digital literacy and access to proprietary data as conditions that shape these effects. "
        "Four propositions are offered for empirical testing, together with implications for entrepreneurship "
        "education and for policies that support new ventures in emerging economies such as Malaysia.",
    ),
    ("p", "Keywords: Generative AI; Opportunity recognition; Digital entrepreneurship; Start-ups; Conceptual model"),
    ("h1", "Introduction"),
    (
        "p",
        "Opportunity recognition sits at the start of every entrepreneurial process [1]. Founders notice gaps in "
        "markets, combine knowledge in new ways and judge whether an idea can become a viable business. These "
        "activities have long depended on the founder's prior knowledge, networks and time.",
    ),
    (
        "p",
        "Generative artificial intelligence (AI) changes the cost of these activities. A founder can ask a language "
        "model to list unmet needs in a sector, draft several business models and produce simulated customer "
        "feedback within an hour [2]. Small and medium-sized enterprises (SMEs) and start-ups in emerging economies "
        "can access the same tools as well-funded firms, which may narrow some resource gaps [3].",
    ),
    (
        "p",
        "Research on technology adoption explains why firms take up new tools [4,5], but it says little about how "
        "those tools change the cognitive work of founders. This paper addresses that gap by asking how generative "
        "AI alters opportunity recognition in digital start-ups and under which conditions it helps or harms. It "
        "develops a conceptual model and four propositions, and it closes with implications for research, "
        "education and policy.",
    ),
    ("h1", "Theoretical Background"),
    (
        "p",
        "The resource-based view holds that firms gain advantage from resources that are valuable, rare and hard to "
        "imitate [6]. For new ventures, the founder's knowledge is often the main such resource. Dynamic "
        "capabilities research adds that advantage also depends on the ability to sense and seize opportunities as "
        "conditions change [7].",
    ),
    (
        "p",
        "Research on entrepreneurial cognition shows that founders recognize opportunities by connecting "
        "information about markets, technologies and customer problems [1]. Generative AI can supply much of this "
        "information on demand. It can also produce plausible but wrong content, which means that the founder's "
        "judgment becomes more important as the volume of suggestions grows [8].",
    ),
    ("h1", "Conceptual Framework and Propositions"),
    (
        "p",
        "Figure 1 presents the conceptual model. Generative AI use is the focal input, opportunity recognition "
        "outcomes are the result, and two founder-level conditions moderate the links.",
    ),
    ("figure", None),
    ("caption", "Figure 1. Conceptual model of generative AI use and opportunity recognition"),
    (
        "p",
        "First, generative AI lowers the cost of searching across markets and technologies. Founders who use it can "
        "consider more candidate opportunities than they could by reading and networking alone [2].",
    ),
    ("p", "P1: Generative AI use increases the number of opportunities a founder considers."),
    (
        "p",
        "Second, the tools allow quick, low-cost tests of ideas through simulated customer responses and draft "
        "prototypes. This shortens the time between noticing an idea and deciding whether to pursue it [9].",
    ),
    ("p", "P2: Generative AI use shortens the time from idea to first market test."),
    (
        "p",
        "Third, the founder's role shifts from producing ideas to evaluating them. Founders with strong digital "
        "literacy are better able to question generated content and detect errors [8].",
    ),
    (
        "p",
        "P3: Founder digital literacy strengthens the positive effect of generative AI use on the quality of "
        "opportunities pursued.",
    ),
    (
        "p",
        "Fourth, when every founder can access the same public models, advantage moves to resources that others "
        "cannot copy, such as proprietary customer data [6,7].",
    ),
    (
        "p",
        "P4: Access to proprietary data strengthens the positive effect of generative AI use on the novelty of "
        "opportunities pursued.",
    ),
    ("p", "Table 1 summarizes the propositions and suggests how each could be tested."),
    ("caption", "Table 1. Propositions and suggested empirical tests"),
    (
        "table",
        [
            ["Proposition", "Outcome", "Suggested test"],
            ["P1", "Number of opportunities considered", "Experiment with founders"],
            ["P2", "Time to first market test", "Longitudinal survey"],
            ["P3", "Quality of opportunities pursued", "Expert ratings"],
            ["P4", "Novelty of opportunities pursued", "Expert ratings"],
        ],
    ),
    ("h1", "Discussion"),
    (
        "p",
        "The model extends adoption research by moving from the decision to use a tool to the effects of use on "
        "entrepreneurial judgment [4,5]. It also qualifies optimistic accounts of generative AI as a leveler of "
        "resources: if access to the tools becomes universal, advantage shifts to complementary resources such as "
        "data and expertise [6].",
    ),
    (
        "p",
        "For educators, the model implies that entrepreneurship courses should teach students to evaluate generated "
        "ideas, not only to generate them. For policy makers in emerging economies, support for SMEs could combine "
        "access to AI tools with training in data management and critical evaluation [3,10].",
    ),
    (
        "p",
        "Empirical work could test the propositions with experiments, surveys of founders or case studies of "
        "start-ups that use generative AI in early product decisions [11,12].",
    ),
    ("h1", "Conclusion"),
    (
        "p",
        "Generative AI changes how founders search for and test opportunities. This paper offered a conceptual "
        "model and four propositions that link generative AI use to opportunity recognition and identify two "
        "conditions under which the benefits are larger. Testing these propositions would show whether the tools "
        "widen access to entrepreneurship or reinforce existing advantages.",
    ),
    ("h1", "Declarations"),
    ("h2", "Funding"),
    ("p", "This research received no specific grant from any funding agency."),
    ("h2", "Declaration of competing interest"),
    ("p", "The authors declare no competing interests."),
    ("h2", "Data availability"),
    ("p", "No data were generated or analyzed in this conceptual study."),
    ("h2", "Author contributions"),
    ("p", "Conceptualization: Author 1. Writing, original draft: Author 1. Writing, review and editing: Author 2."),
    ("h2", "Declaration of generative AI"),
    ("p", "During the preparation of this work the authors did not use generative AI tools to write the text."),
    ("h1", "References"),
    *[("p", r) for r in REFERENCES],
]

PLANTED = [
    Planted(
        "m2-p01",
        "missing_declaration",
        "The data availability statement is missing.",
        ["A04.declaration_missing.data_availability"],
        [("delete", "No data were generated"), ("delete", "Data availability")],
    ),
    Planted(
        "m2-p02",
        "missing_section",
        "The conclusion has a heading the system cannot map to a conclusion.",
        ["A01.expected_section_missing"],
        [("replace", "Conclusion", "Closing Thoughts")],
    ),
    Planted(
        "m2-p03",
        "self_identifying_phrase",
        "A self-identifying phrase in a double-blind manuscript.",
        ["A13.self_identifying_phrase"],
        [
            (
                "replace",
                "Research on entrepreneurial cognition shows",
                "Our previous study and research on entrepreneurial cognition show",
            )
        ],
    ),
    Planted(
        "m2-p04",
        "grant_number",
        "A grant number in a double-blind manuscript.",
        ["A13.grant_number"],
        [
            (
                "replace",
                "This research received no specific grant from any funding agency.",
                "This research was funded by the Fundamental Research Grant Scheme, grant no. FRGS/1/2024/SS01/UCM/02/3.",
            )
        ],
    ),
    Planted(
        "m2-p05",
        "citation_order",
        "Numbered citations are not in order of first appearance.",
        ["A06.order_citation_sequence"],
        [("replace", "every entrepreneurial process [1].", "every entrepreneurial process [2].")],
    ),
    Planted(
        "m2-p06",
        "missing_cited_reference",
        "Citation [13] has no entry in the 12-item reference list.",
        ["A05.citation_without_reference"],
        [("replace", "[11,12]", "[11-13]")],
    ),
    Planted(
        "m2-p07",
        "acronym_defined_twice",
        "SMEs is defined twice in the main text.",
        ["A09.defined_twice"],
        [("replace", "support for SMEs could", "support for small and medium-sized enterprises (SMEs) could")],
    ),
    Planted(
        "m2-p08",
        "em_dash_density",
        "Heavy use of em dashes.",
        ["A12.em_dash_density"],
        [
            (
                "replace",
                "Generative AI changes how founders search for and test opportunities.",
                "Generative AI changes how founders search for \u2014 and test \u2014 opportunities \u2014 quickly "
                "\u2014 cheaply \u2014 and at scale \u2014 for better or worse.",
            )
        ],
    ),
    Planted(
        "m2-p09",
        "spelling_variant",
        "UK spelling in a journal that requires US spelling.",
        ["A11.variant_against_preference"],
        [("replace", "Table 1 summarizes", "Table 1 summarises")],
    ),
    Planted(
        "m2-p10",
        "missing_figure",
        "The text refers to a Figure 2 that does not exist.",
        ["A08.cited_missing"],
        [
            (
                "replace",
                "Figure 1 presents the conceptual model.",
                "Figure 1 presents the conceptual model, and Figure 2 lists the boundary conditions.",
            )
        ],
    ),
]

SPEC = Spec(
    id="m2_conceptual_en",
    title=TITLE,
    language="en",
    article_type="conceptual",
    profile="journal_b",
    author_names=["Nurul Huda Ismail", "Daniel Tan"],
    blocks=BLOCKS,
    planted=PLANTED,
)
