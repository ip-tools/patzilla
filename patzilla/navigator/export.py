# -*- coding: utf-8 -*-
# (c) 2016-2018 Andreas Motl <andreas.motl@ip-tools.org>
import os
import json
import string
import logging
from typing import cast

import pandas
import numpy
import html2text
import where
import envoy
from io import BytesIO
from math import isfinite
from textwrap import dedent

from cornice.renderer import JSONError
from lxml import etree as ET
from munch import munchify, Munch
from json.encoder import JSONEncoder
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
from collections import OrderedDict

from odfdo.style_base import StyleBase
from pyramid.threadlocal import get_current_request
from xlsxwriter.worksheet import Worksheet
from pyramid.httpexceptions import HTTPError, HTTPNotFound
from patzilla.access.generic.pdf import pdf_ziparchive_add
from patzilla.access.epo.ops.api import ops_description, get_ops_biblio_data, get_ops_image, ops_register, ops_claims, \
    ops_family_members, ops_family_inpadoc
from patzilla.access.generic.exceptions import ignored
from patzilla.util.date import humanize_date_english, date_iso, parse_date_universal
from patzilla.util.numbers.common import decode_patent_number, encode_epodoc_number
from patzilla.util.python import exception_traceback
from patzilla.util.python.system import find_program_candidate
from odfdo import Document, Paragraph, Section, Style, Text, Header, Element, Frame, TOC, Link
from PIL import Image

log = logging.getLogger(__name__)

