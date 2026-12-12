# -*- coding: utf-8 -*-
# (c) 2013-2018 Andreas Motl <andreas.motl@ip-tools.org>
import re
import json
import logging
import mimetypes
from typing import Annotated, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from munch import munchify
from bson.json_util import LEGACY_JSON_OPTIONS
from patzilla.access.generic.exceptions import ServiceError
from patzilla.navigator.dossier.base import Dossier
from patzilla.navigator.dossier.odt import OpenDocumentDossier
from patzilla.navigator.dossier.pdf import PdfDossier
from patzilla.navigator.dossier.xlsx import ExcelDossier
from patzilla.navigator.services import handle_generic_exception
from patzilla.util.config import asbool, read_list
from patzilla.util.cql.util import pair_to_cql
from patzilla.util.data.container import SmartMunch
from patzilla.util.expression.keywords import keywords_from_boolean_expression
from patzilla.util.numbers.numberlists import parse_numberlist, normalize_numbers
from patzilla.util.python import exception_traceback
from patzilla.util.xml.format import pretty_print
from patzilla.util.web.email.submit import email_issue_report
from patzilla.web.dependencies import CurrentUser, LenientBool, Params, State, Vendor

log = logging.getLogger(__name__)

router = APIRouter(tags=["util"])


async def get_body(request: Request) -> bytes:
    """The raw request body, for synchronous handlers."""
    return await request.body()


RawBody = Annotated[bytes, Depends(get_body)]


@router.post("/api/util/query-expression", name="query-expression-utility-service",
             summary="Query expression utility service")
def query_expression_util_handler(response: Response, user: CurrentUser, body: RawBody):

    # TODO: split functionality between ops/depatisnet, google and sip
    try:
        data = json.loads(body)
        log.info('[{userid}] Expression data:  {data}'.format(userid=user.userid, data=data))
        expression_data = make_expression_filter(data, response)
        log.info('[{userid}] Expression query: {expression_data}'.format(userid=user.userid, expression_data=expression_data))
        return expression_data

    except Exception as ex:
        message = handle_generic_exception(ex, 'compute-expression', body.decode('utf-8', errors='replace'))
        raise ServiceError('util', 'expression-filter', message)


