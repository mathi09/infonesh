"""M3: Bahasa Melayu quantitative paper (synthetic). Target: Journal C (fictional Malaysian OJS-style journal, APA 7,
double-blind). English terms are written in italics with <i>...</i>."""

from tests.fixtures.build_fixtures import Planted, Spec

TITLE = (
    "Faktor yang Mempengaruhi Niat Menggunakan Dompet Elektronik dalam kalangan Peniaga Kecil di Utara Semenanjung Malaysia"
)

REFERENCES = [
    "Ajzen, I. (1991). The theory of planned behavior. Organizational Behavior and Human Decision Processes, 50(2), "
    "179–211. https://doi.org/10.1016/0749-5978(91)90020-T",
    "Davis, F. D. (1989). Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
    "MIS Quarterly, 13(3), 319–340. https://doi.org/10.2307/249008",
    "Fornell, C., & Larcker, D. F. (1981). Evaluating structural equation models with unobservable variables and "
    "measurement error. Journal of Marketing Research, 18(1), 39–50. https://doi.org/10.1177/002224378101800104",
    "Hair, J. F., Risher, J. J., Sarstedt, M., & Ringle, C. M. (2019). When to use and how to report the results of "
    "PLS-SEM. European Business Review, 31(1), 2–24. https://doi.org/10.1108/EBR-11-2018-0203",
    "Henseler, J., Ringle, C. M., & Sarstedt, M. (2015). A new criterion for assessing discriminant validity in "
    "variance-based structural equation modeling. Journal of the Academy of Marketing Science, 43(1), 115–135. "
    "https://doi.org/10.1007/s11747-014-0403-8",
    "Krejcie, R. V., & Morgan, D. W. (1970). Determining sample size for research activities. Educational and "
    "Psychological Measurement, 30(3), 607–610. https://doi.org/10.1177/001316447003000308",
    "Venkatesh, V., Morris, M. G., Davis, G. B., & Davis, F. D. (2003). User acceptance of information technology: "
    "Toward a unified view. MIS Quarterly, 27(3), 425–478. https://doi.org/10.2307/30036540",
    "Venkatesh, V., Thong, J. Y. L., & Xu, X. (2012). Consumer acceptance and use of information technology: "
    "Extending the unified theory of acceptance and use of technology. MIS Quarterly, 36(1), 157–178. "
    "https://doi.org/10.2307/41410412",
]