class Dossier:

    summary_template = dedent("""
        Summary

        The research about »{project_name}«
        started on {project_created} and was
        most recently updated on {project_modified}.

        {queries_count} search queries were conducted
        across {datasource_count} data sources ({datasource_list})
        and yielded {total_search_count} hits in total.

        {total_review_count} documents were reviewed:
            {rated_count} documents have been rated, {dismissed_count} have been dismissed and
            {seen_count} documents were visited without putting any rating on them.

        {comments_count} comments were made.
        """).strip()

    def __init__(self, data):
        self.data = munchify(data)
        self.prepare_dataframes()
        self.make_metadata()

    def make_metadata(self):

        self.metadata = ReportMetadata()

        self.metadata.set('producer', 'IP Navigator')

        # Project metadata
        self.metadata.set('project_name',     self.data.project.name)
        self.metadata.set('project_created',  humanize_date_english(self.data.project.created))
        self.metadata.set('project_modified', humanize_date_english(self.data.project.modified))
        if 'user' in self.data and self.data.user:
            if 'fullname' in self.data.user:
                self.metadata.set('author_name',  self.data.user.fullname)
            if 'username' in self.data.user:
                self.metadata.set('author_email', self.data.user.username)

        # Project-associated metadata
        self.metadata.set('queries_count',    len(self.data.project.queries))
        self.metadata.set('comments_count',   len(self.data.comments))

        # Collection metadata
        self.metadata.set('rated_count',      len(self.data.collections.rated))
        self.metadata.set('dismissed_count',  len(self.data.collections.dismissed))
        self.metadata.set('seen_count',       len(self.data.collections.seen))

        # Unique list of data sources
        datasources = list(self.df_queries.datasource.unique())
        self.metadata.set('datasource_list', ', '.join(datasources))
        self.metadata.set('datasource_count', len(datasources))

        # Totals
        self.metadata.set('total_search_count', int(self.df_queries.hits.sum()))
        self.metadata.set('total_review_count',
            self.metadata['rated_count'] + self.metadata['dismissed_count'] + self.metadata['seen_count'])

        #print 'metadata:'; pprint(self.metadata)

    def prepare_dataframes(self):

        # Main DataFrame for aggregating sub results
        # Aggregate all results
        lst = []
        for collection_name in ['rated', 'dismissed', 'seen']:

            # Wrap entries into DataFrame
            entries = self.data.collections[collection_name]
            df = pandas.DataFrame(entries, columns=['number', 'score', 'dismiss', 'seen', 'timestamp', 'url'])  # ty: ignore[invalid-argument-type,unused-ignore-comment,unused-ignore-comment]
            df.rename(columns={'number': 'document'}, inplace=True)
            lst.append(df)
        self.df_documents = pandas.concat(lst)

        # Amend "NaN" boolean values to "False"
        self.df_documents['seen'].fillna(value=False, inplace=True)
        self.df_documents['dismiss'].fillna(value=False, inplace=True)

        # Cast to boolean type
        self.df_documents['seen']      = self.df_documents['seen'].astype('bool')
        self.df_documents['dismiss']   = self.df_documents['dismiss'].astype('bool')


        # Queries
        queries = list(map(self.query_criteria_smoother, self.data.get('queries', [])))
        self.df_queries = pandas.DataFrame(queries, columns=['criteria', 'query_expression', 'result_count', 'datasource', 'created'])  # ty: ignore[invalid-argument-type,unused-ignore-comment,unused-ignore-comment]
        self.df_queries.rename(columns={'query_expression': 'expression', 'result_count': 'hits', 'created': 'timestamp'}, inplace=True)


        # Comments
        self.df_comments = pandas.DataFrame(self.data.get('comments'), columns=['parent', 'text', 'modified'])  # ty: ignore[invalid-argument-type,unused-ignore-comment,unused-ignore-comment]
        self.df_comments.rename(columns={'parent': 'document', 'text': 'comment', 'modified': 'timestamp'}, inplace=True)


    @staticmethod
    def query_criteria_smoother(entry):
        criteria = entry.get('query_data', {}).get('criteria')
        entry['criteria'] = json.dumps(criteria)
        try:
            entry['result_count'] = int(entry['result_count'])
        except:
            pass
        return entry

    def format_with_metadata(self, template):
        return string.Formatter().vformat(template, (), self.metadata)

    def generate_with_metadata(self, template, **more_kwargs):
        metadata = self.metadata.copy()
        metadata.update(more_kwargs)
        formatter = EmphasizingFormatterGenerator()
        return formatter.vgenerate(template, (), metadata)

    def get_summary(self):
        output = self.format_with_metadata(self.summary_template)
        return output

    def get_metadata(self):
        return self.format_with_metadata(
            'Author:   {author_name} <{author_email}>\n'
            'Created:  {project_created}\n'
            'Updated:  {project_modified}\n'
            'Producer: {producer}')

    @staticmethod
    def to_csv(dataframe):
        # Serialize as CSV
        buffer = BytesIO()
        dataframe.to_csv(buffer, index=False, encoding='utf-8')
        payload = buffer.getvalue()
        return payload

    @staticmethod
    def to_json(dataframe):
        return json.dumps(dataframe.to_dict(orient='records'), indent=4, cls=PandasJSONEncoder)
        #return dataframe.to_json(orient='records', date_format='iso')

    def to_zip(self, request=None, options=None):
        """
         u'options': {u'media': {u'biblio': False,
                                 u'claims': False,
                                 u'description': False,
                                 u'pdf': True,
                                 u'register': False},
                      u'report': {u'csv': True,
                                  u'json': True,
                                  u'pdf': False,
                                  u'xlsx': False}},
        """

        # TODO: Text representations for biblio, register, family
        # TODO: PDF Extracts

        options = options or munchify({'report': {}, 'media': {}})


        # Remove entries with empty/undefined document numbers
        self.df_documents.dropna(subset=['document'], inplace=True)

        # Reject entries with `seen == True`.
        #filtered = self.df_documents[(self.df_documents.seen == False)]

        # Use all documents 1:1.
        filtered = self.df_documents

        documents = list(filtered.document)

        buffer = BytesIO()
        with ZipFile(buffer, 'w', ZIP_DEFLATED) as zipfile:

            # FIXME: Add TERMS (liability waiver) and more...
            zipfile.writestr('@readme.txt', 'Zip archive created by IP Navigator.')

            # Add text summary
            zipfile.writestr('@metadata.txt', self.get_metadata().encode('utf-8'))
            zipfile.writestr('@summary.txt', self.get_summary().encode('utf-8'))


            # Report files
            # ------------

            # Add Workbook
            workbook_payload = None
            if options.report.xlsx:
                workbook_payload = DossierXlsx(self.data).create()
                zipfile.writestr('report/@dossier.xlsx', workbook_payload)

            # Add report in ODT format
            if options.report.get("odt", False):
                try:
                    zipfile.writestr('report/@dossier.odt', DossierText(self.data).create())
                except Exception as ex:
                    log.error('Rendering dossier to ODT failed. ' \
                              'Exception: {ex}\n{trace}'.format(ex=ex, trace=exception_traceback()))

            # Add Workbook in PDF format
            if options.report.pdf:
                try:
                    zipfile.writestr('report/@dossier.pdf', DossierXlsx(self.data).to_pdf(payload=workbook_payload))
                except Exception as ex:
                    log.error('Rendering dossier to PDF failed. ' \
                              'Exception: {ex}\n{trace}'.format(ex=ex, trace=exception_traceback()))

            # Add CSV
            if options.report.csv:
                zipfile.writestr('report/csv/01-queries.csv', self.to_csv(self.df_queries))
                zipfile.writestr('report/csv/02-documents.csv', self.to_csv(self.df_documents))
                zipfile.writestr('report/csv/03-comments.csv', self.to_csv(self.df_comments))


            # Add JSON
            if options.report.json:
                zipfile.writestr('report/json/01-queries.json', self.to_json(self.df_queries))
                zipfile.writestr('report/json/02-documents.json', self.to_json(self.df_documents))
                zipfile.writestr('report/json/03-comments.json', self.to_json(self.df_comments))


            # Media files
            # -----------

            # OPS does not offer full texts for all authorities.
            # FIXME: This should go to some configuration setting.
            fulltext_countries_excluded_ops = ['BE', 'CN', 'DD', 'DE', 'FR', 'HU', 'JP', 'LU', 'KR', 'RU', 'PT', 'TR', 'US']

            # Add full PDF documents
            if options.media.pdf:
                pdf_ziparchive_add(zipfile, documents, path='media/pdf')

            # Add XML data
            # TODO: Add @report.txt for reflecting missing documents, differentiate between different XML kinds.
            # TODO: Add more TEXT formats (.abstract.txt, .biblio.txt, .register.txt)
            # TODO: Add ST.36 XML; e.g. from https://register.epo.org/download?number=EP08835045&tab=main&xml=st36
            # via https://register.epo.org/application?number=EP08835045
            # TODO: Add equivalents, e.g. http://ops.epo.org/3.1/rest-services/published-data/publication/epodoc/EP1000000/equivalents/biblio
            status = OrderedDict()
            for document in documents:

                if not document or not document.strip():
                    continue

                log.info('Data acquisition for document {document}'.format(document=document))

                status.setdefault(document, OrderedDict())
                patent = decode_patent_number(document)

                # Add XML "bibliographic" data (full-cycle)
                if options.media.biblio:
                    try:
                        biblio_payload = get_ops_biblio_data('publication', document, xml=True)
                        zipfile.writestr('media/xml/{document}.biblio.xml'.format(document=document), biblio_payload)
                        status[document]['biblio'] = True

                    except Exception as ex:
                        status[document]['biblio'] = False
                        self.handle_exception(ex, 'biblio', document)

                    self.clear_request_errors(request)

                # Add XML "description" full text data
                # OPS does not have full texts for US, ...
                if options.media.description:
                    status[document]['description'] = False
                    if patent.country not in fulltext_countries_excluded_ops:
                        try:
                            # Write XML
                            document_number = encode_epodoc_number(patent)
                            description_payload = ops_description(document_number, xml=True)
                            zipfile.writestr('media/xml/{document}.description.xml'.format(document=document), description_payload)
                            status[document]['description'] = True

                            # Write TEXT
                            with ignored():
                                text_payload = self.get_fulltext(description_payload, 'description')
                                if text_payload:
                                    zipfile.writestr('media/txt/{document}.description.txt'.format(document=document), text_payload.encode('utf-8'))

                        except Exception as ex:
                            self.handle_exception(ex, 'description', document)

                    self.clear_request_errors(request)

                # Add XML "claims" full text data
                # OPS does not have full texts for US, ...
                if options.media.claims:
                    status[document]['claims'] = False
                    if patent.country not in fulltext_countries_excluded_ops:
                        try:
                            # Write XML
                            document_number = encode_epodoc_number(patent)
                            claims_payload = ops_claims(document_number, xml=True)
                            zipfile.writestr('media/xml/{document}.claims.xml'.format(document=document), claims_payload)
                            status[document]['claims'] = True

                            # Write TEXT
                            with ignored():
                                text_payload = self.get_fulltext(claims_payload.replace('<claim-text>', '<p>').replace('</claim-text>', '</p>'), 'claims')
                                if text_payload:
                                    zipfile.writestr('media/txt/{document}.claims.txt'.format(document=document), text_payload.encode('utf-8'))

                        except Exception as ex:
                            self.handle_exception(ex, 'claims', document)

                    self.clear_request_errors(request)

                # Add XML register data
                if options.media.register:

                    try:
                        register_payload = ops_register('publication', document, xml=True)
                        zipfile.writestr('media/xml/{document}.register.xml'.format(document=document), register_payload)
                        status[document]['register'] = True

                    except Exception as ex:
                        status[document]['register'] = False
                        self.handle_exception(ex, 'register', document)

                    self.clear_request_errors(request)

                # Add XML family data
                if options.media.family:
                    try:
                        document_number = encode_epodoc_number(patent, options={'nokind': True})
                        family_payload = ops_family_inpadoc('publication', document_number, 'biblio', xml=True)
                        zipfile.writestr('media/xml/{document}.family.xml'.format(document=document), family_payload)
                        status[document]['family'] = True

                    except Exception as ex:
                        status[document]['family'] = False
                        self.handle_exception(ex, 'family', document)

                    self.clear_request_errors(request)


            #from pprint import pprint; print '====== status:'; pprint(status)



            # Generate report
            # ---------------

            # TODO: Format more professionally incl. generator description
            # TODO: Unify with "pdf_universal_multi"

            delivered_items = []
            missing_items = []
            for document, kinds in status.items():
                delivered = []
                missing = []
                for kind, ok in kinds.items():
                    if ok:
                        delivered.append(kind)
                    else:
                        missing.append(kind)

                if delivered:
                    item = '{document:20}{delivered}'.format(document=document, delivered=', '.join(delivered))
                    delivered_items.append(item)
                if missing:
                    item = '{document:20}{missing}'.format(document=document, missing=', '.join(missing))
                    missing_items.append(item)

            if delivered_items or missing_items:

                report_template = dedent("""
                Delivered artifacts ({delivered_count}):
                {delivered_files}

                Missing artifacts ({missing_count}):
                {missing_files}
                """).strip()

                report = report_template.format(
                    delivered_count=len(delivered_items),
                    missing_count=len(missing_items),
                    delivered_files='\n'.join(delivered_items),
                    missing_files='\n'.join(missing_items),
                )
                log.info('Export report:\n{report}'.format(report=report))
                zipfile.writestr('media/xml/@report.txt', report)

        payload = buffer.getvalue()

        return payload

    def handle_exception(self, ex, service_name, document):
        if isinstance(ex, (JSONError, HTTPError)) and hasattr(ex, 'status_int') and ex.status_int == 404:
            log.warning('XML({service_name}, {document}) not found'.format(service_name=service_name, document=document))

            # Signal exception has been handled (ignored)
            return True
        else:
            log.warning('XML({service_name}, {document}) failed. ' \
                        'Exception:\n{trace}'.format(service_name=service_name, document=document, trace=exception_traceback()))

        # Signal exception should be re-raised, maybe
        return False

    @staticmethod
    def clear_request_errors(request):
        # Reset cornice error store to prevent errors adding up on bulkyfied OPS requests
        del request.errors[:]

    @staticmethod
    def get_fulltext(payload, what):

        xpath_lang = '/ops:world-patent-data/ftxt:fulltext-documents/ftxt:fulltext-document/ftxt:{what}/@lang'.format(what=what)
        xpath_content = '/ops:world-patent-data/ftxt:fulltext-documents/ftxt:fulltext-document/ftxt:{what}'.format(what=what)
        namespaces = {'ops': 'http://ops.epo.org', 'ftxt': 'http://www.epo.org/fulltext'}

        tree = ET.parse(BytesIO(payload))
        #print 'tree:'; pprint(tree)

        lang = tree.xpath(xpath_lang, namespaces=namespaces)
        #print 'lang:', lang

        elements = tree.xpath(xpath_content, namespaces=namespaces)
        if elements and elements[0]:
            return html2text.html2text(ET.tostring(elements[0]).decode('utf-8'))