def make_expression_filter(data, response: Optional[Response] = None):
    """
    Compute query expression and filter from comfort form data.
    Raises `ServiceError` carrying all accumulated errors when criteria are invalid.
    When `response` is given, propagate keywords using the `X-PatZilla-Query-Keywords` header.
    """

    errors: List[Dict[str, str]] = []

    def add_error(message):
        errors.append({'location': 'query-expression-utility-service', 'name': 'comfort-form', 'description': message})

    if 'datasource' not in data or not data['datasource']:
        raise ValueError("Unable to compute expression: Missing datasource")

    datasource = data['datasource']
    criteria = data['criteria']
    modifiers = data.get('modifiers', {})
    query = data.get('query')

    # TODO: Refactor to "patzilla.access.{sip,ificlaims,depatech,google}" namespaces
    if datasource == 'ificlaims':
        from patzilla.access.ificlaims.expression import IFIClaimsExpression
    elif datasource == 'depatech':
        from patzilla.access.depatech.expression import DepaTechExpression
    elif datasource == 'sip':
        from patzilla.access.sip.expression import SipExpression
    elif datasource == 'google':
        from patzilla.access.google.search import GooglePatentsExpression
    elif datasource == 'uspto':
        from patzilla.access.uspto.expression import USPTOExpression

    if datasource == 'sip':
        modifiers = SipExpression.compute_modifiers(modifiers)

    expression: str = ''
    expression_parts: List[str] = []
    filter_parts: List[str] = []
    keywords: List[str] = []

    #if data['format'] == 'comfort':
    if True:

        # TODO: Refactor to "patzilla.access.google" namespace
        if datasource == 'google':
            gpe = GooglePatentsExpression(criteria, query)
            expression = gpe.serialize()
            keywords = gpe.get_keywords()

        else:

            # Bring criteria in order: Process "fulltext" first
            keys = list(criteria.keys())
            if 'fulltext' in keys:
                keys.remove('fulltext')
                keys.insert(0, 'fulltext')

            for key in keys:

                # Acquire humanized expression
                value = criteria.get(key)

                # Sanitize value
                value = value.strip()

                if not value:
                    continue

                # Allow notations like "DE or EP or US" and "DE,EP"
                if key == 'country':
                    entries = re.split('(?: or |,)', value, flags=re.IGNORECASE)
                    entries = [entry.strip() for entry in entries]
                    value = ' or '.join(entries)

                expression_part: Dict[str, Union[str, bool]] = {}
                filter_part: Dict[str, str] = {}

                if datasource in ['ops', 'depatisnet']:
                    expression_part = pair_to_cql(datasource, key, value)

                # TODO: Refactor to "patzilla.access.sip" namespace
                elif datasource == 'sip':
                    expression_part = SipExpression.pair_to_sip_xml(key, value, modifiers)
                    if expression_part:
                        if 'keywords' in expression_part:
                            keywords += expression_part['keywords']
                        else:
                            keywords += keywords_from_boolean_expression(key, value)

                # TODO: Refactor to "patzilla.access.ificlaims" namespace
                elif datasource == 'ificlaims':

                    if key == 'pubdate':
                        expression_part = {'empty': True}
                        filter_part = IFIClaimsExpression.pair_to_solr(key, value, modifiers)

                    else:
                        expression_part = IFIClaimsExpression.pair_to_solr(key, value, modifiers)
                        if expression_part:
                            if 'keywords' in expression_part:
                                keywords += expression_part['keywords']
                            else:
                                keywords += keywords_from_boolean_expression(key, value)

                # TODO: Refactor to "patzilla.access.depatech" namespace
                elif datasource == 'depatech':

                    expression_part = DepaTechExpression.pair_to_elasticsearch(key, value, modifiers)
                    if expression_part:
                        if 'keywords' in expression_part:
                            keywords += expression_part['keywords']
                        else:
                            keywords += keywords_from_boolean_expression(key, value)

                # TODO: Refactor to "patzilla.access.uspto" namespace
                elif datasource == 'uspto':

                    expression_part = USPTOExpression.pair_to_lucene(key, value, modifiers)
                    if expression_part:
                        if 'keywords' in expression_part:
                            keywords += expression_part['keywords']
                        else:
                            keywords += keywords_from_boolean_expression(key, value)

                # Accumulate expression part
                error_tpl = 'Criteria "{0}: {1}" has invalid format, datasource={2}.'
                if not expression_part:
                    message = error_tpl.format(key, value, datasource)
                    log.warning(message)
                    add_error(message)

                elif 'error' in expression_part:
                    message = error_tpl.format(key, value, datasource)
                    message += '<br/>' + str(expression_part.get('message', ''))
                    log.warning(message)
                    add_error(message)

                else:
                    query = expression_part.get('query')
                    if query and isinstance(query, str):
                        expression_parts.append(query)
                    else:
                        raise ValueError("Query is not a string or invalid: %s" % query)

                # Accumulate filter part
                error_tpl = 'Filter "{0}: {1}" has invalid format, datasource={2}.'
                if filter_part:

                    if 'error' in filter_part:
                        message = error_tpl.format(key, value, datasource)
                        message += '<br/>' + filter_part['message']
                        log.warning(message)
                        add_error(message)

                    else:
                        filter_item = filter_part.get('query')
                        if filter_item:
                            filter_parts.append(filter_item)


    log.info("Propagating keywords from comfort form: {keywords}".format(keywords=keywords))
    if response is not None:
        response.headers['X-PatZilla-Query-Keywords'] = json.dumps(keywords)

    # Report invalid criteria, like Cornice did with accumulated `request.errors`
    if errors:
        error = ServiceError(**errors[0])
        error.errors = errors
        raise error

    # assemble complete expression from parts, connect them with AND operators
    if datasource in ['ops', 'depatisnet']:
        expression = ' and '.join(expression_parts)

    elif datasource in ['ificlaims', 'depatech', 'uspto']:
        expression = ' AND '.join(expression_parts)

    elif datasource == 'sip':
        if expression_parts:
            if len(expression_parts) == 1:
                expression = expression_parts[0]
            else:
                expression = '\n'.join(expression_parts)
                expression = '<and>\n' + expression + '\n</and>'

            # apply full family mode to whole xml search expression
            if asbool(modifiers.get('family-full')):
                expression = SipExpression.enrich_fullfamily(expression)

            expression = pretty_print(expression, xml_declaration=False)

    payload = {
        'expression': expression,
        'filter': ' AND '.join(filter_parts),
    }

    return payload


@router.post("/api/util/numberlist", name="numberlist-utility-service", summary="Numberlist utility service")
def numberlist_util_handler(request: Request, body: RawBody, normalize: LenientBool = False):
    response = {}
    numberlist = None

    content_type = request.headers.get('content-type', '').split(';')[0].strip().lower()
    if content_type == 'text/plain':
        numberlist = parse_numberlist(body.decode('utf-8'))
        response['numbers-sent'] = numberlist

    if numberlist:
        if normalize:
            response['numbers-normalized'] = normalize_numbers(numberlist)

    return response

