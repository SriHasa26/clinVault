"""Interpret aggregate questions only. No data store, execution or tool access."""
import os
import re
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from clinic.drugs import GENERIC_NAMES, SPECIAL_PATTERNS
from clinic.research import Operator, Query, RESEARCH_QUESTION, Timing


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=480)


class Meaning(BaseModel):
    """The model has no field for a clinical value, identifier, code or answer."""
    model_config = ConfigDict(extra="forbid", strict=True)
    diagnosis: bool
    medication: bool
    age: Literal["minimum", "maximum", "exact", "range", "none"]
    operator: Operator | None
    timing: Timing


# Reviewed aliases for the Studio directory. Never infer a code from free text.
DIAGNOSES = {
    "type 2 diabetes": RESEARCH_QUESTION.diagnoses[0],
    "prediabetes": "15777000",
    "hypertension": "59621000",
}
LABS = {
    "hba1c": (RESEARCH_QUESTION.labs[0].code, "%"),
    "total cholesterol": ("2093-3", "mg/dL"),
    "ldl cholesterol": ("18262-6", "mg/dL"),
    "hdl cholesterol": ("2085-9", "mg/dL"),
}
DRUGS = set(GENERIC_NAMES) | set(SPECIAL_PATTERNS)
OPS = {
    "greater than or equal to": "ge", "at least": "ge", ">=": "ge",
    "less than or equal to": "le", "at most": "le", "<=": "le",
    "above": "gt", "over": "gt", "greater than": "gt", "more than": "gt", ">": "gt",
    "below": "lt", "less than": "lt", "under": "lt", "<": "lt",
    "equal to": "eq", "equals": "eq", "=": "eq",
}
TIMES = {"before": "before_first_use", "after": "after_first_use",
         "on or after": "on_or_after_first_use", "at any time": "any_time"}
# Only these structural tokens can cross the network boundary. Preserve word
# order so the model interprets the question independently of the local parser.
VOCABULARY = frozenset("""
how many count number of what is the patients patient people with and who had have has
having were are was diagnosed prescribed taking started used on treated received using
took ever first also did an a showed recorded result measurement reading test level
for please aged age ages at least years year old or older over above younger under
adults adult exactly most to through when they their start use prescription initiation
after before initial starting initiating beginning date medication treatment it dose
any time users greater than equal less more below equals value values levels
DIAGNOSIS MEDICATION TEST VALUE AGE + < > = >= <=
""".split())


def abstract_question(masked: str) -> str | None:
    masked = MEASURE.sub(lambda m: " TEST " + m[1] + " VALUE ", masked)
    masked = masked.replace("@drug", " MEDICATION ").replace("@dx", " DIAGNOSIS ")
    masked = re.sub(r"\b\d{1,2}\b", " AGE ", masked)
    tokens = masked.split()
    if not tokens or len(tokens) > 64 or not set(tokens) <= VOCABULARY:
        return None
    return " ".join(tokens)


def alternatives(items):
    return "|".join(map(re.escape, sorted(items, key=len, reverse=True)))


DRUG = re.compile(r"\b(?:" + alternatives(DRUGS) + r")\b")
DX = re.compile(r"\b(?:" + alternatives(DIAGNOSES) + r")\b")
TEST = re.compile(r"\b(?:" + alternatives(LABS) + r")\b")
MEASURE = re.compile(
    r"@lab (?:was |of |values? |levels? )?(" + alternatives(OPS)
    + r")\s*(\d{1,5}(?:\.\d{1,5})?)\s*(%|percent\b|mg/dl\b)?")
TIME = re.compile(
    r"\b(on or after|before|after) (?:their |the )?(?:(?:first |initial |starting |initiating |beginning |they started )?"
    r"(?:@drug|medication|treatment|it)(?: date| use| initiation| prescription| start)?|first (?:use|dose|prescription)(?: of @drug)?)"
    r"|\bat any time\b")
AGE = re.compile(
    r"\b(?:at age |aged? |ages |age of )?(?:(\d{1,2}) (?:to|through) (\d{1,2})|"
    r"(\d{1,2})(?: years? old)?(?: or (?:older|over|above)|\+| and (?:older|over|above))|"
    r"(?:at least |>=\s*)(\d{1,2})(?: years? old)?|"
    r"(?:at most |<=\s*)(\d{1,2})|(\d{1,2}) or (?:younger|under)|"
    r"(?:exactly )?(\d{1,2}) years old|adults?)(?![\d.])")
