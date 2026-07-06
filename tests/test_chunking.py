from app.rag.chunking import chunk_document


def test_chunk_document_keeps_metadata_and_overlap():
    text = "第一段介绍软件学院的发展。" * 20 + "\n\n" + "第二段介绍科研成果。" * 20

    chunks = chunk_document(
        title="测试文章",
        category="新闻动态",
        published_date="2024-03-18",
        content=text,
        target_size=120,
        overlap=20,
    )

    assert len(chunks) > 1
    assert chunks[0].startswith("标题: 测试文章\n栏目: 新闻动态\n日期: 2024-03-18\n正文:\n")
    assert "第一段介绍软件学院的发展" in chunks[0]
    assert all(len(chunk) <= 260 for chunk in chunks)


def test_chunk_document_removes_duplicate_chunks():
    chunks = chunk_document(
        title="重复测试",
        category="科研成果",
        published_date=None,
        content="同一段内容。" * 20,
        target_size=100,
        overlap=100,
    )

    assert len(chunks) == len(set(chunks))
