from app.rag.retriever import (
    RetrievalResult,
    exact_title_bonus,
    is_listing_page,
    keyword_terms,
    reciprocal_rank_fusion,
    rerank_results,
)


def test_reciprocal_rank_fusion_merges_vector_and_keyword_results():
    vector_results = [
        RetrievalResult(chunk_id=1, document_id=10, title="日期文章", url="u1", text="a", score=0.9),
        RetrievalResult(chunk_id=2, document_id=20, title="无关文章", url="u2", text="b", score=0.8),
    ]
    keyword_results = [
        RetrievalResult(chunk_id=3, document_id=10, title="日期文章", url="u1", text="c", score=0.7),
        RetrievalResult(chunk_id=4, document_id=30, title="获奖文章", url="u3", text="d", score=0.6),
    ]

    merged = reciprocal_rank_fusion([vector_results, keyword_results], limit=3)

    assert [item.document_id for item in merged] == [10, 20, 30]
    assert merged[0].title == "日期文章"
    assert merged[0].score > merged[1].score


def test_rerank_prefers_exact_article_title_over_listing_page():
    query = "文章《软件学院召开2025年度工作总结暨表彰大会》讲了什么？"
    results = [
        RetrievalResult(
            chunk_id=1,
            document_id=15,
            title="新闻动态",
            url="https://www.thss.tsinghua.edu.cn/xydt/xwdt/65.htm",
            text="列表页包含软件学院召开2025年度工作总结暨表彰大会",
            score=0.20,
            category="新闻动态",
        ),
        RetrievalResult(
            chunk_id=2,
            document_id=5,
            title="软件学院召开2025年度工作总结暨表彰大会",
            url="https://www.thss.tsinghua.edu.cn/info/1023/2631.htm",
            text="1月21日，软件学院在自强科技楼2号楼1319室召开2025年度工作总结暨表彰大会。",
            score=0.16,
            category="新闻动态",
        ),
    ]

    reranked = rerank_results(query, results, limit=2)

    assert reranked[0].document_id == 5
    assert reranked[0].title == "软件学院召开2025年度工作总结暨表彰大会"
    assert reranked[0].score > reranked[1].score


def test_listing_page_detection_targets_paginated_category_pages():
    assert is_listing_page("新闻动态", "https://www.thss.tsinghua.edu.cn/xydt/xwdt/65.htm", "新闻动态")
    assert not is_listing_page(
        "软件学院召开2025年度工作总结暨表彰大会",
        "https://www.thss.tsinghua.edu.cn/info/1023/2631.htm",
        "新闻动态",
    )


def test_exact_title_bonus_reads_chinese_book_title():
    query = "文章《软件学院召开2025年度工作总结暨表彰大会》讲了什么？"

    assert exact_title_bonus(query, "软件学院召开2025年度工作总结暨表彰大会") > 0.0
    assert exact_title_bonus(query, "新闻动态") == 0.0


def test_exact_title_bonus_handles_truncated_titles():
    query = "《伊利诺伊大学芝加哥分校特聘教授Philip S.Yu做客清华软件论坛 分享“O...》报道的活动是在什么时候举办的？"
    title = "伊利诺伊大学芝加哥分校特聘教授Philip S.Yu做客清华软件论坛 分享“On Recommendations via Large Multi-modal Models”"

    assert exact_title_bonus(query, title) == 1.0


def test_keyword_terms_extract_chinese_entity_terms():
    terms = keyword_terms("获得苹果学者奖学金的是谁")

    assert "苹果" in terms
    assert "学者" in terms
    assert "奖学金" in terms
    assert "获得" not in terms
    assert "是谁" not in terms
    assert "学者奖" not in terms


def test_rerank_prefers_text_with_more_query_entity_terms():
    query = "获得苹果学者奖学金的是谁"
    results = [
        RetrievalResult(
            chunk_id=1,
            document_id=10,
            title="软件学院举办“清华之友——快手奖学金”颁奖会",
            url="https://www.thss.tsinghua.edu.cn/info/1023/2661.htm",
            text="对获得“清华之友——快手奖学金”的同学表示祝贺。",
            score=0.20,
            category="新闻动态",
        ),
        RetrievalResult(
            chunk_id=2,
            document_id=37,
            title="学院简介",
            url="https://www.thss.tsinghua.edu.cn/xygk/xyjj.htm",
            text="2人获微软学者奖学金，3人获百度奖学金，1人（游凯超）获得苹果学者奖学金。",
            score=0.16,
            category="学院概况",
        ),
    ]

    reranked = rerank_results(query, results, limit=2)

    assert reranked[0].document_id == 37
