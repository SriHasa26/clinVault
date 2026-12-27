"""Map a medication to generic ingredient names.

A reviewed list, not a guess: a drug that matches nothing gets no ingredient and
is flagged. Matching uses whole words from the drug description only; the reason
for prescribing is never used.
"""

import re

# Single-ingredient metformin products, names confirmed with RxNav (28 Dec 2026).
RXNORM_CODES: dict[str, tuple[str, ...]] = {
    "860975": ("metformin",),  # 500 MG extended release tablet
    "861007": ("metformin",),  # 500 MG tablet
    "861010": ("metformin",),  # 850 MG tablet
    "861004": ("metformin",),  # 1000 MG tablet
}

GENERIC_NAMES = """
abemaciclib|acetaminophen|albuterol|alendronic acid|alfentanil|allopurinol|alogliptin|alteplase
amiodarone|amlodipine|amoxicillin|ampicillin|aspirin|astemizole|atenolol|atomoxetine|atorvastatin
atropine|calcium carbonate|canagliflozin|captopril|carbamazepine|carvedilol|cefaclor|cefuroxime
cetirizine|chlorpheniramine|cholecalciferol|ciprofloxacin|cisplatin|clavulanate|clonazepam
clopidogrel|colchicine|cyclophosphamide|cyclosporine|dapagliflozin|desflurane|dextromethorphan
diazepam|dienogest|digoxin|diphenhydramine|docetaxel|donepezil|doxorubicin|doxycycline
doxylamine|drospirenone|duloxetine|empagliflozin|epinephrine|epirubicin|epoetin alfa
ertugliflozin|estradiol valerate|ethinyl estradiol|etonogestrel|etoposide|exemestane|fentanyl
ferrous sulfate|fexofenadine|fluoxetine|fluticasone|fulvestrant|furosemide|gabapentin
galantamine|glipizide|glyburide|heparin|hyaluronidase|hydrochlorothiazide|hydrocodone
hydrocortisone|ibuprofen|isoflurane|leucovorin|letrozole|leuprolide|levonorgestrel
levothyroxine|linagliptin|liraglutide|lisinopril|loratadine|losartan|lovastatin
medroxyprogesterone|memantine|meperidine|mestranol|metformin|methotrexate|methylphenidate
metoprolol|midazolam|milnacipran|morphine|naproxen|neratinib|nicotine|nitrofurantoin
nitroglycerin|norelgestromin|norethindrone|norethynodrel|norgestimate|omeprazole|ondansetron
oxaliplatin|oxycodone|paclitaxel|palbociclib|pancreatin|phenazopyridine|pioglitazone
piperacillin|pravastatin|prednisolone|prednisone|pregabalin|propofol|remifentanil|repaglinide
ribociclib|rocuronium|rosiglitazone|rosuvastatin|sacubitril|salmeterol|saxagliptin|sertraline
simvastatin|sitagliptin|sodium chloride|sufentanil|tacrine|tamoxifen|tazobactam|terfenadine
tramadol|trastuzumab|valsartan|verapamil|warfarin|zoledronic acid
""".replace("\n", "|").strip("|").split("|")

# Names that need more than "these words in this order".
SPECIAL_PATTERNS: dict[str, str] = {
    "dornase alfa": r"\bdornase\s+alfa\b",
    "insulin isophane": r"\bisophane\b",
    "insulin regular": r"\bregular\s+insulin\b",
    "insulin lispro": r"\binsulin\s+lispro\b",
    "insulin glargine": r"\binsulin\s+glargine\b",
    "insulin detemir": r"\binsulin\s+detemir\b",
    "insulin aspart": r"\binsulin\s+aspart\b",
    "penicillin g": r"\bpenicillin\s+g\b",
    "penicillin v": r"\bpenicillin\s+v\b",
    "vitamin b12": r"\bvitamin\s+b\s*12\b",
    "vitamin k": r"\bvitamin\s+k\b",
}

# Brand or pack names whose description may not name the ingredient.
_PILL = ("ethinyl estradiol",)
BRANDS: dict[str, tuple[str, ...]] = {
    "camila": ("norethindrone",), "errin": ("norethindrone",), "jolivette": ("norethindrone",),
    "estrostep": ("norethindrone", *_PILL), "norinyl": ("norethindrone", "mestranol"),
    "levora": ("levonorgestrel", *_PILL), "seasonique": ("levonorgestrel", *_PILL),
    "trinessa": ("norgestimate", *_PILL), "ortho tri-cyclen": ("norgestimate", *_PILL),
    "yaz": ("drospirenone", *_PILL), "natazia": ("estradiol valerate", "dienogest"),
    "nuvaring": ("etonogestrel", *_PILL), "mirena": ("levonorgestrel",),
    "kyleena": ("levonorgestrel",), "liletta": ("levonorgestrel",),
    "verzenio": ("abemaciclib",), "pulmozyme": ("dornase alfa",),
    # Metformin brands. Confirmed with RxNav:
    "glucophage": ("metformin",), "glumetza": ("metformin",), "riomet": ("metformin",),
    "janumet": ("metformin", "sitagliptin"), "jentadueto": ("metformin", "linagliptin"),
    "kombiglyze": ("metformin", "saxagliptin"), "synjardy": ("metformin", "empagliflozin"),
    "xigduo": ("metformin", "dapagliflozin"), "invokamet": ("metformin", "canagliflozin"),
    "segluromet": ("metformin", "ertugliflozin"), "kazano": ("metformin", "alogliptin"),
    "trijardy": ("metformin", "empagliflozin", "linagliptin"),
    # Older brands from product labelling; RxNav returned no match for the name alone.
    "fortamet": ("metformin",), "actoplus": ("metformin", "pioglitazone"),
    "prandimet": ("metformin", "repaglinide"), "glucovance": ("metformin", "glyburide"),
    "metaglip": ("metformin", "glipizide"), "avandamet": ("metformin", "rosiglitazone"),
}


def _words(name: str) -> str:
    return r"\b" + r"\s+".join(map(re.escape, name.split())) + r"\b"


_PATTERNS: list[tuple[re.Pattern[str], tuple[str, ...]]] = [
    (re.compile(SPECIAL_PATTERNS.get(name, _words(name)), re.IGNORECASE), (name,))
    for name in {*GENERIC_NAMES, *SPECIAL_PATTERNS}
] + [(re.compile(_words(brand), re.IGNORECASE), names) for brand, names in BRANDS.items()]


def ingredients_for(code: str | None, description: str | None) -> tuple[str, ...]:
    """Return the sorted generic ingredients for one code and description."""
    found = set(RXNORM_CODES.get(code or "", ()))
    for pattern, names in _PATTERNS:
        if pattern.search(description or ""):
            found.update(names)
    return tuple(sorted(found))
