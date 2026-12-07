from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from munch import munchify
from starlette.exceptions import HTTPException

from patzilla.navigator.dossier import odt as dossier_module
from patzilla.navigator.dossier.odt import OpenDocumentDossier
from patzilla.navigator.dossier.base import Dossier


def test_odt_contains_document_details(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
    <abstract lang="en"><p>Test abstract</p></abstract>
  </exchange-document>
</exchange-documents>
"""
    get_biblio = Mock(return_value=biblio)
    get_family = Mock(return_value=SimpleNamespace(items=[]))
    get_image = Mock(side_effect=HTTPException(404))
    client = Mock()

    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(dossier_module, "ops_family_members", get_family)
    monkeypatch.setattr(dossier_module, "get_ops_image", get_image)

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        assert archive.read("mimetype") == b"application/vnd.oasis.opendocument.text"
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())
        assert "Test project" in text
        assert "EP0007054A1" in text
        assert "A test invention" in text
        assert "Relevant document" in text
        assert "Test abstract" in text
        assert "12 hits in total" in text

    get_biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)
    get_family.assert_called_once_with(client, "EP0007054A1")
    assert get_image.call_count == 3  # All image alternatives returned 404.


def test_odt_title_without_language(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title>A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())

    assert "A test invention (-)" in text


def test_odt_orders_documents_by_rating(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    dossier_data["collections"]["rated"] = [
        {"number": "EP1000001A1", "score": 1},
        {"number": "EP1000002A1", "score": 3},
        {"number": "EP1000003A1", "score": 2},
        {"number": "EP1000004A1", "score": 3},
        {"number": "EP1000005A1"},
        {"number": "EP1000006A1", "score": "2"},
        {"number": "EP1000007A1", "score": None},
        {"number": "EP1000008A1", "score": "invalid"},
    ]

    get_biblio = Mock(return_value=biblio)
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    # Highest ratings come first. Equal ratings and missing or invalid
    # ratings keep their original order.
    expected = [
        "EP1000002A1",
        "EP1000004A1",
        "EP1000003A1",
        "EP1000006A1",
        "EP1000001A1",
        "EP1000005A1",
        "EP1000007A1",
        "EP1000008A1",
    ]
    assert [call.args[2] for call in get_biblio.call_args_list] == expected

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))

    text_ns = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    headings = [
        "".join(node.itertext())
        for node in content.iter(f"{{{text_ns}}}h")
    ]
    assert headings == expected


def test_odt_skips_rated_entries_without_document_number(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    dossier_data["collections"]["rated"] = [
        {"number": None, "score": 3},
        {"number": "   ", "score": 2},
        {"number": "EP0007054A1", "score": 1},
    ]

    get_biblio = Mock(return_value=biblio)
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())

    assert "EP0007054A1" in text
    get_biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)


def test_odt_keeps_comment_when_biblio_missing(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    get_biblio = Mock(side_effect=HTTPException(404))
    get_family = Mock()
    get_image = Mock()
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(dossier_module, "ops_family_members", get_family)
    monkeypatch.setattr(dossier_module, "get_ops_image", get_image)

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())

    assert "EP0007054A1" in text
    assert "Relevant document" in text
    get_biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)
    get_family.assert_not_called()
    get_image.assert_not_called()


def test_odt_propagates_biblio_server_errors(dossier_data, monkeypatch):
    error = HTTPException(503)
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(side_effect=error))

    with pytest.raises(HTTPException) as exc_info:
        OpenDocumentDossier(dossier_data, client=Mock()).create()

    assert exc_info.value is error


def test_odt_handles_missing_query_metadata(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    dossier_data["queries"][0]["created"] = None
    dossier_data["queries"][0]["query_expression"] = 123
    dossier_data["queries"][0]["datasource"] = 123

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())

    assert "123 at unknown date (123)" in text


@pytest.mark.parametrize("error_kind", ["http404", "service404", "service503"])
def test_odt_family_lookup_errors(dossier_data, monkeypatch, error_kind):
    from xml.etree import ElementTree

    from patzilla.access.generic.exceptions import ServiceError

    first_number = "EP0007054A1"
    second_number = "EP0666666A2"
    dossier_data["collections"]["rated"].append(
        {"number": second_number, "score": 1}
    )

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
      <applicant data-format="epodoc">
        <applicant-name><name>Test applicant</name></applicant-name>
      </applicant>
    </bibliographic-data>
    <abstract lang="en"><p>Test abstract</p></abstract>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))

    if error_kind == "http404":
        error = HTTPException(404)
    else:
        status_code = 404 if error_kind == "service404" else 503
        error = ServiceError(
            "ops-family", "test", "family lookup failed", status_code=status_code
        )

    def get_family(ops_client, number):
        assert ops_client is client
        if number == first_number:
            return SimpleNamespace(items=[])
        assert number == second_number
        raise error

    family_lookup = Mock(side_effect=get_family)
    image_lookup = Mock(side_effect=HTTPException(404))
    monkeypatch.setattr(dossier_module, "ops_family_members", family_lookup)
    monkeypatch.setattr(dossier_module, "get_ops_image", image_lookup)

    if error_kind == "service503":
        with pytest.raises(ServiceError) as exc_info:
            OpenDocumentDossier(dossier_data, client=client).create()

        assert exc_info.value is error
        return

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        assert archive.read("mimetype") == b"application/vnd.oasis.opendocument.text"
        content = ElementTree.fromstring(archive.read("content.xml"))
        text = " ".join(content.itertext())

    assert first_number in text
    assert second_number in text
    assert text.count("A test invention") == 2
    assert text.count("Test applicant") == 2
    assert text.count("Test abstract") == 2
    assert family_lookup.call_count == 2
    assert image_lookup.call_count == 6  # All image alternatives for each card.


def test_odt_embeds_full_document_drawing_fallback(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    from PIL import Image

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    image_buffer = BytesIO()
    Image.new("RGB", (4, 4), "black").save(image_buffer, format="TIFF")
    image_bytes = image_buffer.getvalue()

    get_image = Mock(side_effect=[
        HTTPException(404),
        HTTPException(404),
        image_bytes,
    ])
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", get_image)

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    assert [entry.args[2:] for entry in get_image.call_args_list] == [
        (1, "FirstPageClipping", "png"),
        (1, "Drawing", None),
        (1, "FullDocumentDrawing", None),
    ]

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))
        image = content.find(
            ".//{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}image"
        )
        assert image is not None
        href = image.get("{http://www.w3.org/1999/xlink}href")
        assert href is not None
        assert archive.read(href) == image_bytes


def test_odt_document_ids(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <priority-claims>
        <priority-claim>
          <document-id document-id-type="epodoc">
            <doc-number>12345678</doc-number>
            <date>20200131</date>
          </document-id>
        </priority-claim>
        <priority-claim>
          <document-id document-id-type="epodoc">
            <doc-number>87654321</doc-number>
          </document-id>
        </priority-claim>
      </priority-claims>
      <application-reference>
        <document-id document-id-type="epodoc">
          <doc-number>11223344</doc-number>
          <date>20210215</date>
        </document-id>
        <document-id document-id-type="docdb">
          <doc-number>ignored-docdb-number</doc-number>
        </document-id>
      </application-reference>
      <publication-reference>
        <document-id document-id-type="epodoc">
          <doc-number>55667788</doc-number>
          <date>20220320</date>
        </document-id>
      </publication-reference>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))

    text_namespace = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    paragraphs = [
        "".join(node.itertext())
        for node in content.iter(f"{{{text_namespace}}}p")
    ]

    expected_sections = {
        "Priority:": ["No 12345678 (2020-01-31)", "No 87654321 ()"],
        "Filing:": ["No 11223344 (2021-02-15)"],
        "Publication:": ["No 55667788 (2022-03-20)"],
    }
    for label, identifiers in expected_sections.items():
        start = paragraphs.index(label)
        assert paragraphs[start + 1 : start + 1 + len(identifiers)] == identifiers

    assert "ignored-docdb-number" not in " ".join(paragraphs)


def test_odt_contains_inventors(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <applicant data-format="epodoc">
        <applicant-name><name>Test Applicant</name></applicant-name>
      </applicant>
      <inventor data-format="epodoc">
        <inventor-name><name>Ada Inventor</name></inventor-name>
      </inventor>
      <inventor data-format="epodoc">
        <inventor-name><name>Grace Inventor</name></inventor-name>
      </inventor>
      <inventor data-format="docdb">
        <inventor-name><name>Ignored Inventor</name></inventor-name>
      </inventor>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))

    ns = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
    section = content.find(".//text:section[@text:name='Section1']", ns)
    assert section is not None

    paragraphs = [
        "".join(paragraph.itertext())
        for paragraph in section.findall("./text:p", ns)
    ]
    assert paragraphs.count("Inventor:") == 1
    index = paragraphs.index("Inventor:")
    assert paragraphs[index + 1:index + 3] == ["Ada Inventor", "Grace Inventor"]
    assert "Ignored Inventor" not in paragraphs


@pytest.mark.parametrize("scheme", ["CPCI", "CPC", "CPCNO"])
def test_odt_classifications(dossier_data, monkeypatch, scheme):
    from xml.etree import ElementTree

    def cpc(office):
        return f"""
        <patent-classification>
          <classification-scheme scheme="{scheme}" office="XX"/>
          <section>A</section>
          <class>01</class>
          <subclass>B</subclass>
          <main-group>1</main-group>
          <subgroup>00</subgroup>
          <generating-office>{office}</generating-office>
        </patent-classification>
        """

    def ipc(office):
        return f"""
        <patent-classification>
          <classification-scheme scheme="IPC" office="{office}"/>
          <classification-symbol>H01M10/0525</classification-symbol>
        </patent-classification>
        """

    biblio = f"""\
    <exchange-documents xmlns="http://www.epo.org/exchange">
      <exchange-document>
        <bibliographic-data>
          <patent-classifications>
            {cpc("EP")}
            {cpc("US")}
            {ipc("EP")}
            {ipc("WO")}
          </patent-classifications>
        </bibliographic-data>
      </exchange-document>
    </exchange-documents>
    """

    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))

    text_ns = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    paragraphs = [
        "".join(node.itertext())
        for node in content.iter(f"{{{text_ns}}}p")
    ]
    assert "Classification:" in paragraphs
    assert paragraphs.count("- A01B1/00 (EP, US)") == 1
    assert paragraphs.count("- H01M10/0525 (EP, WO)") == 1


def test_odt_ipc_classifications(dossier_data, monkeypatch):
    from xml.etree import ElementTree

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <classification-ipc>
        <text>H01M10/0525</text>
      </classification-ipc>
      <classifications-ipcr>
        <classification-ipcr><text>G01F1/00</text></classification-ipcr>
      </classifications-ipcr>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", Mock(return_value=biblio))
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    payload = OpenDocumentDossier(dossier_data, client=client).create()

    with ZipFile(BytesIO(payload)) as archive:
        content = ElementTree.fromstring(archive.read("content.xml"))

    text_ns = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    paragraphs = [
        "".join(node.itertext())
        for node in content.iter(f"{{{text_ns}}}p")
    ]
    assert "Classification:" in paragraphs
    assert paragraphs.count("- H01M10/0525 (IPC)") == 1
    assert paragraphs.count("- G01F1/00 (IPC-R)") == 1


@pytest.mark.parametrize("status", [404, 503])
def test_odt_ep_a4_nested_family_errors(dossier_data, monkeypatch, status):
    from uuid import uuid4
    from xml.etree import ElementTree

    from patzilla.access.epo.ops import api as ops

    # Use a unique synthetic number to avoid a cached image inquiry.
    number_without_kind = f"EP{uuid4().int}"
    number = f"{number_without_kind}A4"
    dossier_data["collections"]["rated"] = [{"number": number, "score": 2}]

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
  </exchange-document>
</exchange-documents>
"""
    client = Mock()
    get_biblio = Mock(return_value=biblio)
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)

    # The report's direct family lookup has no family data.
    def report_family_lookup(ops_client, document_number):
        assert ops_client is client
        assert document_number == number
        raise HTTPException(404)

    report_family = Mock(side_effect=report_family_lookup)
    monkeypatch.setattr(dossier_module, "ops_family_members", report_family)

    # The image lookup performs a separate family lookup for EP A4.
    nested_error = HTTPException(status)

    def image_family_lookup(ops_client, document_number):
        assert ops_client is client
        assert document_number == number_without_kind
        raise nested_error

    image_family = Mock(side_effect=image_family_lookup)
    monkeypatch.setattr(ops, "ops_family_members", image_family)

    if status == 503:
        with pytest.raises(HTTPException) as exc_info:
            OpenDocumentDossier(dossier_data, client=client).create()

        assert exc_info.value is nested_error
        assert image_family.call_count == 1
    else:
        payload = OpenDocumentDossier(dossier_data, client=client).create()

        with ZipFile(BytesIO(payload)) as archive:
            assert archive.read("mimetype") == (
                b"application/vnd.oasis.opendocument.text"
            )
            content = ElementTree.fromstring(archive.read("content.xml"))
            text = " ".join(content.itertext())

        assert number in text
        assert "A test invention" in text
        assert image_family.call_count == 3

    get_biblio.assert_called_once_with(client, "publication", number, xml=True)
    report_family.assert_called_once_with(client, number)
    assert [call.args[1] for call in image_family.call_args_list] == [
        number_without_kind
    ] * image_family.call_count


