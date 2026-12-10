"""Round 612: EPO 的 document.xml 解析。

四个必须锁住的事实，每一个都是踩过的坑：

1. IPC 的元素名是 `classification-ipcr`（带 r），不是 `classification-ipc`。写成后者，IPC 永远为空，
   而 `is_medtech` 依赖 IPC —— 于是**每一份专利都被判成不是器械**，采集看起来成功、结果全是废的。
2. 标题在 `<B540>` 里，成对的 `<B541>lang</B541><B542>title</B542>`。取第一个 `<B542>` 会把德文标题
   给英文读者。
3. **申请人取决于 kind**：A1 用 `<B710>`（applicant），B1 用 `<B730>`（proprietor）。只找 `<snm>` 会把
   发明人当成申请人（实测：`ZENG, Yanqun`）。
4. `A61P` 是**医药用途**，不是器械。把它算成器械会把化药专利混进器械谱系。

真数据（2026-12-10，`publication-dates/2026-12-09/patents/`）：

    EP4595857NWB1  WASTEWATER TANK AND CLEANING DEVICE   Supor          A47L        器械 False
    EP4850564NWA1  A HAIR TREATMENT APPARATUS            Philips N.V.   A45D        器械 False
    EP4410786NWB1  3-(3-(4-CHLORBENZYL)-…                Chengdu …      C07D+A61P+A61K  器械 False
    EP4523656NWB1  MODULAR INTRAOCULAR LENS DESIGNS      Alcon Inc.     A61F        器械 True
    EP4415608NWB1  SYSTEM FOR ASSESSING BIOLOGICAL TISSUE Safetyspect   A61B+G01J  器械 True
"""

import pytest

from medradar.radar import patents_epo
from medradar.radar.patents_epo import (
    EpoPublication,
    document_url,
    medtech_only,
    parse_document,
    publication_refs,
    week_sitemap_urls,
)


def _doc(*, kind: str, doc_number: str, date: str, b540: str, ipc: list[str],
         b710: str | None = None, b730: str | None = None,
         inventor: str = "DOE, Jane", claims: int = 3, figures: int = 2,
         abstract: str | None = None) -> bytes:
    """A minimal but structurally faithful ep-patent-document."""
    ipc_xml = "".join(
        f'<classification-ipcr sequence="{i}"><text>{code} 11/00 20060101AFI20260625BHEP </text>'
        f'</classification-ipcr>'
        for i, code in enumerate(ipc, 1))
    b710_xml = (f'<B710><B711><snm>{b710}</snm><adr><ctry>NL</ctry></adr></B711></B710>'
                if b710 else "")
    b730_xml = (f'<B730><B731><snm>{b730}</snm><adr><ctry>CN</ctry></adr></B731></B730>'
                if b730 else "")
    abs_xml = f"<abstract><p>{abstract}</p></abstract>" if abstract else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ep-patent-document id="EPX{doc_number}{kind}" file="EPX{doc_number}NW{kind}.xml" lang="en"
  country="EP" doc-number="{doc_number}" kind="{kind}" date-publ="{date}" status="n">
