from medradar.radar.adapters.pubmed import _articles, _record_from_article

# PubMed records can carry a second layer of HTML escaping from the publisher: the XML holds
# ``&amp;lt;`` so itertext yields the literal ``P&lt;0.05`` and ``&amp;lt;i&amp;gt;`` survives
# as ``<i>``.
PUBMED_DOUBLE_ESCAPED = """<?xml version="1.0"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>39120001</PMID>
      <Article>
        <Journal>
          <JournalIssue><PubDate><Year>2026</Year><Month>Dec</Month></PubDate></JournalIssue>
          <Title>Critical Care &amp;amp; Resuscitation</Title>
        </Journal>
        <ArticleTitle>Signal &amp;lt;i&amp;gt;quality&amp;lt;/i&amp;gt; and costs</ArticleTitle>
        <Abstract>
          <AbstractText>Mortality (P&amp;lt;0.05) and ratio &amp;lt;=0.5 - &amp;gt;=32&#x200b; fell.</AbstractText>
        </Abstract>
        <AuthorList>
          <Author>
            <LastName>Doe</LastName>
            <ForeName>Jane</ForeName>
            <AffiliationInfo><Affiliation>Acme &amp;lt;i&amp;gt;Lab&amp;lt;/i&amp;gt;</Affiliation></AffiliationInfo>
          </Author>
        </AuthorList>
      </Article>
      <MeshHeadingList>
        <MeshHeading><DescriptorName>Monitoring &amp;lt;b&amp;gt;Physiologic&amp;lt;/b&amp;gt;</DescriptorName></MeshHeading>
      </MeshHeadingList>
    </MedlineCitation>
  </PubmedArticle>
</PubmedArticleSet>
"""


def test_pubmed_record_decodes_double_escaped_entities_and_strips_tags():
    record = _record_from_article(_articles(PUBMED_DOUBLE_ESCAPED)[0])
    # Doubly-escaped inline tag is stripped, the surrounding words kept.
    assert record.title == "Signal quality and costs"
    assert record.payload["journal"] == "Critical Care & Resuscitation"
    # ``&amp;lt;`` decoded to ``<`` must not then be eaten as a tag when it precedes a digit.
    assert "P<0.05" in record.payload["abstract"]
    assert "<=0.5" in record.payload["abstract"]
    assert ">=32" in record.payload["abstract"]
    assert "\u200b" not in record.payload["abstract"]
    assert "&lt;" not in record.text
    assert "<i>" not in record.text
    assert record.payload["authors"] == ["Jane Doe"]
    assert record.payload["affiliations"] == ["Acme Lab"]
    assert record.payload["mesh_terms"] == ["Monitoring Physiologic"]
