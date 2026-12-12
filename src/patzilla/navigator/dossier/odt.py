from io import BytesIO
from math import isfinite
from typing import cast

from PIL import Image
from lxml import etree as ET
from odfdo import Document, Paragraph, TOC, Element, Header, Section, Link, Frame
from odfdo.style_base import StyleBase

from patzilla.access.epo.ops.api import get_ops_biblio_data, ops_family_members, get_ops_image
from patzilla.access.generic.exceptions import is_http_error
from patzilla.navigator.dossier.base import Dossier, log
from patzilla.util.date import date_iso, parse_date_universal
from patzilla.util.numbers.common import decode_patent_number


class OpenDocumentDossier(Dossier):

    def __init__(self, data, client=None):
        super(OpenDocumentDossier, self).__init__(data)
        self.client = client
        self.writer = Document('text')
        self.section_counter = 1


    def create(self):

        # A memory buffer as storage backend
        buffer = BytesIO()
        self.filename = buffer

        # Create "cover" sheet
        self.write_cover_sheet()

        # Create "queries" sheet
        self.write_queries_sheet()

        # Create numberlist sheets
        self.write_numberlist_sheets()

        # Create  sheet
        self.write_cards()

        # Update the TOC
        self.toc.fill()
        # Save
        self.writer.save(buffer)

        # Get hold of buffer content
        payload = buffer.getvalue()
        return payload


    def write_cover_sheet(self):

        title = 'Dossier »{name}«'.format(name=self.data.project.name)
        subtitle = self.get_metadata()
        summary = self.get_summary()
        self.writer.body.append(Paragraph(title))
        for line in subtitle.split('\n'):
            self.writer.body.append(Paragraph(line))
        for line in summary.split('\n'):
            self.writer.body.append(Paragraph(line))
        self.toc = TOC("List of documents")
        self.writer.body.append(self.toc)

    def write_numberlist_sheets(self):
        pass

    def write_queries_sheet(self):

        # TODO: Add direct url links to queries

        self.writer.body.append(Paragraph("Queries", style="Biblio"))
        for query in self.data.get('queries', []):
            expression = str(query.get('query_expression') or 'unknown query')
            created = str(query.get('created') or 'unknown date')
            datasource = str(query.get('datasource') or 'unknown datasource')
            self.writer.body.append(Paragraph(
                "{} at {} ({})".format(expression, created, datasource)))

    def write_comment(self, number):
        comment_index = next(iter(self.df_comments[self.df_comments['document'] == number].index), -1)
        if comment_index >= 0:
            self.writer.body.append(Paragraph("Comment:", style="Biblio"))
            self.writer.body.append(Paragraph(self.df_comments['comment'][comment_index]))

    def write_cards(self):
        #self.df_documents.dropna(subset=['document'], inplace=True)

        #Create style for the section : two columns
        section_style = cast(StyleBase, Element.from_tag(
            (   '<style:style style:name="Sect1" style:family="section"><style:section-properties style:editable="false"><style:columns fo:column-count="2" fo:column-gap="0.497cm"><style:column style:rel-width="32767*" fo:start-indent="0cm" fo:end-indent="0.248cm"/><style:column style:rel-width="32768*" fo:start-indent="0.248cm" fo:end-indent="0cm"/></style:columns></style:section-properties></style:style>'
                )
            ))

        self.writer.insert_style(section_style, automatic=True)
        # Add page break before each new document
        style_header = cast(StyleBase, self.writer.get_style(family="paragraph", name_or_element="Heading_20_1"))
        style_header.set_properties(properties={
            "style:page-number":"auto",
            "fo:break-before":"page"},
            area="paragraph")
        style_header.set_properties(properties={
            "fo:font-size":"115%",
            "fo:font-weight":"bold"},
            area="text")
        # Style for bibliographic properties
        style_biblio = cast(StyleBase, Element.from_tag(
            (   '<style:style style:name="Biblio" style:family="paragraph" style:parent-style-name="Text_20_body" style:master-page-name=""><style:paragraph-properties style:page-number="auto"/><style:text-properties fo:font-size="115%" fo:font-weight="bold"/></style:style>'
                )
            ))
        self.writer.insert_style(style_biblio)
        style_horiz = cast(StyleBase, Element.from_tag(
            (   '<style:style style:name="Horizontal_20_Line" style:display-name="Horizontal Line" style:family="paragraph" style:parent-style-name="Standard" style:next-style-name="Text_20_body" style:class="html" style:master-page-name=""><style:paragraph-properties fo:margin-top="0cm" fo:margin-bottom="0.2cm" style:contextual-spacing="false" style:page-number="auto" fo:padding="0.05cm" fo:border-left="none" fo:border-right="none" fo:border-top="none" fo:border-bottom="0.74pt solid #000000" text:number-lines="false" text:line-number="0" style:join-border="false"/><style:text-properties fo:font-size="6pt" style:font-size-asian="6pt" style:font-size-complex="6pt"/></style:style>'
                )
            ))
        self.writer.insert_style(style_horiz)

        def rating_sort_key(document):
            """
            Sort documents by rating, most relevant first.

            Documents without a valid rating are placed at the end.
            Sorting is stable, so documents with equal ratings keep their order.
            """
            try:
                score = float(document.get("score"))
            except (TypeError, ValueError):
                return (1, 0.0)

            if not isfinite(score):
                return (1, 0.0)
            return (0, -score)

        for document in sorted(self.data.collections.rated, key=rating_sort_key):
            number = document.get("number")
            if number is None or not str(number).strip():
                log.warning("Skipping rated entry without document number")
                continue
            number = str(number).strip()

            self.writer.body.append(Header(1, number))

            log.info('Data acquisition for document {document}'.format(document=number))

            patent = decode_patent_number(number)

            # Recover "bibliographic" data (full-cycle)
            try:
                biblio_payload = get_ops_biblio_data(self.client, 'publication', number, xml=True)

            except Exception as ex:
                if not self.handle_exception(ex, 'biblio', number):
                    raise
                self.write_comment(number)
                continue
            namespace = "http://www.epo.org/exchange"
            self.u = len(namespace) + 2
            tree = ET.parse(BytesIO(biblio_payload.encode("utf-8")))

            # Titles
            for title in self.get_from_xml("invention-title", tree, parent="bibliographic-data"):
                language = (title.get("lang") or "-").upper()
                self.writer.body.append(Paragraph("{} ({})".format(title.text, language)))

            self.write_comment(number)

            section = Section(name=f"Section{self.section_counter}", style = "Sect1")
            self.section_counter += 1
            self.writer.body.append(Paragraph("", style="Horizontal_20_Line"))

            # Parties
            info = []
            xpath_search = '//{http://www.epo.org/exchange}applicant[@data-format="epodoc"]/{http://www.epo.org/exchange}applicant-name/{http://www.epo.org/exchange}name'
            for name in tree.findall(xpath_search):
                info.append(name.text)
            if len(info) > 0:
                section.append(Paragraph("Applicant:", style="Biblio"))
                for name in info:
                    section.append(Paragraph(name))
            info = []
            xpath_search = '//{http://www.epo.org/exchange}inventor[@data-format="epodoc"]/{http://www.epo.org/exchange}inventor-name/{http://www.epo.org/exchange}name'
            for name in tree.findall(xpath_search):
                info.append(name.text)
            if len(info) > 0:
                section.append(Paragraph("Inventor:", style="Biblio"))
                for name in info:
                    section.append(Paragraph(name))

            # Priorities
            info = []
            for node in self.get_from_xml("document-id", tree, parent="priority-claim", attr='document-id-type="epodoc"'):
                info.append(node)
            if len(info) > 0:
                self.print_document_id("Priority:", info, section)

            # Application number
            info = []
            for node in self.get_from_xml("document-id", tree, parent="application-reference", attr='document-id-type="epodoc"'):
                #if node['document-id-type'] == "epodoc":
                    info.append(node)
            if len(info) > 0:
                self.print_document_id("Filing:", info, section)

            # Publication number
            info = []
            for node in self.get_from_xml("document-id", tree, parent="publication-reference", attr='document-id-type="epodoc"'):
                info.append(node)
            if len(info) > 0:
                self.print_document_id("Publication:", info, section)

            # Classifications
            info = []
            for node in self.get_from_xml("patent-classification", tree, parent="patent-classifications"):
                info.append(node)

            ipc_classifications = []
            for node in self.get_from_xml("text", tree, parent="classification-ipc"):
                if node.text and node.text.strip():
                    ipc_classifications.append((node.text.strip(), "IPC"))
            for node in self.get_from_xml("text", tree, parent="classification-ipcr"):
                if node.text and node.text.strip():
                    ipc_classifications.append((node.text.strip(), "IPC-R"))

            if len(info) > 0 or len(ipc_classifications) > 0:
                self.print_classification("Classification:", info, section, ipc_classifications)

            # Other publications
            # Recover "family" data
            try:
                family = ops_family_members(self.client, number)
            except Exception as ex:
                if not is_http_error(ex, 404):
                    raise
                log.warning("Family data not found for %s", number)
            else:
                #if len(family) != 0:
                section.append(Paragraph("Other publications", style="Biblio"))
                for member in family.items:
                    if member['publication']['number-docdb'] != number:
                        link = Link(url=f"https://worldwide.espacenet.com/patent/search/publication/{member['publication']['number-docdb']}",
                                text=f"{member['publication']['number-docdb']}",
                                )
                        section.append(Paragraph(link))

            self.writer.body.append(section)
            self.writer.body.append(Paragraph("", style="Horizontal_20_Line"))

            # Abstract text
            for node in self.get_from_xml("p", tree, parent="abstract"):
                self.writer.body.append(Paragraph( "Abstract:", style="Biblio"))
                if node.text:
                    language = node.getparent().get('lang', '-').upper()
                    self.writer.body.append(Paragraph(f"({language}) {node.text}"))

            # Drawing
            for kind, image_format in (
                    ("FirstPageClipping", "png"),
                    ("Drawing", None),
                    ("FullDocumentDrawing", None),
            ):
                try:
                    image_payload = get_ops_image(self.client, patent, 1, kind, image_format)
                except Exception as ex:
                    if not is_http_error(ex, 404):
                        raise
                else:
                    break
            else:
                continue

            # Use "Drawing" for thumbnail
            drawing = BytesIO(image_payload)
            uri = self.writer.add_file(drawing)
            w, h = Image.open(drawing).size
            ratio = max(w / 20.0, h / 20.0)
            p = Paragraph("")
            p.append(Frame.image_frame(uri, size=( f"{w / ratio:.2f}cm", f"{h / ratio:.2f}cm"), anchor_type='paragraph'))
            self.writer.body.append(p)


    def get_from_xml(self, tag, tree, parent="*", attr=None):
        attr_query = ""
        parent_attr_query = ""
        if attr:
            attr_query = f"[@{attr}]"
        xpath_search = f"//{{http://www.epo.org/exchange}}{parent}/{{http://www.epo.org/exchange}}{tag}{attr_query}"
        return tree.findall(xpath_search)

    def print_document_id(self, title, info, section):
        section.append(Paragraph(title, style="Biblio"))
        for node in info:
            element_dict = { "date":"", "doc-number":"" }
            for element in node.iter():
                # remove namespace from the start string
                if element.tag[self.u:] == "date":
                    parsed_date = parse_date_universal(element.text)
                    element_dict["date"] = date_iso(parsed_date) if parsed_date else ""
                else:
                    element_dict[element.tag[self.u:]] = element.text
            section.append(Paragraph("No {} ({})".format(element_dict["doc-number"],
                        element_dict["date"])))


    def print_classification(self, title, info, section, ipc_classifications=None):
        section.append(Paragraph(title, style="Biblio"))
        collection = {}
        for node in info:
            element_dict = { "classification-scheme":"",
                            "section":"",
                            "class":"",
                            "subclass":"",
                            "main-group":"",
                            "subgroup":"",
                            "generating-office":"",
                            "classification-symbol":"",
                            "office":"",
                            }
            for element in node.iter():
                # remove namespace from the start string
                if element.tag[self.u:] != "classification-scheme":
                    element_dict[element.tag[self.u:]] = element.text
                else:
                    element_dict[element.tag[self.u:]] = element.get("scheme")
                    element_dict["office"] = element.get("office")
            if element_dict["classification-scheme"] in ("CPCI", "CPC", "CPCNO"):
                symbol = f'{element_dict["section"]}{element_dict["class"]}{element_dict["subclass"]}{element_dict["main-group"]}/{element_dict["subgroup"]}'
                office = element_dict["generating-office"] or ""
            else:
                symbol = element_dict["classification-symbol"]
                office = element_dict["office"] or ""
            if symbol in collection.keys():
                collection[symbol].append(office)
            else:
                collection[symbol] = [office,]
        for symbol, scheme in ipc_classifications or []:
            collection.setdefault(symbol, []).append(scheme)
        for symbol, offices in collection.items():
            offices = ", ".join(office for office in offices if office)
            if offices:
                section.append(Paragraph(f'- {symbol} ({offices})'))
            else:
                section.append(Paragraph(f'- {symbol}'))