BLOCKS = [
    ("title", TITLE),
    ("h1", "Abstrak"),
    (
        "p",
        "Kajian ini meneliti faktor yang mempengaruhi niat peniaga kecil untuk menggunakan dompet elektronik "
        "(<i>e-wallet</i>) dalam urusan jual beli harian. Model kajian dibina berdasarkan teori penerimaan dan "
        "penggunaan teknologi bersepadu 2 (UTAUT2). Data dikumpul melalui soal selidik daripada seramai 384 peniaga "
        "kecil di utara Semenanjung Malaysia dan dianalisis menggunakan <i>partial least squares structural "
        "equation modelling</i> (PLS-SEM). Dapatan menunjukkan bahawa jangkaan prestasi, pengaruh sosial dan "
        "keadaan yang memudahkan mempengaruhi niat penggunaan secara positif, manakala jangkaan usaha tidak "
        "signifikan. Kajian ini menyumbang kepada literatur penerimaan teknologi dalam konteks perniagaan mikro dan "
        "mencadangkan langkah praktikal kepada agensi yang membantu peniaga kecil.",
    ),
    ("p", "Kata kunci: Dompet elektronik; UTAUT2; Peniaga kecil; Niat penggunaan; PLS-SEM"),
    ("h1", "Pengenalan"),
    (
        "p",
        "Penggunaan dompet elektronik (<i>e-wallet</i>) dalam urusan pembayaran harian semakin meluas di Malaysia. "
        "Pengguna kini boleh membayar di gerai makanan, pasar malam dan kedai runcit dengan mengimbas kod pada "
        "telefon pintar.",
    ),
    (
        "p",
        "Walaupun demikian, tahap penerimaan dalam kalangan peniaga kecil masih tidak sekata. Sebahagian peniaga "
        "bimbang tentang caj transaksi, kelewatan penyelesaian dana dan keselamatan akaun. Kajian terdahulu tentang "
        "penerimaan teknologi lebih banyak memberi tumpuan kepada pengguna individu (Davis, 1989; Venkatesh et al., "
        "2012) berbanding peniaga yang menerima bayaran.",
    ),
    (
        "p",
        "Kajian ini menggunakan teori penerimaan dan penggunaan teknologi bersepadu 2 (UTAUT2) yang dibangunkan "
        "oleh Venkatesh et al. (2012) untuk menjelaskan niat peniaga kecil menggunakan dompet elektronik. Objektif "
        "kajian adalah untuk mengenal pasti faktor yang mempengaruhi niat tersebut dan menilai kekuatan pengaruh "
        "setiap faktor.",
    ),
    ("h1", "Sorotan Literatur"),
    (
        "p",
        "UTAUT2 melanjutkan teori asal yang dibangunkan oleh Venkatesh et al. (2003) dengan menambah konstruk yang "
        "berkaitan dengan konteks pengguna (Venkatesh et al., 2012). Dalam kajian ini, empat konstruk utama "
        "digunakan, iaitu jangkaan prestasi, jangkaan usaha, pengaruh sosial dan keadaan yang memudahkan.",
    ),
    ("h2", "Jangkaan prestasi"),
    (
        "p",
        "Jangkaan prestasi (<i>performance expectancy</i>) merujuk kepada sejauh mana peniaga percaya bahawa "
        "dompet elektronik dapat meningkatkan kecekapan perniagaan mereka. Peniaga yang melihat manfaat seperti "
        "urus niaga yang lebih pantas dan rekod jualan yang lebih tersusun lebih cenderung untuk menggunakannya "
        "(Davis, 1989).",
    ),
    ("p", "H1: Jangkaan prestasi mempunyai kesan positif terhadap niat penggunaan dompet elektronik."),
    ("h2", "Jangkaan usaha"),
    (
        "p",
        "Jangkaan usaha (<i>effort expectancy</i>) ialah tahap kemudahan yang dijangka apabila menggunakan sesuatu "
        "sistem. Aplikasi yang mudah dipasang dan difahami mengurangkan halangan kepada peniaga yang kurang mahir "
        "teknologi (Venkatesh et al., 2003).",
    ),
    ("p", "H2: Jangkaan usaha mempunyai kesan positif terhadap niat penggunaan dompet elektronik."),
    ("h2", "Pengaruh sosial"),
    (
        "p",
        "Pengaruh sosial (<i>social influence</i>) merujuk kepada tekanan daripada pelanggan, rakan peniaga dan "
        "keluarga. Apabila pelanggan kerap bertanya sama ada pembayaran elektronik diterima, peniaga mungkin "
        "merasakan keperluan untuk menyesuaikan diri (Ajzen, 1991).",
    ),
    ("p", "H3: Pengaruh sosial mempunyai kesan positif terhadap niat penggunaan dompet elektronik."),
    ("h2", "Keadaan yang memudahkan"),
    (
        "p",
        "Keadaan yang memudahkan (<i>facilitating conditions</i>) merangkumi sumber dan sokongan yang tersedia, "
        "seperti akses internet yang stabil dan bantuan daripada penyedia perkhidmatan (Venkatesh et al., 2012).",
    ),
    ("p", "H4: Keadaan yang memudahkan mempunyai kesan positif terhadap niat penggunaan dompet elektronik."),
    ("p", "Oleh itu, empat hipotesis telah dibentuk dalam kajian ini."),
    ("h1", "Metodologi"),
    (
        "p",
        "Kajian ini menggunakan reka bentuk keratan rentas (<i>cross-sectional</i>). Populasi kajian ialah peniaga "
        "kecil yang berdaftar dengan pihak berkuasa tempatan di tiga negeri utara Semenanjung Malaysia. "
        "Berdasarkan jadual Krejcie dan Morgan (1970), saiz sampel minimum yang diperlukan ialah 384 orang.",
    ),
    (
        "p",
        "Sebanyak 450 soal selidik telah diedarkan secara bersemuka dan dalam talian (<i>online</i>), dan 384 soal "
        "selidik yang lengkap telah dikembalikan. Kadar maklum balas ialah 85.3%. Responden memberikan persetujuan "
        "termaklum sebelum menjawab soal selidik.",
    ),
    (
        "p",
        "Item soal selidik diadaptasi daripada Venkatesh et al. (2012) dan diukur menggunakan skala Likert lima "
        "mata. Data dianalisis menggunakan PLS-SEM melalui perisian SmartPLS 4 mengikut garis panduan Hair et al. "
        "(2019).",
    ),
    ("h1", "Dapatan Kajian"),
    (
        "p",
        "Model pengukuran dinilai terlebih dahulu. Semua nilai muatan item melebihi 0.70 dan nilai <i>average "
        "variance extracted</i> (AVE) bagi setiap konstruk melebihi 0.50 (Fornell & Larcker, 1981). Kesahan "
        "diskriminan disahkan menggunakan kriteria nisbah heterotrait-monotrait (HTMT) dengan semua nilai di bawah "
        "0.85 (Henseler et al., 2015). Keputusan model pengukuran dipaparkan dalam Jadual 1.",
    ),
    ("caption", "Jadual 1. Keputusan model pengukuran"),
    (
        "table",
        [
            ["Konstruk", "Bilangan item", "Muatan", "AVE"],
            ["Jangkaan prestasi", "4", "0.76–0.88", "0.68"],
            ["Jangkaan usaha", "4", "0.72–0.85", "0.62"],
            ["Pengaruh sosial", "3", "0.79–0.87", "0.70"],
            ["Keadaan yang memudahkan", "4", "0.74–0.86", "0.65"],
            ["Niat penggunaan", "3", "0.83–0.90", "0.76"],
        ],
    ),
    (
        "p",
        "Model struktur kemudiannya diuji menggunakan prosedur <i>bootstrapping</i> dengan 5,000 subsampel "
        "(n = 384). Keputusan pengujian hipotesis ditunjukkan dalam Jadual 2.",
    ),
    ("caption", "Jadual 2. Keputusan pengujian hipotesis"),
    (
        "table",
        [
            ["Hipotesis", "Laluan", "β", "Nilai t", "Keputusan"],
            ["H1", "Jangkaan prestasi → Niat", "0.34", "5.80", "Disokong"],
            ["H2", "Jangkaan usaha → Niat", "0.05", "0.91", "Tidak disokong"],
            ["H3", "Pengaruh sosial → Niat", "0.21", "3.47", "Disokong"],
            ["H4", "Keadaan yang memudahkan → Niat", "0.29", "4.95", "Disokong"],
        ],
    ),
    (
        "p",
        "Jangkaan prestasi (H1), pengaruh sosial (H3) dan keadaan yang memudahkan (H4) mempunyai kesan positif yang "
        "signifikan terhadap niat penggunaan, manakala jangkaan usaha (H2) tidak signifikan. Keempat-empat konstruk "
        "menjelaskan 54% varians dalam niat penggunaan (R² = 0.54).",
    ),
    ("h1", "Perbincangan"),
    (
        "p",
        "Dapatan ini selari dengan kajian terdahulu yang menunjukkan bahawa manfaat yang dilihat merupakan pendorong "
        "utama penerimaan teknologi (Davis, 1989; Venkatesh et al., 2012). Jangkaan usaha tidak signifikan, mungkin "
        "kerana kebanyakan aplikasi dompet elektronik kini mudah digunakan dan peniaga telah biasa menggunakan "
        "telefon pintar.",
    ),
    (
        "p",
        "Pengaruh sosial yang signifikan menunjukkan bahawa permintaan pelanggan mendorong peniaga untuk menerima "
        "pembayaran elektronik. Oleh itu, agensi kerajaan dan penyedia perkhidmatan boleh menggalakkan penerimaan "
        "dengan menonjolkan pilihan pelanggan dan menyediakan bantuan teknikal di lokasi perniagaan.",
    ),
    (
        "p",
        "Kajian ini mempunyai beberapa batasan. Sampel terhad kepada tiga negeri dan reka bentuk keratan rentas "
        "tidak dapat menunjukkan perubahan tingkah laku dari semasa ke semasa. Kajian akan datang boleh menggunakan "
        "reka bentuk longitudinal dan membandingkan peniaga di bandar dengan peniaga di luar bandar.",
    ),
    ("h1", "Kesimpulan"),
    (
        "p",
        "Kajian ini mendapati bahawa jangkaan prestasi, pengaruh sosial dan keadaan yang memudahkan merupakan "
        "faktor penting dalam niat peniaga kecil untuk menggunakan dompet elektronik. Usaha untuk meningkatkan "
        "penerimaan perlu memberi tumpuan kepada manfaat yang jelas dan sokongan yang mencukupi.",
    ),
    ("h1", "Pengisytiharan"),
    ("h2", "Pembiayaan"),
    ("p", "Kajian ini tidak menerima sebarang dana atau geran khusus."),
    ("h2", "Konflik kepentingan"),
    ("p", "Penulis tidak mempunyai sebarang konflik kepentingan."),
    ("h2", "Kelulusan etika"),
    (
        "p",
        "Kajian ini telah mendapat kelulusan jawatankuasa etika penyelidikan di institusi penulis. Butiran tidak "
        "dinyatakan bagi tujuan semakan buta.",
    ),
    ("h2", "Persetujuan termaklum"),
    ("p", "Persetujuan termaklum telah diperoleh daripada semua responden."),
    ("h1", "Rujukan"),
    *[("p", r) for r in REFERENCES],
]

