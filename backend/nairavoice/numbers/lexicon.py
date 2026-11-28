"""Number vocabularies.

English and Nigerian Pidgin share one place value grammar ("two thousand five
hundred"). Hausa, Igbo and modern Yoruba money talk put the scale word first
and the multiplier after it ("dubu biyu" is a thousand times two). That second
grammar is driven entirely by the tables below.

STATUS: the Hausa, Igbo and Yoruba tables are checked against published
references (sources below) but not yet reviewed by native speakers, which
must happen before any of those languages is claimed in a demo (see
docs/languages.md).
"""

from dataclasses import dataclass, field

ENGLISH_UNITS: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "a": 1,
    "an": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
ENGLISH_TENS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fourty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
ENGLISH_SCALES: dict[str, int] = {
    "hundred": 100,
    "thousand": 1_000,
    "k": 1_000,
    "grand": 1_000,
    "million": 1_000_000,
    "m": 1_000_000,
    "milli": 1_000_000,
}
ENGLISH_CONNECTORS = frozenset({"and"})
ENGLISH_HALF = "half"
# Words that may only start a number when a scale follows ("a thousand").
ENGLISH_ARTICLES = frozenset({"a", "an"})


@dataclass(frozen=True)
class ScaleFirstLexicon:
    """Vocabulary for languages that say the scale before its multiplier."""

    code: str
    units: dict[str, int]
    scales: dict[str, int]
    # Join terms at the top level: "dubu biyu DA dari biyar".
    outer_connectors: frozenset[str] = field(default_factory=frozenset)
    # Join parts of one multiplier: "goma SHA biyar" is fifteen.
    inner_connectors: frozenset[str] = field(default_factory=frozenset)

    def is_number_word(self, word: str) -> bool:
        return word in self.units or word in self.scales


# Sources, read 28 Nov 2026: Wikipedia "Yoruba numerals"; languagesandnumbers.com
# pages for Hausa and Igbo. Spellings are kept with diacritics removed, as the
# parser strips them. Common variants seen in speech recognition output are
# kept alongside the published forms.

HAUSA = ScaleFirstLexicon(
    code="ha",
    units={
        "sifiri": 0,
        "daya": 1,
        "biyu": 2,
        "uku": 3,
        "hudu": 4,
        "biyar": 5,
        "shida": 6,
        "shidda": 6,
        "bakwai": 7,
        "takwas": 8,
        "tara": 9,
        "goma": 10,
        "ashirin": 20,
        "talatin": 30,
        "arbain": 40,
        "hamsin": 50,
        "sittin": 60,
        "sabain": 70,
        "tamanin": 80,
        "tisin": 90,
        "casain": 90,
        "metan": 200,
    },
    scales={"dari": 100, "dubu": 1_000, "miliyan": 1_000_000},
    # "ashirin da daya" is 21; "dubu biyu da dari biyar" is 2,500.
    outer_connectors=frozenset({"da"}),
    # "goma sha biyar" is 15.
    inner_connectors=frozenset({"sha"}),
)

IGBO = ScaleFirstLexicon(
    code="ig",
    units={
        "otu": 1,
        "abuo": 2,
        "ato": 3,
        "ano": 4,
        "ise": 5,
        "isii": 6,
        "asaa": 7,
        "asato": 8,
        "itoolu": 9,
        "iteghete": 9,
        "eteghiete": 9,
    },
    scales={"iri": 10, "nnari": 100, "nari": 100, "puku": 1_000, "nde": 1_000_000},
    # Every group is joined with "na": "puku na nnari abuo na iri ato na ano" is 1,234.
    outer_connectors=frozenset({"na"}),
)

# Yoruba has a traditional vigesimal system and newer decimal forms for
# thousands ("egberun meji", thousand twice). Money talk mixes both, so both
# are listed. Subtractive compounds above 20 ("aarunun dinlogoji", 35) are not
# parsed yet; most speakers switch to English numbers for those.
YORUBA = ScaleFirstLexicon(
    code="yo",
    units={
        "kan": 1,
        "okan": 1,
        "ookan": 1,
        "eni": 1,
        "meji": 2,
        "eji": 2,
        "eeji": 2,
        "meta": 3,
        "eta": 3,
        "eeta": 3,
        "merin": 4,
        "erin": 4,
        "eerin": 4,
        "marun": 5,
        "marunun": 5,
        "arun": 5,
        "aarun": 5,
        "aarunun": 5,
        "mefa": 6,
        "efa": 6,
        "eefa": 6,
        "meje": 7,
        "eje": 7,
        "eeje": 7,
        "mejo": 8,
        "ejo": 8,
        "eejo": 8,
        "mesan": 9,
        "esan": 9,
        "eesan": 9,
        "eesanan": 9,
        "mewa": 10,
        "mewaa": 10,
        "ewa": 10,
        "eewa": 10,
        "eewaa": 10,
        "okanla": 11,
        "mokanla": 11,
        "ejila": 12,
        "mejila": 12,
        "etala": 13,
        "metala": 13,
        "erinla": 14,
        "merinla": 14,
        "eedogun": 15,
        "meedogun": 15,
        "erindinlogun": 16,
        "merindinlogun": 16,
        "etadinlogun": 17,
        "metadinlogun": 17,
        "ejidinlogun": 18,
        "mejidinlogun": 18,
        "okandinlogun": 19,
        "mokandinlogun": 19,
        "ogun": 20,
        "okoo": 20,
        "eedogbon": 25,
        "ogbon": 30,
        "ogoji": 40,
        "aadota": 50,
        "ogota": 60,
        "aadorin": 70,
        "ogorin": 80,
        "aadorun": 90,
        "aadorunun": 90,
        "igba": 200,
        "oodurun": 300,
        "irinwo": 400,
        "oodegbeta": 500,
        "eedegbeta": 500,
        "egbeta": 600,
        "oodegberin": 700,
        "eedegberin": 700,
        "egberin": 800,
        "eedegberun": 900,
        "egbewa": 2_000,
        "egbaa": 2_000,
        "egbaaji": 4_000,
        "egbaata": 6_000,
        "egbaarin": 8_000,
        "egbaarunun": 10_000,
        "egbeegberun": 1_000_000,
    },
    # "oke kan" is 20,000 (one bag); "oke marun" is 100,000.
    scales={
        "ogorun": 100,
        "ogorunun": 100,
        "egberun": 1_000,
        "oke": 20_000,
        "milionu": 1_000_000,
    },
    outer_connectors=frozenset({"ati", "le"}),
)

SCALE_FIRST_LEXICONS: dict[str, ScaleFirstLexicon] = {
    lex.code: lex for lex in (HAUSA, IGBO, YORUBA)
}
