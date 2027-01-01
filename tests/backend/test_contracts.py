import pytest
from pydantic import SecretStr, ValidationError

from backend.contracts import AskRequest, HypothesisDraft, MonthsCovered, SqlPlan
from backend.errors import ERRORS, AppError
from backend.settings import Settings, load_settings
from tests.backend.fakes import not_covered, plan


def test_a_complete_plan_is_accepted():
    assert plan().metric == "Revenue"


@pytest.mark.parametrize(
    "changes",
    [
        {"metric": " "},
        {"metric": "Revenue 5"},
        {"metric": "x" * 61},
        {"focus_period": "March 2026"},
        {"focus_period": "2026-13"},
        {"baseline_period": "2026-3"},
        {"baseline_period": "2026-03"},
        {"sql": " "},
        {"region": "Europe"},
        {"kind": "average"},
        {"surprise": 1},
    ],
)
def test_an_incomplete_plan_is_refused(changes):
    with pytest.raises(ValidationError):
        plan(**changes)


def test_not_covered_needs_no_query():
    assert not_covered().sql == ""


def test_model_schemas_are_closed_and_list_every_field():
    for schema in (SqlPlan, HypothesisDraft):
        built = schema.model_json_schema()
        assert built["additionalProperties"] is False
        assert set(built["required"]) == set(built["properties"])


def test_question_is_trimmed_and_bounded():
    assert AskRequest(question="  why?  ", session_id="s").question == "why?"
    AskRequest(question="x" * 500, session_id="s")
    for question in ("", "   ", "x" * 501):
        with pytest.raises(ValidationError):
            AskRequest(question=question, session_id="s")


def test_months_covered_uses_the_contract_names():
    months = MonthsCovered(first="2025-01", last="2026-12")
    assert months.model_dump() == {"from": "2025-01", "to": "2026-12"}


def test_error_statuses_match_the_contract():
    assert {code: status for code, (status, _) in ERRORS.items()} == {
        "invalid_question": 422,
        "unsafe_sql": 422,
        "bad_model_output": 502,
        "model_down": 503,
        "not_configured": 503,
        "rate_limited": 429,
        "session_limit": 429,
        "db_down": 503,
        "followup_gone": 410,
    }
    assert AppError("db_down").status == 503


def test_settings_hide_secrets_and_ignore_other_logins(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DB_ROOT_PASSWORD=rootpw\nDB_READER_PASSWORD=readerpw\nLLM_API_KEY=key123\n")
    settings = load_settings(env)
    assert settings.db_reader_password == SecretStr("readerpw")
    assert not hasattr(settings, "db_root_password")
    assert not any(secret in repr(settings) for secret in ("rootpw", "readerpw", "key123"))


def test_a_bad_setting_does_not_echo_its_value():
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, llm_max_tokens="sk-secret")
    assert "sk-secret" not in str(error.value)