PLANTED = [
    Planted(
        "m3-p01",
        "english_term_not_italic",
        "An English term is not in italics.",
        ["A11.bm_english_not_italic"],
        [("replace", "(<i>online</i>)", "(online)")],
    ),
    Planted(
        "m3-p02",
        "n_mismatch",
        "The abstract says 348 respondents, the methods and results say 384.",
        ["A10.sample_size_mismatch"],
        [("replace", "seramai 384 peniaga", "seramai 348 peniaga")],
    ),
    Planted(
        "m3-p03",
        "stock_phrase",
        "A Bahasa Melayu stock phrase ('dalam era digital ini').",
        ["A12.stock_phrase"],
        [
            (
                "replace",
                "Penggunaan dompet elektronik (<i>e-wallet</i>) dalam urusan pembayaran",
                "Dalam era digital ini, penggunaan dompet elektronik (<i>e-wallet</i>) dalam urusan pembayaran",
            )
        ],
    ),
    Planted(
        "m3-p04",
        "self_identifying_phrase",
        "'kajian kami sebelum ini' in a double-blind manuscript.",
        ["A13.self_identifying_phrase"],
        [
            (
                "replace",
                "Dapatan ini selari dengan kajian terdahulu",
                "Dapatan ini selari dengan kajian kami sebelum ini dan kajian terdahulu",
            )
        ],
    ),
    Planted(
        "m3-p05",
        "table_not_cited",
        "Jadual 2 is never mentioned in the text.",
        ["A08.not_cited"],
        [("replace", " Keputusan pengujian hipotesis ditunjukkan dalam Jadual 2.", "")],
    ),
    Planted(
        "m3-p06",
        "keywords_too_many",
        "Seven keywords where the journal allows five.",
        ["A02.keywords_too_many"],
        [("replace", "Niat penggunaan; PLS-SEM", "Niat penggunaan; PLS-SEM; Pengaruh sosial; Perniagaan mikro")],
    ),
    Planted(
        "m3-p07",
        "et_al_misuse",
        "'dkk.' used for a two-author work.",
        ["A05.et_al_misuse"],
        [("replace", "(Fornell & Larcker, 1981)", "(Fornell dkk., 1981)")],
    ),
    Planted(
        "m3-p08",
        "missing_cited_reference",
        "A cited work is missing from the reference list.",
        ["A05.citation_without_reference"],
        [("replace", "(Ajzen, 1991)", "(Ajzen, 1991; Hassan & Lee, 2021)")],
    ),
    Planted(
        "m3-p09",
        "undefined_acronym",
        "The acronym PKS is never defined.",
        ["A09.undefined"],
        [
            (
                "insert_after",
                "Kajian ini mempunyai beberapa batasan.",
                ("p", "Kajian lanjut juga boleh meneliti peranan PKS dalam rantaian bekalan peniaga kecil."),
            )
        ],
    ),
    Planted(
        "m3-p10",
        "missing_declaration",
        "The ethics approval statement is missing (survey of people).",
        ["A04.declaration_missing.ethics_approval"],
        [("delete", "Kajian ini telah mendapat kelulusan"), ("delete", "Kelulusan etika")],
    ),
]

SPEC = Spec(
    id="m3_quant_ms",
    title=TITLE,
    language="ms",
    article_type="quantitative",
    profile="journal_c",
    author_names=["Siti Aisyah Abdullah", "Muthu Kumar"],
    blocks=BLOCKS,
    planted=PLANTED,
)
