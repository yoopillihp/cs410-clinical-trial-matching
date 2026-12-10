import gzip
import json
import re
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path
from typing import Any

from pyserini.search.lucene import LuceneSearcher


project_dir = Path(__file__).resolve().parent
index_path = project_dir / "indexes" / "demo"
records_path = project_dir / "data" / "corpus" / "trials_demo.jsonl.gz"
topics_path = project_dir / "data" / "topics_demo.xml"
weights_path = project_dir / "field_weights.json"

methods: dict[str, str] = {
    "bm25": "BM25, full trial text",
    "bm25_fields": "BM25, title and eligibility fields",
    "qld": "Query likelihood, Dirichlet smoothing",
    "bm25_fields_demo": "Field-weighted BM25, age and sex filter",
}
age_pattern = re.compile(
    r"\b(?P<age>\d{1,3})[\s-]*(?P<unit>years?|yrs?|months?|weeks?|days?)\s*[- ]?old\b",
    re.IGNORECASE,
)
short_age_pattern = re.compile(r"\b(?P<age>\d{1,3})\s*(?:yo|y/o|y\.o\.|yom|yof)\b")
age_gender_pattern = re.compile(
    r"\b(?P<age>\d{1,3})\s*(?:years?|yrs?)\s+"
    r"(?:man|woman|male|female|boy|girl)\b"
)
age_unit_years = {"year": 1, "yr": 1, "month": 12, "week": 52, "day": 365}
sex_pattern = re.compile(
    r"\b(man|male|boy|gentleman|woman|female|girl|lady|yom|yof)\b"
)
short_sex_pattern = re.compile(r"\b\d{1,3}\s*(?:yo|y/o|y\.o\.)?\s*(m|f)\b")
male_words = {"man", "male", "boy", "gentleman", "he", "his", "him"}
female_words = {"woman", "female", "girl", "lady", "she", "her", "hers", "pregnant"}

with weights_path.open(encoding="utf-8") as weights_file:
    field_weights: dict[str, float] = json.load(weights_file)

bm25_searcher: LuceneSearcher = LuceneSearcher(str(index_path))
qld_searcher: LuceneSearcher = LuceneSearcher(str(index_path))
qld_searcher.set_qld(1000)


def parse_patient(description: str) -> tuple[float | None, str | None]:
    patient_text = description.lower()
    return parse_age(patient_text), parse_sex(patient_text)


def parse_age(patient_text: str) -> float | None:
    age_match = age_pattern.search(patient_text)
    if age_match:
        age_unit = age_match.group("unit").rstrip("s")
        return round(float(age_match.group("age")) / age_unit_years[age_unit], 3)

    for pattern in (short_age_pattern, age_gender_pattern):
        age_match = pattern.search(patient_text)
        if age_match:
            return float(age_match.group("age"))

    short_age_match = re.match(r"\s*(\d{1,3})\s*(?:m|f)\b", patient_text)
    return float(short_age_match.group(1)) if short_age_match else None


def parse_sex(patient_text: str) -> str | None:
    first_sentence = re.split(r"\.\s", patient_text, maxsplit=1)[0]
    sex_match = sex_pattern.search(first_sentence)
    if sex_match:
        return sex_label(sex_match.group(1))

    sex_match = short_sex_pattern.search(first_sentence)
    if sex_match:
        return "male" if sex_match.group(1) == "m" else "female"

    patient_words = re.findall(r"[a-z]+", patient_text)
    male_count = sum(token in male_words for token in patient_words)
    female_count = sum(token in female_words for token in patient_words)
    if male_count != female_count:
        return "male" if male_count > female_count else "female"
    return None


def sex_label(sex_word: str) -> str:
    female_sex_words = {"woman", "female", "girl", "lady", "yof"}
    return "female" if sex_word in female_sex_words else "male"


def age_range(minimum_age: float | None, maximum_age: float | None) -> str:
    if minimum_age is None and maximum_age is None:
        return "Any age"
    if minimum_age is None:
        return f"Up to {maximum_age:g} years"
    if maximum_age is None:
        return f"{minimum_age:g}+ years"
    return f"{minimum_age:g} to {maximum_age:g} years"


@cache
def load_trial_records() -> dict[str, dict[str, Any]]:
    trial_records: dict[str, dict[str, Any]] = {}
    with gzip.open(records_path, "rt", encoding="utf-8") as compressed_records:
        for json_line in compressed_records:
            trial_record = json.loads(json_line)
            trial_records[trial_record["id"]] = trial_record
    return trial_records


@cache
def load_topic_examples() -> list[str]:
    topics_root = ET.parse(topics_path).getroot()
    return [
        " ".join(topic_node.text.split())
        for topic_node in topics_root.findall("topic")
        if topic_node.text and topic_node.text.strip()
    ]


def demographics_allow(
    trial_record: dict[str, Any], patient_age: float | None, patient_sex: str | None
) -> bool:
    trial_sex = trial_record["gender"].lower()
    if patient_sex and trial_sex in {"male", "female"} and trial_sex != patient_sex:
        return False

    minimum_age = trial_record["min_age"]
    maximum_age = trial_record["max_age"]
    if patient_age is not None:
        if minimum_age is not None and patient_age < minimum_age:
            return False
        if maximum_age is not None and patient_age > maximum_age:
            return False
    return True


def search_trials(
    topic_query: str,
    ranking_method: str,
    match_limit: int,
    trial_records: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    if ranking_method == "bm25":
        lucene_hits = bm25_searcher.search(topic_query, k=match_limit)
    elif ranking_method == "qld":
        lucene_hits = qld_searcher.search(topic_query, k=match_limit)
    else:
        candidate_limit = 1000 if ranking_method == "bm25_fields_demo" else match_limit
        lucene_hits = bm25_searcher.search(
            topic_query,
            k=candidate_limit,
            fields=field_weights,
        )

    patient_age, patient_sex = (
        parse_patient(topic_query)
        if ranking_method == "bm25_fields_demo"
        else (None, None)
    )
    trial_matches: list[dict[str, Any]] = []
    for lucene_hit in lucene_hits:
        trial_record = trial_records.get(lucene_hit.docid)
        if trial_record is None:
            continue
        if ranking_method == "bm25_fields_demo" and not demographics_allow(
            trial_record, patient_age, patient_sex
        ):
            continue

        trial_matches.append(
            {
                "trial_id": lucene_hit.docid,
                "score": float(lucene_hit.score),
                "trial_record": trial_record,
            }
        )
        if len(trial_matches) == match_limit:
            break
    return trial_matches
