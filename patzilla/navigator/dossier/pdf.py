# -*- coding: utf-8 -*-
# (c) 2016-2018 Andreas Motl <andreas.motl@ip-tools.org>
import os
import logging
from html import escape as html_escape
from io import BytesIO
from textwrap import dedent

import pandas
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, LongTable, NextPageTemplate, PageBreak,
    PageTemplate, Paragraph, Spacer, TableStyle,
)

from patzilla.navigator.dossier.base import Dossier

log = logging.getLogger(__name__)


_PDF_FONT_FAMILY = None
_PDF_FONTS_REGISTERED = False


def _register_pdf_fonts():
    """
    Register a TrueType font supporting more than Latin-1, if available.

    ReportLab's built-in Helvetica font is used as a fallback, so PDF report
    generation also works on systems without additional fonts installed.
    """
    global _PDF_FONT_FAMILY, _PDF_FONTS_REGISTERED

    if _PDF_FONTS_REGISTERED:
        return _PDF_FONT_FAMILY or ('Helvetica', 'Helvetica-Bold')

    _PDF_FONTS_REGISTERED = True

    candidates = [
        (
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        ),
        (
            '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
            '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
        ),
        (
            '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf',
            '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf',
        ),
        (
            '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
            '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
        ),
        (
            '/Library/Fonts/Arial Unicode.ttf',
            '/Library/Fonts/Arial Bold.ttf',
        ),
    ]

    for regular, bold in candidates:
        if not os.path.exists(regular):
            continue
        if not os.path.exists(bold):
            bold = regular
        try:
            pdfmetrics.registerFont(TTFont('DossierSans', regular))
            pdfmetrics.registerFont(TTFont('DossierSans-Bold', bold))
            pdfmetrics.registerFontFamily(
                'DossierSans',
                normal='DossierSans',
                bold='DossierSans-Bold',
                italic='DossierSans',
                boldItalic='DossierSans-Bold',
            )
            _PDF_FONT_FAMILY = ('DossierSans', 'DossierSans-Bold')
            return _PDF_FONT_FAMILY
        except Exception as ex:
            log.warning('Unable to register PDF font "{font}": {error}'.format(font=regular, error=ex))

    return ('Helvetica', 'Helvetica-Bold')


