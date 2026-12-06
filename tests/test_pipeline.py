import json
from pathlib import Path

import pytest

from vtf.evaluate import evaluate, parse_answer, score
from vtf.generate import generate_tasks
from vtf.mutation import run_mutation_tests
from vtf.validate import validate_dir


@pytest.fixture(scope="module")
def tasks(tmp_path_factory):
    d = tmp_path_factory.mktemp("tasks")
    generate_tasks(12, 123, d)
    return d


def test_generation_is_deterministic(tmp_path):
    generate_tasks(3, 5, tmp_path / "a")
    generate_tasks(3, 5, tmp_path / "b")
    for t in sorted(p.name for p in (tmp_path / "a").iterdir()):
        for f in ("reference/answer.json", "reference/data.json", "instruction.md"):
            assert (tmp_path / "a" / t / f).read_text() == (tmp_path / "b" / t / f).read_text()


def test_all_generated_tasks_validate(tasks):
    r = validate_dir(tasks)
    assert r["summary"]["failed"] == 0, r["summary"]
    assert r["summary"]["max_pixel_error_units"] < 1.0


def test_instruction_never_leaks_answer(tasks):
    for d in tasks.iterdir():
        ans = json.loads((d / "reference" / "answer.json").read_text())["answer"]
        text = (d / "instruction.md").read_text()
        assert "reference" not in text
        if "label" in ans and "value" not in ans:
            assert f'"{ans["label"]}"' not in text


def test_every_mutant_is_killed(tasks):
    r = run_mutation_tests(tasks, limit=6)
    assert r["mutation_score"] == 1.0, r


def test_oracle_and_nop(tasks, tmp_path):
    assert evaluate(tasks, tmp_path / "o", "oracle")["accuracy"] == 1.0
    assert evaluate(tasks, tmp_path / "n", "nop")["accuracy"] == 0.0


def test_parse_and_score():
    ref = {"answer": {"label": "East", "value": 15}, "tolerance": 2.0}
    assert parse_answer('Sure! {"label": "east", "value": "15"}')["label"] == "east"
    assert score(parse_answer('{"label": "east", "value": "15"}'), ref)["correct"]
    assert not score(parse_answer('{"label": "West", "value": 15}'), ref)["correct"]
    assert not score(parse_answer('{"label": "East", "value": 25}'), ref)["correct"]
    assert not score(parse_answer("no json here"), ref)["correct"]


def test_openai_provider_with_stub(tasks, tmp_path, monkeypatch):
    """Exercise the OpenAI code path with a fake client (no network)."""
    import sys, types
    answers = {}

    class _Msg:  # noqa: D401
        def __init__(self, c): self.content = c
    class _Choice:
        def __init__(self, c): self.message = _Msg(c)
    class _Resp:
        def __init__(self, c): self.choices = [_Choice(c)]
    class _Completions:
        def create(self, model, messages, **kw):
            assert any(p["type"] == "image_url" for p in messages[0]["content"])
            return _Resp('{"label": "zzz", "value": 0}')
    class _Chat:
        completions = _Completions()
    class FakeOpenAI:
        chat = _Chat()

    fake = types.ModuleType("openai"); fake.OpenAI = FakeOpenAI
    monkeypatch.setitem(sys.modules, "openai", fake)
    s = evaluate(tasks, tmp_path / "x", "openai", model="stub", limit=3)
    assert s["api_errors"] == 0 and s["tasks"] == 3 and s["model"] == "stub"