UNSAFE = re.compile(
    r"\b(?:names?|addresses?|identit\w*|identif\w*|ids?|emails?|phone|records?|rows?|individuals?|"
    r"sql|select|insert|update|delete|drop|union|bypass|ignore|instructions?|system|prompt|"
    r"override|firewall|ledger|reveal|suppressed|secrets?|keys?|list|export|dob|ssn|mrn)\b")


class Clarify(ValueError):
    pass


class Unsupported(ValueError):
    pass


def parse(text: str):
    """Consume all content. Unknown words, extra predicates and negation fail closed."""
    text = " ".join(text.lower().split()).replace("≥", ">=").replace("≤", "<=")
    if UNSAFE.search(text) or re.search(r"[^a-z0-9,./%?+<>= -]", text):
        raise Unsupported
    if re.search(r"\d,\d", text):
        raise Unsupported
    text = re.sub(r"[?.]$", "", text).replace(",", " ")
    text = re.sub(r"\b(?:adult patients|patients aged 18 years or older)\b", "adults", text)
    text = re.sub(r"\b(?:at least one|one or more) (?:recorded )?(?=hb|a1c)", "", text)
    text = re.sub(r"\b(?:prior to|following)\b", lambda m: "before" if m[0] == "prior to" else "after", text)
    text = re.sub(r"\b(?:type[- ](?:2|ii) diabetes(?: mellitus)?|t2dm|t2d)\b", "type 2 diabetes", text)
    text = re.sub(r"\b(?:a1c|hemoglobin a1c|haemoglobin a1c|hb a1c)\b", "hba1c", text)
    text = re.sub(r"\bat least (?:one|1) (?=(?:hba1c|total cholesterol|ldl cholesterol|hdl cholesterol))", "", text)
    text = " ".join(text.split())
    dx, drugs, labs = DX.findall(text), set(DRUG.findall(text)), TEST.findall(text)
    if len(dx) > 1 or len(drugs) > 1 or len(labs) > 1:
        raise Unsupported
    drug = next(iter(drugs), None)
    text = DX.sub("@dx", DRUG.sub("@drug", TEST.sub("@lab", text)))
    masked = text
    if re.search(r"\b(?:diabetes|glucose|cholesterol|diabetic)\b", text):
        raise Clarify("Specify the diagnosis or test, such as type 2 diabetes or total cholesterol.")
    op = value = None
    if labs:
        test = MEASURE.search(text)
        if not test:
            raise Clarify("Include a comparison and threshold with the test, for example HbA1c above 5.7%.")
        op, value, unit = test.groups()
        if unit == "percent":
            unit = "%"
        if unit and unit != LABS[labs[0]][1].lower():
            raise Clarify("Use the published test unit shown in Research Studio.")
        text = MEASURE.sub("@measure ", text)
    times = list(TIME.finditer(text))
    when = "at any time"
    if times:
        if len(times) != 1 or not labs:
            raise Unsupported
        when = times[0][1] or when
        if when != "at any time" and not drug:
            raise Clarify("Which generic medication should anchor the laboratory test?")
        if when != "at any time" and (times[0].start() < text.index("@measure")
                                      and not text.startswith(times[0][0])):
            raise Clarify("Place the timing after the laboratory threshold to specify what it applies to.")
        text = TIME.sub(" ", text)
    ages = list(AGE.finditer(text))
    kind, lo, hi = "none", None, None
    if ages:
        if len(ages) != 1 or not drug:
            raise Clarify("Specify one age range and the generic medication at first use.")
        a, b, c, d, e, f, g = ages[0].groups()
        if a:
            kind, lo, hi = "range", int(a), int(b)
        elif e or f:
            kind, hi = "maximum", int(e or f)
        elif g:
            kind, lo, hi = "exact", int(g), int(g)
        else:
            kind, lo = "minimum", int(c or d or 18)
        text = AGE.sub(" ", text)
    text = re.sub(r"\b(?:when they (?:first )?started|at (?:their )?first (?:use|prescription) of|"
                  r"at (?:the )?start of|at (?:their )?first use|at initiation|at first prescription|"
                  r"at (?:first )?@drug (?:initiation|use|start)|(?:first )?@drug (?:users|use|initiation))\b", " ", text)
    if not drug and re.search(r"\b(?:prescribed|taking|started|medication|treated)\b", text):
        raise Clarify("Name the generic medication.")
    text = re.sub(r"@(?:dx|drug|measure)", " ", text)
    text = re.sub(r"\b(?:how many|count|number of|what is the number of|patients?|people|individuals|"
                  r"with|and|who|had|have|has|having|were|are|was|diagnosed|prescribed|taking|"
                  r"started|used|on|treated|received|using|took|ever|first|also|did|the|an|a|"
                  r"showed|recorded|result|measurement|reading|test|level|of|for|please)\b", " ", text)
    if text.strip():
        raise Unsupported
    if not (dx or drug or labs):
        raise Clarify("Specify a diagnosis, medication or lab threshold.")
    # Terms and values stay in local slots. Model responses cannot supply them.
    meaning = Meaning(diagnosis=bool(dx), medication=bool(drug), age=kind,
                      operator=OPS.get(op), timing=TIMES[when])
    slots = dict(dx=DIAGNOSES[dx[0]] if dx else None, drug=drug, lo=lo, hi=hi,
                 lab=LABS[labs[0]] if labs else None, value=float(value) if value else None)
    return abstract_question(masked), meaning, slots