class PandasJSONEncoder(JSONEncoder):

    def default(self, o):
        """Implement this method in a subclass such that it returns
        a serializable object for ``o``, or calls the base implementation
        (to raise a ``TypeError``).

        For example, to support arbitrary iterators, you could
        implement default like this::

            def default(self, o):
                try:
                    iterable = iter(o)
                except TypeError:
                    pass
                else:
                    return list(iterable)
                # Let the base class default method raise the TypeError
                return JSONEncoder.default(self, o)

        """
        if isinstance(o, numpy.bool_):
            return bool(o)

        raise TypeError(repr(o) + " is not JSON serializable")


class DossierXlsx(Dossier):

    def __init__(self, data):
        super(DossierXlsx, self).__init__(data)
        self.writer = pandas.ExcelWriter('temp.xlsx', engine='xlsxwriter')
        self.workbook = self.writer.book
        add_worksheet_monkeypatch(self.workbook)

        self.format_wrap_top = self.workbook.add_format()
        self.format_wrap_top.set_text_wrap()
        self.format_wrap_top.set_align('top')

        self.format_small_font = self.workbook.add_format({'align': 'vcenter', 'font_size': 9})
        self.format_small_font_align_top = self.workbook.add_format({'align': 'top', 'font_size': 9})

    def create(self):

        # A memory buffer as ExcelWriter storage backend
        buffer = BytesIO()
        self.workbook.filename = buffer

        # Create "cover" sheet
        self.write_cover_sheet()

        # Create "queries" sheet
        self.write_queries_sheet()

        # Create numberlist sheets
        self.write_numberlist_sheets()

        # Create "comments" sheet
        self.write_comments_sheet()

        # Save/persist ExcelWriter model
        self.writer.close()

        # Get hold of buffer content
        payload = buffer.getvalue()
        return payload

    def set_header_footer(self, worksheet):
        # http://xlsxwriter.readthedocs.io/example_headers_footers.html
        header = '&LIP Navigator&RSearch report'
        worksheet.set_header(header)
        footer = '&L&L&D &T&C&A&RPage &P of &N'
        worksheet.set_footer(footer)

    def write_cover_sheet(self):

        # TODO: Histogram of data source distribution
        """
        metadata_value_map = {}
        for key, value in metadata.iteritems():
            metadata_value_map[key] = value['value']
        """

        cover_sheet = self.workbook.add_worksheet('cover')
        self.set_header_footer(cover_sheet)

        title = 'Dossier »{name}«'.format(name=self.data.project.name)
        title_format = self.workbook.add_format({'align': 'center', 'valign': 'vcenter', 'font_size': 17, 'bold': True})
        cover_sheet.merge_range('A1:I2', title, title_format)

        subtitle = self.get_metadata()
        subtitle_format = self.workbook.add_format({'align': 'left', 'valign': 'vcenter', 'indent': 2, 'top': 7, 'bottom': 7})
        cover_sheet.merge_range('B4:H7', subtitle, subtitle_format)

        # http://xlsxwriter.readthedocs.io/example_merge_rich.html
        red = self.workbook.add_format({'color': 'red'})
        blue = self.workbook.add_format({'color': 'blue'})
        cell_format = self.workbook.add_format({'align': 'left', 'valign': 'vcenter', 'indent': 2, 'top': 7, 'bottom': 7})
        cover_sheet.merge_range('B10:H28', "", cell_format)


        footnote_format = self.workbook.add_format({'font_size': 9})
        footnote = dedent("""
        Please have a look at the other worksheets in
        this workbook for more detailed information about
        all queries, comments and document numbers
        aggregated throughout the research process.
        """).strip()

        summary = self.generate_with_metadata(self.summary_template, emphasis=blue)

        args = list(summary) + ['\n'] + [footnote_format, '\n\n' + footnote]
        args.append(cell_format)
        cover_sheet.write_rich_string('B10', *args)

        """
        metadata_row = 20
        for key, entry in metadata.iteritems():
            report_sheet.write(metadata_row, 0, entry['label'])
            report_sheet.write(metadata_row, 1, entry['value'])
            metadata_row += 1
        """

    def write_numberlist_sheets(self):
        sheets = OrderedDict()
        sheets['rated']     = self.data.get('collections', {}).get('rated')
        sheets['dismissed'] = self.data.get('collections', {}).get('dismissed')
        sheets['seen']      = self.data.get('collections', {}).get('seen')
        for sheet_name, entries in sheets.items():

            #print 'entries:'; pprint(entries)

            if entries:
                first = entries[0]
            else:
                first = {}

            # Create pandas DataFrame
            if type(first) in (str,):
                df = pandas.DataFrame(entries, columns=['PN'])  # ty: ignore[invalid-argument-type,unused-ignore-comment,unused-ignore-comment]

            elif isinstance(first, (dict, Munch)):
                df = pandas.DataFrame(entries, columns=['number', 'score', 'timestamp', 'url'])  # ty: ignore[invalid-argument-type,unused-ignore-comment,unused-ignore-comment]
                df.rename(columns={'number': 'document', 'url': 'display'}, inplace=True)

            # Export DataFrame to Excel
            df.to_excel(self.writer, sheet_name=sheet_name, index=False)

            # Set column widths
            wks = self.worksheet_set_column_widths(sheet_name, 25, 15, 30, 25, cell_format=self.format_wrap_top)
            wks.set_landscape()
            #wks.set_column('C:C', width=19, cell_format=self.format_small_font)
            self.set_header_footer(wks)

    def write_queries_sheet(self):

        # TODO: Add direct url links to queries

        self.df_queries.to_excel(self.writer, sheet_name='queries', index=False)
        wks = self.worksheet_set_column_widths('queries', 35, 35, 8, 10, 19, cell_format=self.format_wrap_top)
        wks.set_landscape()
        wks.set_column('E:E', width=19, cell_format=self.format_small_font_align_top)
        wks.set_default_row(height=50)
        wks.set_row(0, height=16)
        self.set_header_footer(wks)

        #self.autofit_height(wks, df.comment, default=default_row_height)
        #inch = 2.54  # centimeters
        #wks.set_margins(left=1.0/inch, right=1.0/inch, top=1.0/inch, bottom=1.0/inch)

    def write_comments_sheet(self):
        self.df_comments.to_excel(self.writer, sheet_name='comments', index=False)

        #format_vcenter = self.workbook.add_format({'align': 'vcenter'})
        #wks.set_row(0, cell_format=format_vcenter)

        wks = self.worksheet_set_column_widths('comments', 18, 68, 19, cell_format=self.format_wrap_top)
        wks.set_column('C:C', width=19, cell_format=self.format_small_font_align_top)
        wks.set_landscape()
        self.set_header_footer(wks)

        default_row_height = 50
        wks.set_default_row(height=default_row_height)
        wks.set_row(0, height=16)

        self.autofit_height(wks, self.df_comments.comment, default=default_row_height)

        #ws.set_column('B:B', width=70, cell_format=format_wrap)
        #ws.set_column('A:C', cell_format=format_wrap)

    def autofit_height(self, wks, items, default=16):
        font_size_estimated = 11
        line_height_estimated = font_size_estimated / 10
        for index, content in enumerate(items):
            newline_count = content.count('\n') + 2
            row_height = (font_size_estimated + line_height_estimated) * newline_count
            row_height = max(row_height, default)
            wks.set_row(index + 1, height=row_height)

    def worksheet_set_column_widths(self, sheet_name, *widths, **kwargs):

        #format_wrap = self.writer.book.add_format()
        #format_wrap.set_text_wrap()

        if 'cell_format' in kwargs:
            cell_format = kwargs['cell_format']
        else:
            cell_format = self.writer.book.add_format()
            #cell_format.set_text_wrap()
            cell_format.set_align('vcenter')

        # Set column widths
        worksheet = self.writer.sheets[sheet_name]
        for index, width in enumerate(widths):
            colname = chr(65 + index)
            colrange = '{0}:{0}'.format(colname)

            worksheet.set_column(colrange, width=width, cell_format=cell_format)
            #worksheet.set_column(colrange, width=width, cell_format=format_wrap)

        return worksheet

    def to_pdf(self, payload=None):

        # TODO: Run unoconv listener in background on production system: unoconv --listener --verbose

        # /Applications/LibreOffice.app/Contents/MacOS/soffice --headless --convert-to pdf --outdir /Users/amo/tmp/oo /Users/amo/Downloads/huhu_2016-07-30T22-40-48+02-00.xlsx
        # /Applications/LibreOffice.app/Contents/MacOS/soffice --accept="pipe,name=navigator;urp;" --norestore --nologo --nodefault --headless
        # /Applications/LibreOffice.app/Contents/MacOS/soffice --accept="socket,host=localhost,port=2002;urp;" --norestore --nologo --nodefault --headless

        # /Applications/LibreOffice.app/Contents/program/python
        # import pyoo
        # desktop = pyoo.LazyDesktop(pipe='navigator')
        # doc = desktop.open_spreadsheet('/Users/amo/Downloads/dossier_haha_2016-08-01T07-14-20+02-00 (5).xlsx')
        # doc.save('hello.pdf', filter_name=pyoo.FILTER_PDF_EXPORT)

        # /Applications/LibreOffice.app/Contents/program/LibreOfficePython.framework/bin/unoconv --listener --verbose
        # /Applications/LibreOffice.app/Contents/program/LibreOfficePython.framework/bin/unoconv --format=pdf --output=~/Downloads --verbose ~/Downloads/dossier_haha_2016-08-01T07-14-20+02-00.xlsx

        # Find "unoconv" program
        unoconv = self.find_unoconv()
        if not unoconv:
            raise KeyError('Could not find "unoconv" on system, aborting PDF conversion.')

        # Generate Office Open XML Workbook
        if not payload:
            payload = self.create()

        # Save to temporary file
        xlsx_file = NamedTemporaryFile(suffix='.xlsx', delete=False)
        xlsx_file.write(payload)
        xlsx_file.flush()

        # Create temporary path for PDF conversion
        #pdf_path = tempfile.mkdtemp()
        #pdf_path = os.path.dirname(xlsx_file.name)
        pdf_path = xlsx_file.name.replace('.xlsx', '.pdf')

        # Run conversion command ("unoconv", based on Open Office)
        # "aptitude install unoconv" should get you started
        """
        -c, --connection=string  use a custom connection string
        -l, --listener           start a permanent listener to use by unoconv clients
        -n, --no-launch          fail if no listener is found (default: launch one)
        """
        command = [[unoconv, '--format=pdf', '--output={output}'.format(output=pdf_path), '--verbose', '-vvvvv', '--timeout=10', xlsx_file.name]]
        process = envoy.run(command, timeout=30, env={'HOME': '/tmp'})

        # Debugging
        #print 'status:', process.status_code
        #print 'command:', process.command
        #print 'out:', process.std_out
        #print 'err:', process.std_err
        log.info('STDERR:\n{}'.format(process.std_err))

        if process.status_code == 0:
            #pdf_name = os.path.join(pdf_path, os.path.basename(xlsx_file.name).replace('.xlsx', '.pdf'))
            payload = open(pdf_path, 'rb').read()
            #shutil.rmtree(pdf_path)
            os.unlink(pdf_path)
            return payload
        else:
            log.error('XLSX->PDF conversion failed, status={status}, command={command} ({command_cp}). Error:\n{error}'.format(
                status=process.status_code, command=process.command, command_cp=' '.join(process.command), error=process.std_err))
            raise OSError('XLSX->PDF conversion failed')

    @staticmethod
    def find_unoconv():
        # Debian: aptitude install unoconv
        # Mac OS X: brew install unoconv
        # TODO: Make unoconv configurable via ini file
        candidates = [
            # LibreOffice 4.x on Mac OSX 10.7, YMMV
            '/Applications/LibreOffice.app/Contents/program/LibreOfficePython.framework/bin/unoconv',
            '/usr/bin/unoconv',
        ]
        candidates += where.where('unoconv')
        return find_program_candidate(candidates)