class DossierPdf(Dossier):
    """
    Render a dossier report as PDF using ReportLab.

    This replaces the former XLSX -> PDF conversion through LibreOffice and
    unoconv, which required a heavy office suite installation.
    """

    page_margin_x = 15 * mm
    page_margin_y = 18 * mm

    def __init__(self, data):
        super().__init__(data)
        self.font_regular, self.font_bold = _register_pdf_fonts()
        self.styles = self._make_styles()

    def _make_styles(self):
        base_styles = getSampleStyleSheet()
        return {
            'title': ParagraphStyle(
                'DossierTitle',
                parent=base_styles['Title'],
                fontName=self.font_bold,
                fontSize=25,
                leading=30,
                alignment=TA_CENTER,
            ),
            'metadata': ParagraphStyle(
                'DossierMetadata',
                parent=base_styles['BodyText'],
                fontName=self.font_regular,
                fontSize=10,
                leading=14,
            ),
            'body': ParagraphStyle(
                'DossierBody',
                parent=base_styles['BodyText'],
                fontName=self.font_regular,
                fontSize=11,
                leading=16,
            ),
            'small': ParagraphStyle(
                'DossierSmall',
                parent=base_styles['BodyText'],
                fontName=self.font_regular,
                fontSize=8.5,
                leading=11,
                textColor=colors.HexColor('#555555'),
            ),
            'heading': ParagraphStyle(
                'DossierHeading',
                parent=base_styles['Heading1'],
                fontName=self.font_bold,
                fontSize=16,
                leading=20,
                textColor=colors.HexColor('#1f3a5f'),
                spaceAfter=6,
            ),
            'cell': ParagraphStyle(
                'DossierCell',
                parent=base_styles['BodyText'],
                fontName=self.font_regular,
                fontSize=7.5,
                leading=9.5,
            ),
            'cell_header': ParagraphStyle(
                'DossierCellHeader',
                parent=base_styles['BodyText'],
                fontName=self.font_bold,
                fontSize=8,
                leading=10,
                textColor=colors.white,
            ),
        }

    @staticmethod
    def _format_value(value):
        if value is None:
            return ''
        try:
            if pandas.isna(value):
                return ''
        except (TypeError, ValueError):
            pass
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    @classmethod
    def _cell_text(cls, value):
        return html_escape(cls._format_value(value)).replace('\n', '<br/>')

    def _cell(self, value, style='cell'):
        if isinstance(value, Paragraph):
            return value
        return Paragraph(self._cell_text(value), self.styles[style])

    def _link_cell(self, url):
        url = self._format_value(url)
        if not url:
            return ''
        label = os.path.basename(url) or url
        return Paragraph(
            '<link href="{href}" color="#1a4d8f">{label}</link>'.format(
                href=html_escape(url, quote=True),
                label=self._cell_text(label),
            ),
            self.styles['cell'],
        )

    def _make_table(self, headers, rows, column_widths):
        data = [[self._cell(header, 'cell_header') for header in headers]]
        for row in rows:
            data.append([self._cell(value) for value in row])

        table = LongTable(data, colWidths=column_widths, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f3a5f')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#b8c4d0')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f3f6fa')]),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        return table

    def _cover_story(self):
        title = 'Dossier »{name}«'.format(name=self.data.project.name)
        footnote = dedent("""
        Please have a look at the following pages for more detailed
        information about all queries, comments and document numbers
        aggregated throughout the research process.
        """).strip()

        return [
            Spacer(1, 35 * mm),
            Paragraph(self._cell_text(title), self.styles['title']),
            Spacer(1, 8 * mm),
            Paragraph(self._cell_text(self.get_metadata()), self.styles['metadata']),
            Spacer(1, 10 * mm),
            Paragraph(self._cell_text(self.get_summary()), self.styles['body']),
            Spacer(1, 12 * mm),
            Paragraph(self._cell_text(footnote), self.styles['small']),
        ]

    def _section(self, title, table):
        return [
            Paragraph(self._cell_text(title), self.styles['heading']),
            Spacer(1, 2 * mm),
            table,
        ]

    def _queries_section(self):
        rows = []
        for _, row in self.df_queries.iterrows():
            rows.append([
                row.get('criteria'),
                row.get('expression'),
                row.get('hits'),
                row.get('datasource'),
                row.get('timestamp'),
            ])
        table = self._make_table(
            ['Criteria', 'Expression', 'Hits', 'Datasource', 'Timestamp'],
            rows,
            [60 * mm, 95 * mm, 16 * mm, 45 * mm, 36 * mm],
        )
        return self._section('Queries', table)

    def _collection_entries(self, name):
        collections = self.data.get('collections') or {}
        return collections.get(name) or []

    def _numberlist_sections(self):
        sections = []
        sheet_labels = [
            ('rated', 'Rated documents'),
            ('dismissed', 'Dismissed documents'),
            ('seen', 'Seen documents'),
        ]

        for name, title in sheet_labels:
            entries = self._collection_entries(name)
            if not entries:
                continue

            rows = []
            for entry in entries:
                if isinstance(entry, str):
                    document, score, timestamp, url = entry, '', '', ''
                elif entry:
                    document = entry.get('number') or entry.get('document')
                    score = entry.get('score')
                    timestamp = entry.get('timestamp')
                    url = entry.get('url')
                else:
                    continue
                rows.append([document, score, timestamp, self._link_cell(url)])

            table = self._make_table(
                ['Document', 'Score', 'Timestamp', 'Display'],
                rows,
                [45 * mm, 20 * mm, 45 * mm, 130 * mm],
            )
            sections.append(self._section(title, table))

        return sections

    def _comments_section(self):
        rows = []
        for _, row in self.df_comments.iterrows():
            rows.append([row.get('document'), row.get('comment'), row.get('timestamp')])

        table = self._make_table(
            ['Document', 'Comment', 'Timestamp'],
            rows,
            [45 * mm, 185 * mm, 37 * mm],
        )
        return self._section('Comments', table)

    def _build_story(self):
        story = self._cover_story()

        sections = []
        if not self.df_queries.empty:
            sections.append(self._queries_section())
        sections.extend(self._numberlist_sections())
        if not self.df_comments.empty:
            sections.append(self._comments_section())

        if sections:
            story.append(NextPageTemplate('content'))
            story.append(PageBreak())
            for index, section in enumerate(sections):
                if index:
                    story.append(PageBreak())
                story.extend(section)

        return story

    def _draw_page(self, canvas, doc):
        width, _ = doc.pagesize
        canvas.saveState()
        canvas.setFont(self.font_regular, 8)
        canvas.setFillColor(colors.HexColor('#6b7c8f'))
        canvas.drawString(self.page_margin_x, 10 * mm, 'IP Navigator · Dossier report')
        canvas.drawRightString(width - self.page_margin_x, 10 * mm, 'Page {page}'.format(page=doc.page))
        canvas.restoreState()

    def create(self):
        buffer = BytesIO()

        document = BaseDocTemplate(
            buffer,
            pagesize=A4,
            title='Dossier {name}'.format(name=self.data.project.name),
            author=self.metadata.get('author_name', ''),
            subject='IP Navigator dossier report',
            creator='PatZilla',
        )

        cover_frame = Frame(
            self.page_margin_x,
            self.page_margin_y,
            A4[0] - 2 * self.page_margin_x,
            A4[1] - 2 * self.page_margin_y,
            id='cover',
        )

        content_pagesize = landscape(A4)
        content_frame = Frame(
            self.page_margin_x,
            self.page_margin_y,
            content_pagesize[0] - 2 * self.page_margin_x,
            content_pagesize[1] - 2 * self.page_margin_y,
            id='content',
        )

        document.addPageTemplates([
            PageTemplate(id='cover', frames=[cover_frame], pagesize=A4, onPage=self._draw_page),
            PageTemplate(id='content', frames=[content_frame], pagesize=content_pagesize, onPage=self._draw_page),
        ])

        document.build(self._build_story())
        return buffer.getvalue()