def request_to_options(params: dict, options: dict):
    """Propagate request parameters (query and form) to search options."""

    # TODO: transfer all modifiers 1:1

    if asbool(params.get('query_data[modifiers][family-remove]')):
        options.update({'feature_family_remove': True})
    elif asbool(params.get('query_data[modifiers][family-replace]')):
        options.update({'feature_family_replace': True})

    # this is awful, switch to JSON POST
    for key, value in params.items():
        if key.startswith('query_data[sorting]'):
            key = key.replace('query_data[sorting]', '').replace('[', '').replace(']', '')
            options.setdefault('sorting', {})
            options['sorting'][key] = value


@router.post("/api/util/export/{kind}.{format}", name="export-utility-service", summary="Export utility service")
def export_util_handler(kind: str, format: str, params: Params, state: State, user: CurrentUser, vendor: Vendor):  # pragma: nocover

    output_kind   = kind
    output_format = format

    # Convert numberlists to Excel
    if output_kind == 'numberlist':
        numberlist = parse_numberlist(params.get('numberlist'))

        # FIXME: `create_xlsx` does not exist.
        payload = create_xlsx({'numberlist': numberlist})  # ty: ignore[unresolved-reference]

        # Export buffer to HTTP response
        filename = '{0}.xlsx'.format('numberlist')
        mimetype, encoding = mimetypes.guess_type(filename, strict=False)

        #response['numberlist'] = numberlist

        # Send as response
        return Response(payload, media_type=mimetype, headers={
            'Content-Disposition': 'attachment; filename={filename}'.format(filename=filename),
        })

    elif output_kind == 'dossier':

        log.info('Starting dossier export to format "{format}"'.format(format=output_format))
        payload = params.get('json')
        if payload is None:
            raise HTTPException(400, 'Export data is empty.')
        data = munchify(json.loads(payload))

        # Debugging
        #print 'dossier-data:'; pprint(data.toDict())

        payload = None
        try:
            if output_format == 'xlsx':
                # Generate Office Open XML Workbook
                payload = ExcelDossier(data).create()

            elif output_format == 'pdf':
                # Generate PDF report
                payload = PdfDossier(data).create()

            elif output_format == 'csv':
                # TODO: Add comments inline into numberlist
                dossier = Dossier(data)
                payload = dossier.to_csv(dossier.df_documents)

            elif output_format == 'odt':
                # Generate Text document with summaries
                client = state.client('ops', user=user, vendor=vendor)
                if client is None:
                    raise HTTPException(503, 'Exporting an ODT report requires an OPS client.')
                payload = OpenDocumentDossier(data, client=client).create()

            elif output_format == 'zip':
                dossier = Dossier(data)
                # The OPS client is needed for media exports and ODT reports.
                client = state.client('ops', user=user, vendor=vendor)
                payload = dossier.to_zip(client=client, options=data.get('options'))

            else:
                raise HTTPException(400, 'Export format "{format}" is unknown.'.format(format=output_format))

        except HTTPException:
            raise

        except Exception as ex:
            message = 'Exporting format "{format}" failed.'.format(format=output_format)
            log.error('{message}. Exception:\n{trace}'.format(message=message, trace=exception_traceback()))
            raise HTTPException(500, message)

        # Send HTTP response
        filename = 'dossier_{name}_{timestamp}.{format}'.format(
            name=data.get('name', 'default'),
            timestamp=data.get('project', {}).get('modified'),
            format=output_format)
        mimetype, encoding = mimetypes.guess_type(filename, strict=False)

        return Response(payload, media_type=mimetype, headers={
            'Content-Disposition': 'attachment; filename={filename}'.format(filename=filename),
        })

    # TODO: Log request
    log.error('Data export error')

    # TODO: Proper error page for user to report this problem.
    raise HTTPException(500, 'Data export error. Please contact support.')


@router.post("/api/util/issue/report", name="issue-reporter-service", summary="Issue reporter service")
def issue_reporter_handler(state: State, user: CurrentUser, vendor: Vendor, body: RawBody,
                           targets: Optional[str] = None):

    report_data = json.loads(body)
    report_data.setdefault('application', {})
    report = SmartMunch.munchify(report_data)

    # Add user information to issue report
    if user is not None and user.is_authenticated:

        # Serialize user object, anonymize sensitive user data, and attach to report.
        # Do not modify the request's user object itself.
        user_data = json.loads(user.to_json(json_options=LEGACY_JSON_OPTIONS))
        user_data.pop('password', None)
        user_data.pop('upstream_credentials', None)
        report.application.user = SmartMunch(user_data)

    # Send the whole beast to the standard application log
    log.error('Issue report [{targets}]:\n{report}'.format(
        report=report.pretty(),
        targets=targets
    ))

    # TODO: Store the issue report into database
    # TODO: What about other targets like "log:error", "log:warning", "human:support", "human:user"?

    # Send email report
    for target in read_list(targets):
        if target.startswith('email:'):
            recipient = target.replace('email:', '')
            email_issue_report(report, recipient, state.application_settings.smtp, vendor, user)