<SDOBI lang="en">
<B500><B510EP>{ipc_xml}</B510EP>
<B540><B541>de</B541><B542>DEUTSCHER TITEL</B542><B541>en</B541><B542>{b540}</B542></B540>
</B500>
<B700>{b710_xml}<B720><B721><snm>{inventor}</snm><adr><ctry>NL</ctry></adr></B721></B720>
{b730_xml}<B740><B741><snm>Some IP Firm</snm></B741></B740></B700>
</SDOBI>
{abs_xml}
<description><p id="p0001" num="0001">The present invention relates to a test field.</p></description>
{"".join(f'<claim id="c{i}"><claim-text>claim {i}</claim-text></claim>' for i in range(claims))}
{"".join(f'<figure id="f{i}"/>' for i in range(figures))}
<patcit id="pc1" dnum="CN1"><text>CN1</text></patcit>
</ep-patent-document>""".encode()


# ---------------------------------------------------------------- 1. IPC element name
def test_ipc_is_read_from_classification_ipcr_with_the_trailing_r():
    pub = parse_document(_doc(kind="B1", doc_number="4595857", date="20261209",
                              b540="WASTEWATER TANK", ipc=["A47L", "B08B"], b730="Supor"))
    assert pub is not None
    assert pub.ipc == ["A47L", "B08B"], (
        "the element is classification-ipcr, not classification-ipc — reading the wrong name "
        "leaves IPC empty, which silently makes every patent non-medtech")


def test_a_document_with_no_ipc_is_not_claimed_to_be_medtech():
    pub = parse_document(_doc(kind="B1", doc_number="1", date="20260101",
                              b540="SOMETHING", ipc=[], b730="Acme"))
    assert pub is not None
    assert pub.ipc == []
    assert pub.is_medtech is False, "no IPC means we cannot say it is a device"


# ---------------------------------------------------------------- 2. title language
def test_the_english_title_wins_over_the_first_b542():
    pub = parse_document(_doc(kind="A1", doc_number="4850564", date="20261209",
                              b540="A HAIR TREATMENT APPARATUS", ipc=["A45D"],
                              b710="Koninklijke Philips N.V."))
    assert pub is not None
    assert pub.title == "A HAIR TREATMENT APPARATUS", (
        "B540 pairs B541 lang with B542 text; taking the first B542 gives the German title")


# ---------------------------------------------------------------- 3. applicant vs inventor
def test_an_a1_application_takes_the_applicant_from_b710():
    pub = parse_document(_doc(kind="A1", doc_number="4850564", date="20261209",
                              b540="T", ipc=["A45D"],
                              b710="Koninklijke Philips N.V.", inventor="LELIEVELD, Mark Johannes"))
    assert pub is not None
    assert pub.applicants == ["Koninklijke Philips N.V."]
    assert pub.inventors == ["LELIEVELD, Mark Johannes"]
    assert "LELIEVELD, Mark Johannes" not in pub.applicants, (
        "the inventor is not the applicant — measured 2026-12-10, a parser reading every <snm> "
        "returned 「ZENG, Yanqun」 as the applicant of a Chengdu patent")


def test_a_b1_grant_takes_the_proprietor_from_b730():
    pub = parse_document(_doc(kind="B1", doc_number="4410786", date="20261209",
                              b540="T", ipc=["C07D"],
                              b730="Chengdu Shibeikang Biomedical Technology Co., Ltd.",
                              inventor="ZENG, Yanqun"))
    assert pub is not None
    assert pub.applicants == ["Chengdu Shibeikang Biomedical Technology Co., Ltd."]
    assert pub.inventors == ["ZENG, Yanqun"]


# ---------------------------------------------------------------- 4. device vs pharmaceutical
def test_a61b_is_a_device():
    pub = parse_document(_doc(kind="B1", doc_number="4523656", date="20261209",
                              b540="MODULAR INTRAOCULAR LENS DESIGNS", ipc=["A61F"],
                              b730="Alcon Inc."))
    assert pub is not None
    assert pub.is_medtech is True


def test_a61p_alone_is_a_pharmaceutical_use_not_a_device():
    """`A61P` is 「specific therapeutic activity of chemical compounds」 — a drug, not a device."""
    pub = parse_document(_doc(kind="B1", doc_number="4410786", date="20261209",
                              b540="3-(3-(4-CHLORBENZYL)-…", ipc=["C07D", "A61P", "A61K"],
                              b730="Chengdu Shibeikang"))
    assert pub is not None
    assert pub.is_medtech is False, (
        "counting A61P as a device mixes pharmaceutical patents into the device lineage")


def test_a_patent_carrying_both_a_device_and_a_compound_class_is_a_device():
    pub = parse_document(_doc(kind="B1", doc_number="2", date="20260101",
                              b540="COATED STENT", ipc=["A61F", "A61P"], b730="Acme"))
    assert pub is not None
    assert pub.is_medtech is True, "a device class is present, so it is a device"


def test_medtech_only_keeps_devices_and_drops_drugs():
    dev = parse_document(_doc(kind="B1", doc_number="3", date="20260101",
                              b540="CATHETER", ipc=["A61M"], b730="Acme"))
    drug = parse_document(_doc(kind="B1", doc_number="4", date="20260101",
                               b540="COMPOUND", ipc=["A61P"], b730="Acme"))
    kept = medtech_only([dev, drug])
    assert [p.doc_number for p in kept] == ["3"]


# ---------------------------------------------------------------- misc parsing
def test_the_publication_date_is_iso_formatted():
    pub = parse_document(_doc(kind="B1", doc_number="5", date="20261209",
                              b540="T", ipc=["A61B"], b730="Acme"))
    assert pub.publication_date == "2026-12-09"


def test_a_non_patent_payload_is_none_not_an_empty_patent():
    assert parse_document(b"<html><body>not a patent</body></html>") is None
    assert parse_document(b"not xml at all") is None


def test_claim_and_figure_counts_come_from_the_real_elements():
    pub = parse_document(_doc(kind="B1", doc_number="6", date="20260101",
                              b540="T", ipc=["A61B"], b730="Acme", claims=24, figures=21))
    assert pub is not None
    assert pub.claim_count == 24
    assert pub.figure_count == 21


def test_the_first_numbered_paragraph_is_the_technical_field():
    pub = parse_document(_doc(kind="B1", doc_number="7", date="20260101",
                              b540="T", ipc=["A61B"], b730="Acme"))
    assert pub is not None
    assert pub.first_paragraph == "The present invention relates to a test field."


# ---------------------------------------------------------------- sitemap parsing
def test_the_weekly_sitemap_lists_each_publication_once_despite_two_locs():
    """Each publication appears twice (a .pdf and a .html loc). Counting locs doubles every number."""
    xml = b"""<urlset>
    <url>
      <loc>https://data.epo.org/publication-server/rest/v1.2/publication-dates/2026-12-09/patents/EP4595857NWB1/document.pdf</loc>
      <loc>https://data.epo.org/publication-server/rest/v1.2/publication-dates/2026-12-09/patents/EP4595857NWB1/document.html</loc>
    </url>
    <url>
      <loc>https://data.epo.org/publication-server/rest/v1.2/publication-dates/2026-12-09/patents/EP4850564NWA1/document.html</loc>
    </url>
    </urlset>"""
    refs = publication_refs(xml)
    assert refs == [("2026-12-09", "EP4595857NWB1"), ("2026-12-09", "EP4850564NWA1")]


def test_the_sitemap_index_yields_day_and_url_pairs():
    xml = """<sitemapindex>
    <sitemap><loc>https://data.epo.org/publication-server/sitemap.1978-12-20.xml.gz</loc></sitemap>
    <sitemap><loc>https://data.epo.org/publication-server/sitemap.2026-12-09.xml.gz</loc></sitemap>
    </sitemapindex>"""
    pairs = week_sitemap_urls(xml)
    assert pairs[0][0] == "1978-12-20"
    assert pairs[-1][0] == "2026-12-09"
    assert len(pairs) == 2


def test_document_url_is_assembled_from_day_and_ident():
    url = document_url("2026-12-09", "EP4595857NWB1")
    assert url.endswith("/2026-12-09/patents/EP4595857NWB1/document.xml")
    assert url.startswith("https://data.epo.org/publication-server/")


def test_the_licence_is_recorded_with_every_record():
    pub = EpoPublication(ident="EP1", kind="B1", country="EP", doc_number="1")
    payload = pub.to_dict()
    assert payload["licence"] == patents_epo.LICENCE_STATUS
    assert payload["source"] == patents_epo.SOURCE_ID
    assert payload["licence"] == "open_no_explicit_licence"