@pytest.mark.parametrize(
    "odt_selected",
    [True, False, None],
    ids=["selected", "unselected", "omitted"],
)
def test_zip_odt_report(dossier_data, monkeypatch, odt_selected):
    from xml.etree import ElementTree

    from patzilla.navigator.dossier import odt as dossier_module

    biblio = """\
<exchange-documents xmlns="http://www.epo.org/exchange">
  <exchange-document>
    <bibliographic-data>
      <invention-title lang="en">A test invention</invention-title>
    </bibliographic-data>
    <abstract lang="en"><p>Test abstract</p></abstract>
  </exchange-document>
</exchange-documents>
"""
    get_biblio = Mock(return_value=biblio)
    client = Mock()
    monkeypatch.setattr(dossier_module, "get_ops_biblio_data", get_biblio)
    monkeypatch.setattr(
        dossier_module, "ops_family_members", Mock(return_value=SimpleNamespace(items=[]))
    )
    monkeypatch.setattr(dossier_module, "get_ops_image", Mock(side_effect=HTTPException(404)))

    report = {"xlsx": False, "pdf": False, "csv": True, "json": False}
    if odt_selected is not None:
        report["odt"] = odt_selected

    options = munchify({
        "report": report,
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    payload = Dossier(dossier_data).to_zip(client=client, options=options)

    with ZipFile(BytesIO(payload)) as archive:
        assert b"EP0007054A1" in archive.read("report/csv/02-documents.csv")
        odt_name = "report/@dossier.odt"

        if odt_selected:
            with ZipFile(BytesIO(archive.read(odt_name))) as odt:
                assert odt.read("mimetype") == b"application/vnd.oasis.opendocument.text"
                content = ElementTree.fromstring(odt.read("content.xml"))
                text = " ".join(content.itertext())
                assert "Test project" in text
                assert "A test invention" in text
                assert "Relevant document" in text
            get_biblio.assert_called_once_with(client, "publication", "EP0007054A1", xml=True)
        else:
            assert odt_name not in archive.namelist()
            get_biblio.assert_not_called()


def test_zip_odt_failure_notice(dossier_data, monkeypatch):
    class FailingDossier:
        def __init__(self, data, client=None):
            pass

        def create(self):
            raise RuntimeError("ODT rendering failed")

    monkeypatch.setattr(
        "patzilla.navigator.dossier.odt.OpenDocumentDossier", FailingDossier
    )

    options = munchify({
        "report": {"xlsx": False, "pdf": False, "csv": False, "json": False, "odt": True},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    payload = Dossier(dossier_data).to_zip(client=Mock(), options=options)

    with ZipFile(BytesIO(payload)) as archive:
        assert "report/@dossier.odt" not in archive.namelist()
        report = archive.read("report/@report.txt").decode("utf-8")

    assert report == "Failed report artifacts (1):\nodt"


def test_zip_odt_requires_client(dossier_data):
    options = munchify({
        "report": {"xlsx": False, "pdf": False, "csv": False, "json": False, "odt": True},
        "media": {
            "pdf": False, "biblio": False, "description": False,
            "claims": False, "register": False, "family": False,
        },
    })

    with pytest.raises(ValueError, match="requires an OPS client"):
        Dossier(dossier_data).to_zip(options=options)
