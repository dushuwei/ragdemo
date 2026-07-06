from scripts.eval_questions import compute_metrics, result_payload, title_matches


class Result:
    def __init__(self, title, url="https://example.com", score=0.1):
        self.title = title
        self.url = url
        self.score = score
        self.category = "新闻动态"
        self.published_date = "2026-01-30"
        self.text = "正文不应该进入评估报告"


def test_compute_metrics_reports_recall_and_mrr():
    questions = [
        {"expected_title": "目标文章"},
        {"expected_title": "另一个目标"},
        {"expected_title": None},
    ]
    result_sets = [
        [Result("目标文章"), Result("其他")],
        [Result("无关"), Result("另一个目标")],
        [Result("任何")],
    ]

    metrics = compute_metrics(questions, result_sets)

    assert metrics["evaluated"] == 2
    assert metrics["recall_at_1"] == 0.5
    assert metrics["recall_at_3"] == 1.0
    assert metrics["recall_at_5"] == 1.0
    assert metrics["mrr"] == 0.75


def test_result_payload_redacts_body_text_and_vectors():
    payload = result_payload(
        {"id": 1, "category": "Topic", "question": "问题", "expected_title": "目标文章"},
        [Result("目标文章", score=0.42)],
    )

    assert "top_results" in payload
    assert payload["top_results"][0]["title"] == "目标文章"
    assert payload["top_results"][0]["score"] == 0.42
    assert "text" not in payload["top_results"][0]
    assert "embedding" not in payload["top_results"][0]


def test_title_matches_truncated_question_titles():
    assert title_matches(
        "伊利诺伊大学芝加哥分校特聘教授Philip S.Yu做客清华软件论坛 分享“O...",
        "伊利诺伊大学芝加哥分校特聘教授Philip S.Yu做客清华软件论坛 分享“On Recommendations via Large Multi-modal Models”",
    )