class DossierText(Dossier):

    def __init__(self, data):
        super(DossierText, self).__init__(data)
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
        summary = self.generate_with_metadata(self.summary_template)        
        self.writer.body.append(Paragraph(title))
        for line in subtitle.split('\n'):
            self.writer.body.append(Paragraph(line))     
        #self.writer.body.append(Paragraph(summary))
        self.toc = TOC("List of documents")
        self.writer.body.append(self.toc)

    def write_numberlist_sheets(self):
        pass

    def write_queries_sheet(self):

        # TODO: Add direct url links to queries

        self.writer.body.append(Paragraph("Queries", style="Biblio"))
        for query in self.data.get('queries', []):
            self.writer.body.append(Paragraph(query['query_expression'] + " at " + query['created'] + " (" + query['datasource'] + ")"))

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
            self.writer.body.append(Header(1, document.number))

            log.info('Data acquisition for document {document}'.format(document=document.number))

            patent = decode_patent_number(document.number)

            # Keep errors that existed before this lookup.
            request = get_current_request()
            errors = getattr(request, "errors", None)
            error_count = len(errors) if errors is not None else 0

            # Recover "bibliographic" data (full-cycle)
            try:
                biblio_payload = get_ops_biblio_data('publication', document.number, xml=True)

            except Exception as ex:
                self.handle_exception(ex, 'biblio', document.number)
                if errors is not None:
                    del errors[error_count:]
                continue
            namespace = "http://www.epo.org/exchange"
            self.u = len(namespace) + 2
            tree = ET.parse(BytesIO(biblio_payload.encode("utf-8")))

            # Titles
            for title in self.get_from_xml("invention-title", tree, parent="bibliographic-data"):
                self.writer.body.append(Paragraph("{} ({})".format(title.text, title.get("lang").upper())))

            comment_index = next(iter(self.df_comments[self.df_comments['document']==document.number].index), -1)
            if comment_index >= 0:
                self.writer.body.append(Paragraph("Comment:", style="Biblio"))
                self.writer.body.append(Paragraph(self.df_comments['comment'][comment_index]))

            section = Section(name=f"Section{self.section_counter}", style = "Sect1")
            self.section_counter += 1
            self.writer.body.append(Paragraph("", style="Horizontal_20_Line"))

            # Parties
            info = []
            xpath_search = f'//{{http://www.epo.org/exchange}}applicant[@data-format="epodoc"]/{{http://www.epo.org/exchange}}applicant-name/{{http://www.epo.org/exchange}}name'
            for name in tree.findall(xpath_search):
                info.append(name.text)
            if len(info) > 0:
                section.append(Paragraph("Applicant:", style="Biblio"))
                for name in info:
                    section.append(Paragraph(name))
            info = []
            xpath_search = f'//{{http://www.epo.org/exchange}}inventor[@data-format="epodoc"]/{{http://www.epo.org/exchange}}inventor-name/{{http://www.epo.org/exchange}}name'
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
            if len(info) > 0:
                self.print_classification("Classification:", info, section)

            # Other publications
            request = get_current_request()
            errors = getattr(request, "errors", None)
            error_count = len(errors) if errors is not None else 0

            # Recover "family" data
            try:
                family = ops_family_members(document.number)
            except (JSONError, HTTPError) as ex:
                if getattr(ex, "status_int", None) != 404:
                    raise

                # Remove errors added by this handled lookup only.
                if errors is not None:
                    del errors[error_count:]
                log.warning("Family data not found for %s", document.number)
            else:
                #if len(family) != 0:
                section.append(Paragraph("Other publications", style="Biblio"))
                for member in family.items:
                    if member['publication']['number-docdb'] != document.number:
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
                request = get_current_request()
                errors = getattr(request, "errors", None)
                error_count = len(errors) if errors is not None else 0

                try:
                    image_payload = get_ops_image(patent, 1, kind, image_format)
                except (JSONError, HTTPError) as ex:
                    if getattr(ex, "status_int", None) != 404:
                        raise
                    if errors is not None:
                        del errors[error_count:]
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
                    element_dict["date"] = date_iso(parse_date_universal(element.text))
                else:
                    element_dict[element.tag[self.u:]] = element.text
            section.append(Paragraph("No {} ({})".format(element_dict["doc-number"],
                        element_dict["date"])))

    
    def print_classification(self, title, info, section):
        section.append(Paragraph(title, style="Biblio"))
        collection = {}
        for node in info:
            element_dict = { "classification-schme":"", 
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
                office = element_dict["generating-office"]
            else:
                symbol = element_dict["classification-symbol"]
                office = element_dict["office"]
            if symbol in collection.keys():
                collection[symbol].append(office)
            else:
                collection[symbol] = [office,]
        for symbol in collection.keys():
            section.append(Paragraph(f'- {symbol} ({", ".join(collection[symbol])})'))

class ReportMetadata(OrderedDict):

    def set(self, key, value):
        self[key] = value

    # https://stackoverflow.com/questions/17215400/python-format-string-unused-named-arguments/17215533#17215533
    def __missing__(self, key):
        return 'n/a'


# Machinery for monkeypatching XlsxWriter's Worksheet's ``write_url`` method
# to deduce a link title from the url automatically using ``os.path.basename(url)``.

# Save vanilla method
# TODO: Use different variable than an unknown attribute on the object itself.
Worksheet.write_url_dist = Worksheet.write_url  # ty: ignore[unresolved-attribute]

def write_url_deduce_title(self, row, col, url, cell_format=None, string=None, tip=None):
    if string is None:
        string = os.path.basename(url)
    if tip is None:
        tip = 'Open "{name}" in Patent Navigator'.format(name=string)
    return self.write_url_dist(row, col, url, cell_format=cell_format, string=string, tip=tip)

def workbook_add_sheet_hook(self, name=None):
    worksheet = self._add_sheet(name)
    # Patch "write_url" function
    worksheet.write_url = lambda *args, **kwargs: write_url_deduce_title(worksheet, *args, **kwargs)
    return worksheet

def add_worksheet_monkeypatch(workbook):
    workbook.add_worksheet = lambda *args, **kwargs: workbook_add_sheet_hook(workbook, *args, **kwargs)



class EmphasizingFormatterGenerator(string.Formatter):

    def vgenerate(self, format_string, args, kwargs):
        used_args = set()
        result = self._vgenerate(format_string, args, kwargs, used_args, 2)
        self.check_unused_args(used_args, args, kwargs)
        return result

    def _vgenerate(self, format_string, args, kwargs, used_args, recursion_depth):
        if recursion_depth < 0:
            raise ValueError('Max string recursion exceeded')

        for literal_text, field_name, format_spec, conversion in \
        self.parse(format_string):

            # output the literal text
            if literal_text:
                yield literal_text

            # if there's a field, output it
            if field_name is not None:
                # this is some markup, find the object and do
                #  the formatting

                # given the field_name, find the object it references
                #  and the argument it came from
                obj, arg_used = self.get_field(field_name, args, kwargs)
                used_args.add(arg_used)

                # do any conversion on the resulting object
                obj = self.convert_field(obj, conversion)

                # expand the format spec, if needed
                #format_spec = self._vformat(format_spec, args, kwargs,
                    #used_args, recursion_depth-1)

                # format the object and append to the result
                if 'emphasis' in kwargs:
                    yield kwargs['emphasis']

                yield self.format_field(obj, format_spec or "")