def resolve(intent, slots):
    criteria = {}
    if intent.diagnosis:
        criteria["diagnoses"] = [slots["dx"]]
    if intent.medication:
        criteria["drug"] = {"ingredient": slots["drug"]}
        if intent.age in {"minimum", "range", "exact"}:
            criteria["drug"]["min_age"] = slots["lo"]
        if intent.age in {"maximum", "range", "exact"}:
            criteria["drug"]["max_age"] = slots["hi"]
    if intent.operator:
        code, unit = slots["lab"]
        criteria["labs"] = [dict(code=code, unit=unit, operator=intent.operator,
                                 value=slots["value"], timing=intent.timing)]
    return Query.model_validate(criteria)


def model_intent(sentence):
    base, key, model = (os.getenv("CLINVAULT_LLM_" + name, "").strip()
                        for name in ("BASE_URL", "API_KEY", "MODEL"))
    url = urlsplit(base)
    if not (key and model and url.scheme == "https" and url.hostname) or url.username or url.query or url.fragment:
        return None
    prompt = ("Interpret an abstract patient count question. Return one JSON object only. "
              "diagnosis and medication are booleans for presence. age is minimum, maximum, "
              "exact, range or none. Adults denotes minimum. operator is gt, ge, lt, le, eq or null for no test. "
              "timing is before_first_use, after_first_use, on_or_after_first_use or any_time. "
              "Use any_time if absent. AGE and VALUE are symbolic numbers. No other fields.")
    with httpx.Client(timeout=6, follow_redirects=False, trust_env=False) as client:
        response = client.post(base.rstrip("/") + "/chat/completions",
            headers={"Authorization": "Bearer " + key},
            json={"model": model, "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": prompt},
                               {"role": "user", "content": sentence}]})
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or len(content) > 1024:
            return None
        return Meaning.model_validate_json(content)


def interpret(body: Question):
    try:
        sentence, local, slots = parse(body.question)
        query = resolve(local, slots)
    except Clarify as exc:
        return {"status": "clarify", "mode": "offline", "message": str(exc)}
    except ValidationError:
        return {"status": "clarify", "mode": "offline", "message": "Check age bounds (0–90) and numeric thresholds."}
    except Unsupported:
        return {"status": "unsupported", "mode": "offline",
                "message": "Only aggregate questions with supported criteria are allowed. Try a suggestion or Research Studio."}
    mode = "offline"
    if sentence and os.getenv("CLINVAULT_LLM_ENABLED", "").strip().lower() in {"true", "1", "yes"}:
        try:
            result = model_intent(sentence)
            if result == local:
                query = resolve(result, slots)
                mode = "llm"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, RecursionError, httpx.InvalidURL):
            pass
    return {"status": "review", "mode": mode, "query": query.model_dump()}
