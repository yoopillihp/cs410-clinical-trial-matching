import argparse
import gzip
import json
import xml.etree.ElementTree as ET

from flask import Flask, abort, render_template, request
from werkzeug.exceptions import HTTPException

from trial_search import (
    age_range,
    load_topic_examples,
    load_trial_records,
    methods,
    parse_patient,
    search_trials,
)


app = Flask(__name__)
app.jinja_env.globals["age_range"] = age_range


@app.errorhandler(HTTPException)
def render_http_error(http_error: HTTPException) -> tuple[str, int]:
    status_code = http_error.code or 500
    return (
        render_template(
            "error.html",
            error_message=http_error.description,
            status_code=status_code,
        ),
        status_code,
    )


@app.route("/", methods=["GET", "POST"])
def search_page() -> str:
    topic_query = request.form.get("query", "").strip()
    ranking_method = request.form.get("ranking_method", "bm25_fields_demo")
    if ranking_method not in methods:
        abort(400, description="Choose a ranking method from the list.")

    try:
        match_limit = int(request.form.get("match_limit", "10"))
    except ValueError:
        abort(400, description="The number of matches must be a whole number.")
    if not 1 <= match_limit <= 25:
        abort(400, description="The number of matches must be between 1 and 25.")

    try:
        trial_records = load_trial_records()
        topic_examples = load_topic_examples()
    except FileNotFoundError:
        abort(404, description="A required demo file was not found.")
    except (gzip.BadGzipFile, EOFError, json.JSONDecodeError, ET.ParseError):
        abort(500, description="A bundled demo file could not be read.")

    trial_matches: list[dict] = []
    patient_age, patient_sex = (
        parse_patient(topic_query) if topic_query else (None, None)
    )
    if topic_query:
        trial_matches = search_trials(
            topic_query,
            ranking_method,
            match_limit,
            trial_records,
        )

    return render_template(
        "index.html",
        topic_query=topic_query,
        ranking_method=ranking_method,
        ranking_methods=methods,
        match_limit=match_limit,
        trial_matches=trial_matches,
        patient_age=patient_age,
        patient_sex=patient_sex,
        topic_examples=topic_examples,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Search the included trial demo index."
    )
    parser.add_argument("--port", type=int, default=5000)
    command_line_args = parser.parse_args()
    app.run(host="127.0.0.1", port=command_line_args.port, debug=False)


if __name__ == "__main__":
    main()
