from app.crawler.parse import parse_article


def test_parse_article_extracts_core_fields_and_drops_navigation():
    html = """
    <html>
      <body>
        <nav>首页 新闻动态 联系我们</nav>
        <div class="position">首页 > 新闻动态</div>
        <article>
          <h1>软件学院举行技术交流会</h1>
          <div class="date">发布时间：2024-03-18</div>
          <p>软件学院与合作单位举行技术交流会。</p>
          <p>双方围绕人工智能和软件工程展开讨论。</p>
          <img src="/images/a.jpg" />
        </article>
        <footer>版权所有</footer>
      </body>
    </html>
    """

    article = parse_article(html, "https://www.thss.tsinghua.edu.cn/info/1001/1234.htm")

    assert article is not None
    assert article.title == "软件学院举行技术交流会"
    assert article.published_date == "2024-03-18"
    assert article.category == "新闻动态"
    assert "首页 新闻动态 联系我们" not in article.content
    assert "版权所有" not in article.content
    assert "人工智能和软件工程" in article.content
    assert article.image_urls == ["https://www.thss.tsinghua.edu.cn/images/a.jpg"]


def test_parse_article_returns_none_for_tiny_non_article_page():
    html = "<html><body><h1>短页</h1><p>太短</p></body></html>"

    assert parse_article(html, "https://www.thss.tsinghua.edu.cn/short") is None
