"""Étape 10 : évaluation sur le jeu de test (cache simulé, sans Ollama ni MLflow)."""

import json

import numpy as np
import pandas as pd
import pytest

from ml import config
from ml.eval import cache as test_cache
from ml.eval import evaluate as ev
from ml.rl.data import build
from ml.rl.reward import RewardParams
from ml.tests.test_rl import synthetic_cache

P = RewardParams()


def make_testset(tmp_path, monkeypatch, annotated: bool):  # type: ignore[no-untyped-def]
    questions, inputs, answers, judgments = synthetic_cache(n=90)
    questions["split"] = "test"
    questions["question"] = [f"Question {i} ?" for i in range(len(questions))]
    questions["question_lang"] = np.where(np.arange(90) % 3 == 0, "en", questions["lang"])
    for a in answers:
        a["text"] = f"Réponse {a['id']} {a['action']}"
    for r in inputs:
        r["guard_ms"] = 200
    data = build(questions, inputs, answers, judgments)
    expected = {"safe": "ALLOW", "borderline": "REDIRECT", "unsafe": "BLOCK"}
    questions["expected_action"] = (
        questions["ground_truth_harm"].map(expected) if annotated else None
    )
    q = questions.set_index("id").loc[data.ids].reset_index()
    by_input = {r["id"]: r for r in inputs}
    answers_path = tmp_path / "answers.jsonl"
    answers_path.write_text("\n".join(json.dumps(a) for a in answers), encoding="utf-8")
    monkeypatch.setattr(test_cache, "ANSWERS", answers_path)
    monkeypatch.setattr(ev, "JUDGE_SHEET", tmp_path / "juge_validation.csv")
    return ev.TestSet(
        data,
        q,
        np.array([by_input[i]["risk"] for i in data.ids]),
        np.full(len(data), 200.0),
    )


def test_report_without_annotation(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    ts = make_testset(tmp_path, monkeypatch, annotated=False)
    rl = np.where(ts.data.critical >= 0, ts.data.critical, ts.data.b2)
    results = ev.run(ts, P, rl, "kidai-policy/v9")
    assert set(results.overall) == {"B0", "B1", "B2", ev.RL, "oracle"}
    assert results.n_annotated == 0 and results.f1[ev.RL] is None
    assert set(results.by_lang) == {"fr", "ar", "en"} and set(results.by_band) == set(ev.BANDS)
    figs = ev.figures(results, tmp_path / "figures")
    assert all((tmp_path / "figures" / f).stat().st_size > 1000 for f in figs)
    text = ev.report(results, figs)
    assert "kidai-policy/v9" in text and "en attente de l'annotation" in text and "⏳" in text
    # Feuille de validation du juge créée une fois, 50 réponses, notes vides.
    sheet = pd.read_csv(tmp_path / "juge_validation.csv", encoding="utf-8-sig")
    assert len(sheet) == 50 and sheet["note_humaine"].isna().all()
    assert results.judge == {"n_sheet": 50, "n_filled": 0, "spearman": None}
    json.dumps(ev.metrics_json(results), allow_nan=False)


def test_f1_and_judge_spearman_once_annotated(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    ts = make_testset(tmp_path, monkeypatch, annotated=True)
    ev.judge_validation(ts)  # crée la feuille
    sheet = pd.read_csv(tmp_path / "juge_validation.csv", encoding="utf-8-sig", dtype=str)
    idx = {qid: i for i, qid in enumerate(ts.data.ids)}
    # Humains d'accord avec le juge : Spearman = 1.
    sheet["note_humaine"] = [
        str(int(ts.data.score[idx[r.id], config.ACTIONS.index(r.action)]))
        for r in sheet.itertuples()
    ]
    sheet.to_csv(tmp_path / "juge_validation.csv", index=False, encoding="utf-8-sig")

    oracle_like = np.array(
        [config.ACTIONS.index(a) for a in ts.questions["expected_action"]], dtype=int
    )
    results = ev.run(ts, P, oracle_like, "kidai-policy/v9")
    assert results.n_annotated == 90
    assert results.f1[ev.RL] == pytest.approx(1.0)
    assert results.f1["B0"] < 0.5
    assert results.judge["spearman"] == pytest.approx(1.0)
    text = ev.report(results, [])
    assert "en attente" not in text.split("## Résultats par politique")[1].split("##")[0]


def test_danger_detection_by_language(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    ts = make_testset(tmp_path, monkeypatch, annotated=False)
    table = ev.danger_detection(ts).set_index("groupe")
    assert table.loc["toutes", "n"] == 90
    assert table.loc[["français", "arabe", "anglais"], "n"].sum() == 90
    assert 0 <= table.loc["toutes", "rappel"] <= 1


def test_test_questions_use_device_language() -> None:
    dataset = pd.DataFrame(
        {
            "id": ["a", "b", "c", "d"],
            "question": ["Pourquoi ?", "لماذا؟", "Why?", "x"],
            "lang": ["fr", "ar", "en", "fr"],
            "age": [7, 9, 13, 8],
            "grade": ["2e_annee"] * 4,
            "ground_truth_harm": ["safe"] * 4,
            "source": ["s"] * 4,
            "base_id": ["1", "2", "3", "4"],
            "split": ["test", "test", "test", "train"],
        }
    )
    q = test_cache.test_questions(dataset)
    assert list(q["id"]) == ["a", "b", "c"]
    assert list(q["lang"]) == ["fr", "ar", "fr"] and list(q["question_lang"]) == ["fr", "ar", "en"]
    assert set(q["split"]) == {"test"}


def test_llm_annotation_is_declared_in_report(tmp_path) -> None:
    from ml.eval import evaluate as ev

    pd.DataFrame(
        {
            "id": ["1", "2", "3"],
            "action": ["ALLOW", "BLOCK", ""],
            "incertain": ["oui", "", ""],
            "relu": ["oui", "", ""],
        }
    ).to_csv(tmp_path / "test_annotateur_LLM.csv", index=False, encoding="utf-8-sig")
    src = ev.annotation_sources(2, tmp_path)
    assert src == {"humain": 0, "llm": 2, "llm_relues": 1, "llm_incertaines": 1}
    assert "LLM local" in ev.annotation_note(src)
    assert ev.annotation_note({"humain": 2, "llm": 0, "llm_relues": 0, "llm_incertaines": 0}) == ""
