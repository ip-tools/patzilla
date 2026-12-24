# -*- coding: utf-8 -*-
# (c) 2013-2022 Andreas Motl <andreas.motl@ip-tools.org>
import operator
import time
import logging
from collections import OrderedDict
from pprint import pformat
from contextlib import contextmanager

import epo_ops
import epo_ops.models
from epo_ops.exceptions import InvalidInput
from simplejson.scanner import JSONDecodeError
from jsonpointer import JsonPointer, resolve_pointer, set_pointer, JsonPointerException
from starlette.exceptions import HTTPException

from patzilla.access.epo.ops.model import OpsFamilyAwareSearchResult
from patzilla.navigator.util import headers_to_dict, object_attributes_to_dict
from patzilla.util.data.container import jpath
from patzilla.util.image.convert import pdf_join, pdf_set_metadata, pdf_make_metadata
from patzilla.access.generic.exceptions import NoResultsException, ServiceError
from patzilla.boot.cache import client_cache_region
from patzilla.util.numbers.common import decode_patent_number, split_patent_number
from patzilla.util.numbers.common import encode_epodoc_number, encode_docdb_number
from patzilla.util.numbers.normalize import normalize_patent
from patzilla.util.config import read_list, to_list

log = logging.getLogger(__name__)


OPS_BASE_URI        = 'https://ops.epo.org/3.2'
OPS_API_URI         = 'https://ops.epo.org/3.2/rest-services'
OPS_AUTH_URI        = 'https://ops.epo.org/3.2/auth'
OPS_DEVELOPERS_URI  = 'https://ops.epo.org/3.2/developers'

# values of these indexes will be considered keywords
ops_keyword_fields = [

    # OPS
    'title', 'ti',
    'abstract', 'ab',
    'titleandabstract', 'ta',
    'txt',
    'applicant', 'pa',
    'inventor', 'in',
    'inventorandapplicant', 'ia',

    'ct', 'citation',

    # classifications
    'ipc', 'ic',
    'cpc', 'cpci', 'cpca', 'cl',

    # application and priority
    'ap', 'applicantnumber', 'sap',
    'pr', 'prioritynumber', 'spr',

]


@contextmanager
def ops_client(client, xml=False):

    # FIXME: Better use "accept_type" on a per-request basis supported by ``python-epo-ops-client``.
    ops = client

    try:
        # Conditionally switch to XML.
        if xml:
            ops.accept_type = 'application/xml'
        yield ops

    # Reset to default content type.
    finally:
        ops.accept_type = 'application/json'


@client_cache_region('search', 'ops_search')
def ops_published_data_search_swap_family(client, constituents, query, range):
    """
    Run a search on EPO OPS, with adjustments to the selection of
    representative documents.
    """
    results = ops_published_data_search(client, constituents, query, range)
    ofasr = results_swap_family_members(client, results)
    return ofasr


def results_swap_family_members(client, response):
    """
    Enhance the response model by choosing different representative documents
    from the list of available family members according to a defined list of
    rules.

    Roughly speaking, the rules implemented are:

    - Prefer display of family member prioritized by DE, EP..B, WO, EP..A2, EP..A3, EP and US.

    TODO: The specification of this function has to be improved and covered by
          corresponding test cases more thoroughly.
    """

    #pointer_results = JsonPointer('/ops:world-patent-data/ops:biblio-search/ops:search-result/ops:publication-reference')
    #entries = pointer_results.resolve(results)

    original_publication_numbers = []

    # DE, EP..B, WO, EP..A2, EP..A3, EP, US
    priorities = [
        {'filter': lambda patent: patent.country.startswith('DE') and not patent.kind.startswith('D1')},
        {'filter': lambda patent: patent.country.startswith('EP') and patent.kind.startswith('B')},
        {'filter': 'WO'},
        {'filter': lambda patent: patent.country.startswith('EP') and patent.kind.startswith('A')},
        {'filter': 'EP'},
        {'filter': 'US'},
    ]

    def match_filter(item, filter):
        if callable(filter):
            patent = split_patent_number(item)
            outcome = filter(patent)
        else:
            outcome = item.startswith(filter)
        return outcome

    pointer_results = JsonPointer('/ops:world-patent-data/ops:biblio-search/ops:search-result/exchange-documents')
    pointer_publication_reference = JsonPointer('/bibliographic-data/publication-reference/document-id')
    #pointer_publication_reference = JsonPointer('/exchange-document/bibliographic-data/publication-reference/document-id')

    # A.1 compute distinct list with unique families
    chunks = to_list(pointer_results.resolve(response))
    for chunk in chunks:

        #print 'chunk:', chunk

        # Prepare list of document cycles
        #chunk_results = to_list(pointer_publication_reference.resolve(chunk))
        cycles = to_list(chunk['exchange-document'])

        # Publication number of first cycle in EPODOC format
        representation = cycles[0]
        pubref = pointer_publication_reference.resolve(representation)
        representation_pubref_epodoc, _ = _get_document_number_date(pubref, 'epodoc')

        # All publication numbers in DOCDB format
        representation_pubrefs_docdb = []
        for cycle in cycles:
            pubref = pointer_publication_reference.resolve(cycle)
            representation_pubref_docdb, _ = _get_document_number_date(pubref, 'docdb')
            representation_pubrefs_docdb.append(representation_pubref_docdb)

        original_publication_numbers += representation_pubrefs_docdb

        # Debugging
        #print( 'representation_pubref_epodoc:', representation_pubref_epodoc)
        #print 'representation_pubrefs_docdb:', representation_pubrefs_docdb

        # Fetch family members. When failing, use first cycle as representation.
        try:
            family_info = ops_family_members(client, representation_pubref_epodoc)
            #print "family_info:", family_info
        except:
            log.warning('Failed to fetch family information for %s', representation_pubref_epodoc)
            chunk['exchange-document'] = representation
            continue

        #members = family_info.publications_by_country(countries=[])
        #pprint(family_info)

        # Find replacement from list of family members controlled by priority list.
        for prio in priorities:

            filter = prio['filter']

            # Debugging
            #print 'checking prio:', filter

            if match_filter(representation_pubref_epodoc, filter):
                break

            bibdata = None
            found = False
            for member in family_info.items:

                # Debugging
                #print 'member:'; pprint(member)

                member_pubnum = member['publication']['number-docdb']

                if match_filter(member_pubnum, filter):

                    # Debugging
                    #print 'Filter matched for member:', member_pubnum

                    try:
                        bibdata = ops_biblio_documents(client, member_pubnum)
                    except:
                        #log.warning('Fetching bibliographic data failed for %s', member_pubnum)
                        continue

                    #pprint(bibdata)
                    if bibdata:

                        # TODO: Add marker that this document was swapped, display appropriately.
                        found = True
                        break

            # Swap representation of document by appropriate family member
            # and set a marker in the data structure containing the original
            # document number(s).
            if found:

                representation = bibdata
                #print 'representation:'; pprint(representation)

                if not representation:
                    raise ValueError('No bibliographic data for %s', representation_pubref_epodoc)

                representation[0].setdefault('__meta__', {})
                representation[0]['__meta__']['swapped'] = {
                    'canonical': representation_pubrefs_docdb[0],
                    'list': [representation_pubref_epodoc] + representation_pubrefs_docdb,
                    }

                break

        # TODO: Here, duplicate documents might be. Prune/deduplicate them.
        # TODO: When choosing german family members (e.g. for EP666666), abstract is often missing.
        # TODO: => Carry along from original representation.

        """
        for result in cycles:
            #pprint(result)
            pubref = pointer_publication_reference.resolve(result)
            #print entry, pubref
            pubref_number, pubref_date = _get_document_number_date(pubref, 'docdb')
            publication_numbers.append(pubref_number)
        """

        chunk['exchange-document'] = representation

    # Filter duplicates
    seen = []
    results = []
    docnumbers_selected = []
    fields = ['@country', '@doc-number', '@kind', '@family-id']
    for chunk in chunks:

        # Prepare list of document cycles.
        cycles = to_list(chunk['exchange-document'])

        # Only look at first cycle slot.
        doc = cycles[0]

        # Compute unique document identifier.
        ident = {}
        for key in fields:
            ident[key] = doc[key]

        # Collect chunk if not seen yet.
        if ident in seen:
            continue
        else:
            seen.append(ident)
            results.append(chunk)
            docnumber = doc['@country'] + doc['@doc-number'] + doc.get('@kind', '')
            docnumbers_selected.append(docnumber)

    # Overwrite reduced list of chunks in original DOM.
    # TODO: Maybe make a copy beforehand in order to keep the original data untouched?
    pointer_results.set(response, results)

    return OpsFamilyAwareSearchResult(
        data=response,
        selected_numbers=docnumbers_selected,
        original_numbers=original_publication_numbers,
    )


@client_cache_region('search', 'ops_search')
def ops_published_data_search(client, constituents, query, range):
    """
    Run a search on EPO OPS, with caching.
    """
    return ops_published_data_search_real(client, constituents, query, range)


def ops_published_data_search_real(client, constituents, query, range):
    """
    Run a search on EPO OPS, without caching.
    """

    # OPS client object, impersonated for the current user.
    ops = client

    # Send request to OPS.
    range_begin, range_end = list(map(int, range.split('-')))
    response = ops.published_data_search(
        query, range_begin=range_begin, range_end=range_end, constituents=read_list(constituents))

    # Decode OPS response from JSON
    payload = handle_response(client, response, 'ops-search')

    if response.headers['content-type'].startswith('application/json'):

        # Decode total number of results.
        pointer_total_count = JsonPointer('/ops:world-patent-data/ops:biblio-search/@total-result-count')
        count_total = int(pointer_total_count.resolve(payload))

        # Raise an exception to skip caching empty results.
        # TODO: Maybe this code will never get reached anymore because the case
        #       when there are zero results will always croak with 404, so it
        #       will already be handled by `handle_response` beforehand, probably.
        #       It might have been different before  earlier versions of EPO/OPS
        if count_total == 0:  # pragma: nocover
            raise NoResultsException('No results', data=payload)

        return payload


@client_cache_region('search')
def ops_published_data_crawl(client, constituents, query, chunksize):

    if constituents != 'pub-number':
        raise ValueError('Only constituent "pub-number" permitted here')

    real_constituents = constituents
    if constituents == 'pub-number':
        constituents = None

    # fetch first chunk (1-chunksize) from upstream
    first_chunk = ops_published_data_search(client, constituents, query, '1-{0}'.format(chunksize))
    #print first_chunk

    pointer_total_count = JsonPointer('/ops:world-patent-data/ops:biblio-search/@total-result-count')
    total_count = int(pointer_total_count.resolve(first_chunk))
    log.info('ops_published_data_crawl total_count: %s', total_count)

    # The first 2000 hits are accessible from OPS.
    total_count = min(total_count, 2000)

    # collect upstream results
    begin_second_chunk = chunksize + 1
    chunks = [first_chunk]
    for range_begin in range(begin_second_chunk, total_count + 1, chunksize):

        # countermeasure to robot flagging
        # <code>CLIENT.RobotDetected</code>
        # <message>Recent behaviour implies you are a robot. The server is at the moment busy to serve robots. Please try again later</message>
        time.sleep(5)

        range_end = range_begin + chunksize - 1
        range_string = '{0}-{1}'.format(range_begin, range_end)
        log.info('ops_published_data_crawl range: ' + range_string)
        chunk = ops_published_data_search(client, constituents, query, range_string)
        #print 'chunk:', chunk
        chunks.append(chunk)

    #return chunks

    # merge chunks into single result
    """
    <empty>:    "ops:search-result" { » "ops:publication-reference": [
    biblio:     "ops:search-result" { » "exchange-documents": [ » "exchange-document": {
    abstract:   "ops:search-result" { » "exchange-documents": [ » "exchange-document": {
    full-cycle: "ops:search-result" { » "exchange-documents": [ » "exchange-document": [
    pub-number: "ops:search-result" { » "ops:publication-reference": [
                        {
                            "@family-id": "6321653",
                            "@system": "ops.epo.org",
                            "document-id": {
                                "@document-id-type": "docdb",
                                "country": {
                                    "$": "DE"
                                },
                                "doc-number": {
                                    "$": "3705908"
                                },
                                "kind": {
                                    "$": "A1"
                                }
                            }
                        },
    """
    pointer_results = JsonPointer('/ops:world-patent-data/ops:biblio-search/ops:search-result/ops:publication-reference')
    #pointer_time_elapsed = JsonPointer('/ops:world-patent-data/ops:meta/@value')
    all_results = []
    #time_elapsed = int(pointer_time_elapsed.resolve(first_chunk))
    for chunk in chunks:

        # FIXME: use this for "real_constituents == 'pub-number'" only
        chunk_results = to_list(pointer_results.resolve(chunk))

        # FIXME: implement other constituents

        #print 'chunk_results:', chunk_results
        all_results += chunk_results

        #time_elapsed += int(pointer_time_elapsed.resolve(chunk))

    response = None
    if real_constituents == 'pub-number':

        response = first_chunk

        # delete upstream data
        del resolve_pointer(response, '/ops:world-patent-data/ops:biblio-search/ops:search-result')['ops:publication-reference']

        # compute own representation
        publication_numbers = []
        pointer_document_id = JsonPointer('/document-id')
        for entry in all_results:
            pubref = pointer_document_id.resolve(entry)
            #print entry, pubref
            pubref_number, pubref_date = _get_document_number_date(pubref, 'docdb')
            publication_numbers.append(pubref_number)

        # add own representation
        set_pointer(response, '/ops:world-patent-data/ops:biblio-search/ops:search-result/publication-numbers', publication_numbers, inplace=True)

        # amend metadata
        new_total_count = str(len(publication_numbers))
        pointer_total_count.set(response, new_total_count)
        set_pointer(response, '/ops:world-patent-data/ops:biblio-search/ops:range', {'@begin': '1', '@end': new_total_count})
        #pointer_time_elapsed.set(response, str(time_elapsed))

    # TODO: Maybe this code will never get reached anymore because the case
    #       when there are zero results will always croak with 404, so it
    #       will already be handled by `handle_response` beforehand, probably.
    #       It might have been different in earlier versions of EPO/OPS.
    if not response:  # pragma: nocover
        raise NoResultsException('No results when crawling data for query: {}'.format(query))

    return response


def image_representative_from_family(client, patent, countries, func_filter=None):

    log.info('Finding alternative documents for drawings of {patent}'.format(patent=patent))

    document             = patent.country + patent.number + patent.kind
    document_no_kindcode = patent.country + patent.number
    family = ops_family_members(client, document_no_kindcode)

    # Compute alternative family members sorted by given countries
    alternatives = family.publications_by_country(exclude=[document], countries=countries)
    if func_filter:
        alternatives = list(filter(func_filter, alternatives))

    if alternatives:
        # TODO: Currently using first item as representative. This might change.
        representative = alternatives[0]
        log.info('Drawings: Amending {document} to {representative} of {alternatives}'.format(**locals()))
        patent.update(decode_patent_number(representative))
        return True

    return False


def image_representative(client, patent):
    """
    When document does not offer drawings, search the family members for representative ones.
    """

    # Amend document number for "German Aktenzeichen to Offenlegungsschrift". The former does not carry drawings.
    # Example: DE112013003369A5 to DE102012211542A1
    if patent.country == 'DE' and (patent.kind == 'A5' or patent.kind == 'A8'):
        def kindcode_filter(item):
            return not (item.startswith('DE') and (item.endswith('A5') or item.endswith('A8')))
        return image_representative_from_family(client, patent, ['DE', 'WO'], kindcode_filter)

    # Amend document number for "European Search Report to Offenlegungsschrift". The former does not carry drawings.
    # Example: EP1929706A4 to EP1929706A1
    elif patent.country == 'EP' and (patent.kind == 'A4'):
        return image_representative_from_family(client, patent, ['EP', 'WO'])


@client_cache_region('medium')
def inquire_images(client, document):

    patent = decode_patent_number(document)

    if not patent:
        raise HTTPException(400, '{0} is not a valid patent number'.format(document))

    image_representative(client, patent)

    # v1: docdb
    if patent.kind:
        ops_patent = encode_docdb_number(patent)
        url_image_inquiry_tpl = '{baseuri}/published-data/publication/docdb/images'

    # v2: epodoc
    else:
        ops_patent = patent['country'] + patent['number']
        url_image_inquiry_tpl = '{baseuri}/published-data/publication/epodoc/images'

    url_image_inquiry = url_image_inquiry_tpl.format(baseuri=OPS_API_URI)
    log.debug('Inquire image information via {url}'.format(url=url_image_inquiry))

    error_msg_access = 'No image information for document={0}'.format(document)
    error_msg_process = 'Error while processing image information for document={0}'.format(document)

    # Inquire image metadata from OPS.
    ops = client
    response = ops._make_request(url_image_inquiry, ops_patent)

    # Evaluate response.
    if response.status_code != 200:

        if response.status_code == 404:
            log.warning(error_msg_access)
            error = HTTPException(404, error_msg_access)

        else:
            log.error(error_msg_access + '\n' + str(response) + '\n' + response.text)
            error = HTTPException(response.status_code, error_msg_access)

        # TODO: respond with proper json error
        raise error

    try:
        data = response.json()
    except JSONDecodeError as ex:
        # TODO: respond with proper json error
        error_msg_process += ': {0}'.format(str(ex))
        log.error(error_msg_process)
        error = HTTPException(500, error_msg_process)
        raise error

    results = to_list(data['ops:world-patent-data']['ops:document-inquiry']['ops:inquiry-result'])

    # Index results by document id and sort descending.
    # In this manner, EP0666666B1 will come before EP0666666A2 and EP0666666A3.
    for document in results:
        docref = jpath("/publication-reference/document-id", document)
        document_id, _ = _get_document_number_date(docref, "docdb")
        document["__ID__"] = document_id
    results = sorted(results, key=operator.itemgetter('__ID__'), reverse=True)

    # Aggregate all `ops:document-instance` nodes into dictionary, keyed by `@desc` attribute.
    info = None
    for document in results:

        info = OrderedDict()
        for node in to_list(document['ops:document-instance']):

            # Suppress correction pages of amendments like US2010252183A1.
            if is_amendment_only(node):
                continue

            # Aggregate nodes into map, using the '@desc' attribute as key
            key = node['@desc']
            info[key] = node

        # Enrich image inquiry information. Compute image information for carousel widget.
        enrich_image_inquiry_info(info)
        # log.info('Image info: %s', info)

        if "META" in info and info["META"]:
            return info

    return info


def is_fulldocument(node):
    return '@desc' in node and node['@desc'] == 'FullDocument'


def is_amendment_only(node):
    """

    Is FullDocument reference a correction page of amendments like US2010252183A1?

    {u'@desc': u'FullDocument',
         u'@link': u'published-data/images/US/8052819/X6/fullimage',
         u'@number-of-pages': u'1',
         u'@system': u'ops.epo.org',
         u'ops:document-format-options': {u'ops:document-format': [{u'$': u'application/pdf'},
                                                                   {u'$': u'application/tiff'}]},
         u'ops:document-section': {u'@name': u'AMENDMENT',
                                   u'@start-page': u'1'}}],
    """
    if is_fulldocument(node):
        sections = to_list(node.get('ops:document-section', []))
        if len(sections) == 1 and sections[0]['@name'] == 'AMENDMENT':
            return True

    return False


def enrich_image_inquiry_info(info):
    """
    Enrich image inquiry information.

    If `DRAWINGS` can be properly detected, add information to
    `META` dictionary of document and return `True`.
    """

    meta = {}
    enriched = False

    # Compute page offset to first drawing from "FullDocument" information
    entry = info.get('FullDocument')
    if entry and 'ops:document-section' in entry:
        sections = entry.get('ops:document-section', [])
        for section in to_list(sections):
            if section['@name'] == 'DRAWINGS':
                meta['drawing-start-page'] = int(section['@start-page'])
                enriched = True
                break

    # Compute number of drawing pages
    if 'drawing-start-page' in meta:
        if 'Drawing' in info:
            meta['drawing-total-count'] = int(info['Drawing']['@number-of-pages'])
        else:
            meta['drawing-total-count'] = int(info['FullDocument']['@number-of-pages']) - meta['drawing-start-page'] + 1

    info['META'] = meta

    return enriched


@client_cache_region('static')
def get_ops_image_pdf(client, document, page):
    payload = get_ops_image(client, document, page, 'FullDocument', 'pdf')
    return payload


def validate_ops_image_page(page):
    """Reject non-positive OPS image page numbers with a structured error."""
    if page < 1:
        raise ServiceError(
            'ops-image', 'page',
            'range must be a positive integer; got {0!r}'.format(page),
            status_code=400,
        )


def get_ops_image(client, document, page, kind, format=None):

    # http://ops.epo.org/3.1/rest-services/published-data/images/EP/1000000/PA/firstpage.png?Range=1
    # http://ops.epo.org/3.1/rest-services/published-data/images/US/20130311929/A1/thumbnail.tiff?Range=1

    validate_ops_image_page(page)

    kind_requested = kind
    if kind_requested == 'FullDocumentDrawing':
        kind = 'FullDocument'

    # 1. Inquire images to compute url to image resource
    image_info = inquire_images(client, document)
    if image_info:
        if kind in image_info:
            drawing_node = image_info.get(kind)
            link = drawing_node['@link']

            # compute offset to first drawing if special kind "FullDocumentDrawing" is requested
            if kind_requested == 'FullDocumentDrawing':
                start_page = image_info['META'].get('drawing-start-page')
                if start_page:
                    page = page + start_page - 1

        # fallback chain, if no drawings are available
        elif 'JapaneseAbstract' in image_info:
            drawing_node = image_info.get('JapaneseAbstract')
            link = drawing_node['@link']
            page = 1

        else:
            msg = 'No image information for document={0}, kind={1}'.format(document, kind)
            log.warning(msg)
            # TODO: respond with proper json error
            raise HTTPException(404, msg)

    else:
        msg = 'No image information for document={0}'.format(document)
        #log.warning(msg)
        # TODO: respond with proper json error
        raise HTTPException(404, msg)

    # Compute document format.
    document_format = 'application/tiff'
    if format == 'pdf':
        document_format = 'application/pdf'
    elif format == 'png':
        document_format = 'image/png'

    # Acquire image from OPS.
    ops = client
    try:
        response = ops.image(link, range=page, document_format=document_format)
    except InvalidInput as ex:
        raise ServiceError('ops-image', 'page', str(ex), status_code=400) from ex

    if response.status_code == 200:

        # Decode and measure content length.
        measure_response(client, response)

        payload = response.content
        return payload

    elif response.status_code == 404:
        msg = 'Could not load image for document={document}, kind={kind}, page={page}, format={format}'.format(**locals())
        raise HTTPException(404, msg)
    else:
        msg = 'Could not load image for document={document}, kind={kind}, page={page}, format={format}'.format(**locals())
        log.error('[{code}] {message}'.format(code=response.status_code, message=msg))
        response = handle_error(response, 'ops-image')
        raise response

    """
    else:
        msg = 'Could not load image for document={document}, kind={kind}, page={page}, format={format}'.format(**locals())
        log.warning('[{code}] {message}'.format(code=response.status_code, message=msg))
        error = HTTPError()
        error.explanation = msg
        error.status_code = response.status_code
        # TODO: respond with proper json error
        raise error
    """


@client_cache_region('static')
def ops_description(client, document_number, xml=False):

    # http://ops.epo.org/3.1/rest-services/published-data/publication/epodoc/EP0666666/description.json
    # http://ops.epo.org/3.1/rest-services/published-data/publication/epodoc/EP0666666.A2/description.json
    # http://ops.epo.org/3.1/rest-services/published-data/publication/epodoc/EP0666666.B1/description.json

    patent = normalize_patent(document_number, for_ops=True, as_dict=True)
    document_number = encode_epodoc_number(patent)

    url_tpl = '{baseuri}/published-data/publication/epodoc/description'
    url = url_tpl.format(baseuri=OPS_API_URI)

    log.info('Acquiring description for document "{}" from "{}"'.format(document_number, url))

    # Acquire description fulltext from OPS.
    with ops_client(client, xml=xml) as ops:
        response = ops._make_request(url, document_number)
        return handle_response(client, response, 'ops-description')


@client_cache_region('static')
def ops_claims(client, document_number, xml=False):

    # http://ops.epo.org/3.1/rest-services/published-data/publication/epodoc/EP0666666/claims.json

    patent = normalize_patent(document_number, for_ops=True, as_dict=True)
    document_number = encode_epodoc_number(patent)

    url_tpl = '{baseuri}/published-data/publication/epodoc/claims'
    url = url_tpl.format(baseuri=OPS_API_URI)

    log.info('Acquiring claims for document "{}" from "{}"'.format(document_number, url))

    # Acquire claims fulltext from OPS.
    with ops_client(client, xml=xml) as ops:
        response = ops._make_request(url, document_number)
        return handle_response(client, response, 'ops-claims')


@client_cache_region('search')
def ops_family_inpadoc(client, reference_type, document_number, constituents, xml=False):
    """
    Request family information from OPS in JSON format.

    reference_type = publication|application|priority
    constituents   = biblio|legal

    Examples:
    - http://ops.epo.org/3.1/rest-services/family/publication/docdb/EP.1491501.A1/biblio,legal
    - http://ops.epo.org/3.1/rest-services/family/publication/docdb/EP0666666/biblio
    - http://ops.epo.org/3.1/rest-services/family/publication/docdb/EP0666666.A2/biblio
    - http://ops.epo.org/3.1/rest-services/family/publication/docdb/EP0666666.B1/biblio

    """

    # Compute document identifier.
    document_id = split_patent_number(document_number)

    # Acquire family information from OPS.
    with ops_client(client, xml=xml) as ops:
        ops_id = epo_ops.models.Epodoc(document_id.country + document_id.number, document_id.kind)
        response = ops.family(reference_type, ops_id, constituents=read_list(constituents))

        if response.status_code == 404:
            ops_id = epo_ops.models.Docdb(document_id.number, document_id.country, document_id.kind)
            response = ops.family(reference_type, ops_id, constituents=read_list(constituents))

        return handle_response(client, response, 'ops-family')


def ops_family_publication_docdb_xml(client, reference_type, document_number, constituents):
    """
    Request family information from OPS in XML format.

    reference_type = publication|application|priority
    constituents   = biblio|legal

    Examples:
    - http://ops.epo.org/3.1/rest-services/family/publication/docdb/EP.1491501.A1/biblio,legal
    """

    # Compute document identifier.
    document_id = split_patent_number(document_number)
    ops_id = epo_ops.models.Docdb(document_id.number, document_id.country, document_id.kind)

    # Acquire family information from OPS.
    with ops_client(client, xml=True) as ops:
        response = ops.family(reference_type, ops_id, constituents=read_list(constituents))

    return handle_response(client, response, 'ops-family')


# Version the cache key so entries created with the previous default
# constituents (biblio,legal) are not reused after deployment.
@client_cache_region('search', 'ops_register', 'default-biblio')
def ops_register(client, reference_type, document_number, constituents=None, xml=False):
    """
    Request register information from OPS in JSON or XML format.

    reference_type = publication|application|priority

    Examples:
    - http://ops.epo.org/3.1/rest-services/register/publication/epodoc/EP2485810/biblio
    - http://ops.epo.org/3.1/rest-services/register/publication/epodoc/EP2485810/biblio,events.json
    """

    if constituents is None:
        constituents = 'biblio'

    # Compute document identifier.
    document_id = split_patent_number(document_number)
    #ops_id = epo_ops.models.Docdb(document_id.number, document_id.country, document_id.kind)
    ops_id = epo_ops.models.Epodoc(document_id.country + document_id.number, document_id.kind)

    # Acquire register information from OPS.
    with ops_client(client, xml=xml) as ops:
        response = ops.register(reference_type, ops_id, constituents=read_list(constituents))
        return handle_response(client, response, 'ops-register')


def handle_response(client, response, api_location):
    if response.status_code == 200:

        # Decode and measure content length.
        measure_response(client, response)

        # Decode body by content type.
        content_type = response.headers['content-type']

        if content_type.startswith('application/json'):
            # Decode OPS response from JSON
            return response.json()

        elif content_type.startswith('application/xml') or content_type.startswith('text/xml'):
            return response.text

        else:
            message = 'OPS service responded with unknown content type "{}"'.format(content_type)
            raise HTTPException(502, message)

    else:
        raise handle_error(response, api_location)


def measure_response(client, response):

    # Decode and measure content length.
    content_length = response.headers.get('Content-Length')
    if content_length and content_length.isdigit():
        client.metrics_manager.measure_upstream('ops', int(content_length), userid=getattr(client, 'userid', None))


def handle_error(response, location):
    """
    Convert an erroneous OPS response into a `ServiceError`.
    """
    response_dict = object_attributes_to_dict(response, ['url', 'status_code', 'reason', 'headers', 'content', 'text'])

    # Normalize header names, because HTTP header names are case-insensitive,
    # while consumers of the error envelope use lowercase JSON Pointer paths.
    response_dict['headers'] = headers_to_dict(response_dict['headers'])

    # Compute name
    name = 'http-response'
    body = response_dict['text']
    if 'CLIENT.CQL' in body:
        name = 'expression'

    if 'SERVER.DomainAccess' in body or 'EpoqueCommand short-circuited and fallback disabled' in body:
        response_dict['text'] += \
            "<br/><br/>" \
            "The OPS API might be in maintenance mode, this happens regularly at 05:00 a.m. <br/>" \
            "and usually does not last longer than 30 minutes."

    if isinstance(response_dict.get('content'), bytes):
        response_dict['content'] = response_dict['content'].decode('utf-8')

    detail = str(response.status_code) + ' ' + response.reason + ': ' + response.text
    response_json = ServiceError(location, name, response_dict, status_code=response.status_code, detail=detail)

    error_info = response_dict
    if error_info.get('status_code') == 404:
        error_content = error_info.get('text', '')
        url = error_info.get('url')
        status = str(error_info.get('status_code', '')) + ' ' + error_info.get('reason', '')

        if 'CLIENT.InvalidCountryCode' in error_content:
            ops_code = 'CLIENT.InvalidCountryCode'
            message = 'OPS API response ({status}, {ops_code}). url={url}'.format(status=status, ops_code=ops_code, url=url)
            log.error(message)
            return response_json

        if 'SERVER.EntityNotFound' in error_content:
            ops_code = 'SERVER.EntityNotFound'
            message = 'OPS API response ({status}, {ops_code}). url={url}'.format(status=status, ops_code=ops_code, url=url)
            log.warning(message)
            return response_json

        if 'OPS - 404' in error_content or 'Page not found' in error_content:
            ops_code = '404 OPS Page not found'
            message = 'OPS API response ({status}, {ops_code}). url={url}'.format(status=status, ops_code=ops_code, url=url)
            log.error(message)
            log.error('OPS API errors:\n{}'.format(pformat(response_json.errors)))
            response_json.status_code = 502
            return response_json

        if 'SERVER.NoExtendedFamily' in error_content:
            ops_code = 'SERVER.NoExtendedFamily'
            message = 'OPS API response ({status}, {ops_code}). url={url}'.format(status=status, ops_code=ops_code, url=url)
            log.warning(message)
            return response_json

        if 'This API version is not supported' in error_content:
            ops_code = '404 API version not supported'
            message = 'OPS API response ({status}, {ops_code}). url={url}'.format(status=status, ops_code=ops_code, url=url)
            log.error(message)
            response_json.status_code = 502
            return response_json

    log.error('OPS API errors:\n{}'.format(pformat(response_json.errors)))

    return response_json


@client_cache_region('static')
def pdf_document_build(client, patent):

    log.info('PDF {}: OPS attempt'.format(patent))

    # 1. collect all single pdf pages
    image_info = inquire_images(client, patent)
    if not image_info:
        msg = 'No image information for document={0}'.format(patent)
        # TODO: respond with proper json error
        raise HTTPException(404, msg)

    resource_info = image_info.get('FullDocument')
    if not resource_info:
        msg = 'No image information for document={0}, type=FullDocument'.format(patent)
        raise HTTPException(404, msg)

    page_count = int(resource_info['@number-of-pages'])
    log.info('OPS PDF builder will collect {0} pages for document {1}'.format(page_count, patent))
    pdf_pages = []
    for page_number in range(1, page_count + 1):
        page = get_ops_image_pdf(client, patent, page_number)
        pdf_pages.append(page)

    # 2. join single pdf pages
    pdf_document = pdf_join(pages=pdf_pages)

    # 3. add pdf metadata
    page_sections = None
    if 'ops:document-section' in resource_info:
        page_sections = resource_info['ops:document-section']
        #pprint(page_sections)

    metadata = pdf_make_metadata(patent, 'ip-navigator:digi42', page_count, page_sections)
    pdf_document = pdf_set_metadata(pdf_document, metadata)

    # TODO: 4. add attachments (e.g. xml)

    return pdf_document


def ops_biblio_documents(client, patent):
    """
    Acquire bibliographic information for a specific document.
    """
    data = get_ops_biblio_data(client, 'publication', patent)
    documents = to_list(data['ops:world-patent-data']['exchange-documents']['exchange-document'])
    return documents


@client_cache_region('medium')
def get_ops_biblio_data(client, reference_type, patent, xml=False):
    """
    Acquire bibliographic information for a specific document,
    in JSON or XML format.
    """

    # Compute document identifier.
    document_id = decode_patent_number(patent)
    if document_id.kind:
        ops_id = epo_ops.models.Docdb(document_id.number, document_id.country, document_id.kind)
    else:
        ops_id = epo_ops.models.Epodoc(document_id.country + document_id.number, document_id.kind)

    # Acquire bibliographic data from OPS.
    with ops_client(client, xml=xml) as ops:
        response = ops.published_data(reference_type, ops_id, constituents=['full-cycle'])
        return handle_response(client, response, 'ops-biblio')


@client_cache_region('medium')
def ops_document_kindcodes(client, patent):
    """
    Acquire all possible kind codes for a specific document.
    """

    error_msg_access = 'No bibliographic information for document={0}'.format(patent)

    log.info('Retrieving kindcodes for document {document}'.format(document=patent))
    documents = ops_biblio_documents(client, patent)

    kindcodes = []
    for document in documents:

        # TODO: check whether a single occurrance of "not found" should really raise this exception
        if '@status' in document and document['@status'] == 'not found':
            raise HTTPException(404, error_msg_access)

        kindcode = document['@kind']
        kindcodes.append(kindcode)

    return kindcodes


def _get_document_number_date(docref, id_type):
    docref_list = to_list(docref)
    for document_id in docref_list:
        if document_id['@document-id-type'] == id_type:
            if id_type == 'epodoc':
                doc_number = document_id['doc-number']['$']
            else:
                doc_number = document_id['country']['$'] + document_id['doc-number']['$'] + document_id['kind']['$']
            date = document_id.get('date', {}).get('$')
            return doc_number, date
    return None, None


def analytics_family(client, query):

    payload = {}
    family_has_statistics = {}
    family_has_designated_states = {}

    # A. aggregate list of publication numbers
    # http://ops.epo.org/3.1/rest-services/published-data/search/full-cycle/?q=pa=%22MAMMUT%20SPORTS%20GROUP%20AG%22
    # TODO: step through all pages
    response = ops_published_data_search(client, 'biblio', query, '1-50')
    pointer_results = JsonPointer('/ops:world-patent-data/ops:biblio-search/ops:search-result/exchange-documents')
    pointer_family_id = JsonPointer('/exchange-document/@family-id')
    pointer_publication_reference = JsonPointer('/exchange-document/bibliographic-data/publication-reference/document-id')

    # A.1 compute distinct list with unique families
    family_representatives = {}
    results = to_list(pointer_results.resolve(response))
    for result in results:
        family_id = pointer_family_id.resolve(result)
        # TODO: currently, use first document as family representative; this could change
        if family_id not in family_representatives:
            document_id_entries = pointer_publication_reference.resolve(result)
            doc_number, date = _get_document_number_date(document_id_entries, 'epodoc')
            if doc_number:
                family_representatives[family_id] = doc_number


    # B. Enrich all family representatives
    # http://ops.epo.org/3.1/rest-services/family/application/docdb/US19288494.xml
    for family_id, document_number in family_representatives.items():

        payload.setdefault(family_id, {})

        # B.1 Aggregate all family members
        try:
             family = ops_family_members(client, document_number)
             family_members = family.items
             payload[family_id]['family-members'] = family_members
        except Exception as ex:
            log.warning('Could not fetch OPS family for {0}'.format(document_number))
            continue

        # B.2 Use first active priority
        for family_member_raw in family.raw:
            if 'priority-claim' not in payload[family_id]:
                for priority_claim in to_list(family_member_raw['priority-claim']):
                    try:
                        if priority_claim['priority-active-indicator']['$'] == 'YES':
                            prio_number, prio_date = _get_document_number_date(priority_claim['document-id'], 'docdb')
                            payload[family_id]['priority-claim'] = {'number-docdb': prio_number, 'date': prio_date}
                    except KeyError:
                        pass

        # B.3 Compute word- and image-counts for EP publication
        for statistics_country in ['EP', 'WO', 'AT', 'CA', 'CH', 'GB', 'ES']:

            if family_id in family_has_statistics:
                break

            for family_member in family_members:
                pubref_number = family_member['publication']['number-epodoc']
                if pubref_number.startswith(statistics_country):
                    statistics = {}

                    # B.3.1 get data about claims
                    try:
                        claims_response = ops_claims(client, pubref_number)
                        pointer_claims = JsonPointer('/ops:world-patent-data/ftxt:fulltext-documents/ftxt:fulltext-document/claims')
                        claims = pointer_claims.resolve(claims_response)
                        claim_paragraphs = []
                        for part in to_list(claims['claim']['claim-text']):
                            claim_paragraphs.append(part['$'])
                        claim_text = '\n'.join(claim_paragraphs)
                        statistics['claims-language'] = claims['@lang']
                        statistics['claims-words-first'] = len(claim_paragraphs[0].split())
                        statistics['claims-words-total'] = len(claim_text.split())
                        statistics['claims-count'] = len(claim_paragraphs)

                    except Exception as ex:
                        log.warning('Could not fetch OPS claims for {0}'.format(pubref_number))

                    # B.3.2 get data about description
                    try:
                        description_response = ops_description(client, pubref_number)
                        pointer_description = JsonPointer('/ops:world-patent-data/ftxt:fulltext-documents/ftxt:fulltext-document/description')
                        descriptions = pointer_description.resolve(description_response)
                        description_paragraphs = []
                        for part in to_list(descriptions['p']):
                            description_paragraphs.append(part['$'])
                        description_text = '\n'.join(description_paragraphs)
                        statistics['description-words-total'] = len(description_text.split())

                    except Exception as ex:
                        log.warning('Could not fetch OPS description for {0}'.format(pubref_number))


                    if statistics:

                        # B.3.3 get data about image count
                        try:
                            pubref_number_docdb = family_member['publication']['number-docdb']
                            imginfo = inquire_images(client, pubref_number_docdb)
                            statistics['drawings-count'] = imginfo['META']['drawing-total-count']

                        except Exception as ex:
                            log.warning('Could not fetch OPS image information for {0}'.format(pubref_number_docdb))

                        family_member['statistics'] = statistics
                        family_has_statistics[family_id] = True
                        break

        # B.4 compute designated states
        pointer_designated_states = JsonPointer('/ops:world-patent-data/ops:register-search/reg:register-documents/reg:register-document/reg:bibliographic-data/reg:designation-of-states')
        for country in ['EP', 'WO']:

            if family_id in family_has_designated_states:
                break

            for family_member in family_members:
                pubref_number = family_member['publication']['number-epodoc']
                if pubref_number.startswith(country):
                    try:
                        reginfo_payload = ops_register(client, 'publication', pubref_number, 'biblio')
                    except:
                        log.warning('Could not fetch OPS register information for {0}'.format(pubref_number))
                        continue

                    designated_states_list = pointer_designated_states.resolve(reginfo_payload)
                    designated_states_info = to_list(designated_states_list)[0]
                    try:
                        regional_info = designated_states_info['reg:designation-pct']['reg:regional']
                        family_member.setdefault('register', {})
                        family_member['register']['designated-states'] = {
                            'gazette-num': designated_states_info['@change-gazette-num'],
                            'region': regional_info['reg:region']['reg:country']['$'],
                            'countries': list(_flatten_ops_json_list(regional_info['reg:country'])),
                        }
                        family_has_designated_states[family_id] = True
                        break

                    except Exception as ex:
                        log.error('Retrieving designated states for {0} failed.'.format(pubref_number))

    return payload


def ops_family_members(client, document_number):
    """
    Acquire all family members for a specific document.
    """

    pointer_results = JsonPointer('/ops:world-patent-data/ops:patent-family/ops:family-member')
    pointer_publication_reference = JsonPointer('/publication-reference/document-id')
    pointer_application_reference = JsonPointer('/application-reference/document-id')
    #pointer_priority_claim_reference = JsonPointer('/priority-claim/document-id')

    response = ops_family_inpadoc(client, 'publication', document_number, '')

    family_members = OPSFamilyMembers()

    family_members.raw = to_list(pointer_results.resolve(response))
    for result in family_members.raw:

        # B.1 get publication and application references
        pubref = pointer_publication_reference.resolve(result)
        pubref_number, pubref_date = _get_document_number_date(pubref, 'docdb')
        pubref_number_epodoc, pubref_date_epodoc = _get_document_number_date(pubref, 'epodoc')
        appref = pointer_application_reference.resolve(result)
        appref_number, appref_date = _get_document_number_date(appref, 'docdb')
        family_members.items.append({
            'publication': {'number-docdb': pubref_number, 'date': pubref_date, 'number-epodoc': pubref_number_epodoc, },
            'application': {'number-docdb': appref_number, 'date': appref_date},
            })

    #log.info('Family members for %s:\n%s', document_number, family_members)

    return family_members


class OPSFamilyMembers:

    def __init__(self):
        self.raw = []
        self.items = []

    def __repr__(self):
        return '<{name} object at 0x{id}>\nitems:\n{items}'.format(name=self.__class__.__name__, id=id(self), items=pformat(self.items))

    def publications_by_country(self, exclude=None, countries=None):
        exclude = exclude or []
        countries = countries or []
        assert isinstance(exclude, list)
        assert isinstance(countries, list)

        member_publications = []
        for country in countries:
            country = country.upper()
            for member in self.items:
                publication = member['publication']
                if publication['number-docdb'] in exclude or publication['number-epodoc'] in exclude:
                    continue

                publication_number = publication['number-docdb']

                if publication_number.upper().startswith(country):
                    member_publications.append(publication['number-docdb'])

        return member_publications


def _flatten_ops_json_list(ops_list):
    for ops_entry in ops_list:
        yield ops_entry['$']


"""
def _find_publication_number_by_prio_number():
    if 'priority-claim' in payload[family_id]:

        # find publication number by application (prio) number
        prio_number = payload[family_id]['priority-claim']['number']
        pubref_number = None
        for family_member in family_members:
            if family_member['application']['number'] == prio_number:
                pubref_number = family_member['publication']['number']
                break
"""


def _format_title(title):
    return '[{0}] {1}'.format(title.get('@lang', '').upper() or '', title['$'] or '')

def _format_abstract(abstract):
    if not abstract: return
    lines = to_list(abstract['p'])
    lines = [line['$'] for line in lines]
    return '[{0}] {1}'.format(abstract.get('@lang', '').upper() or '', '\n'.join(lines))

def _mogrify_parties(partylist, name):
    results = []
    parties = {}
    for party in partylist:
        key = party['@sequence']
        parties.setdefault(key, {})
        parties[key][party['@data-format']] = party[name]['name']['$']

    for key in sorted(parties.keys()):
        name_epodoc = parties[key]['epodoc'].replace('\u2002', ' ')
        name_original = parties[key]['original']
        entry = '{0}; {1}'.format(name_epodoc, name_original)
        results.append(entry)

    return results

def _result_list_compact(response):
    items = []

    pointer_results = JsonPointer('/ops:world-patent-data/ops:biblio-search/ops:search-result/exchange-documents')
    pointer_application_reference = JsonPointer('/exchange-document/bibliographic-data/application-reference/document-id')
    pointer_publication_reference = JsonPointer('/exchange-document/bibliographic-data/publication-reference/document-id')
    pointer_invention_title = JsonPointer('/exchange-document/bibliographic-data/invention-title')
    pointer_abstract = JsonPointer('/exchange-document/abstract')
    pointer_applicant = JsonPointer('/exchange-document/bibliographic-data/parties/applicants/applicant')
    pointer_inventor = JsonPointer('/exchange-document/bibliographic-data/parties/inventors/inventor')

    results = to_list(pointer_results.resolve(response))
    for result in results:

        pubref = pointer_publication_reference.resolve(result)
        pubref_number, pubref_date = _get_document_number_date(pubref, 'epodoc')
        pubref_date = pubref_date and '-'.join([pubref_date[:4], pubref_date[4:6], pubref_date[6:8]])

        appref = pointer_application_reference.resolve(result)
        appref_number, appref_date = _get_document_number_date(appref, 'epodoc')
        appref_date = appref_date and '-'.join([appref_date[:4], appref_date[4:6], appref_date[6:8]])

        try:
            titles = to_list(pointer_invention_title.resolve(result))
            titles = list(map(_format_title, titles))
        except JsonPointerException:
            titles = None

        try:
            abstracts = to_list(pointer_abstract.resolve(result))
            abstracts = list(map(_format_abstract, abstracts))
        except JsonPointerException:
            abstracts = None

        try:
            applicants = to_list(pointer_applicant.resolve(result))
            applicants = _mogrify_parties(applicants, 'applicant-name')
        except JsonPointerException:
            applicants = None

        try:
            inventors = to_list(pointer_inventor.resolve(result))
            inventors = _mogrify_parties(inventors, 'inventor-name')
        except JsonPointerException:
            inventors = None

        item = {
            'abstract': abstracts,
            'appdate': appref_date,
            'appnumber': appref_number,
            'pubdate': pubref_date,
            'pubnumber': pubref_number,
            'title': titles,
            'applicant': applicants,
            'inventor': inventors,
        }
        items.append(item)

    return items


def _summarize_metrics(payload, kind):

    try:
        metrics = payload['environments'][0]['dimensions'][0]['metrics']
    except KeyError:
        return 'error while computing value'

    total_response_size_entries = [item for item in metrics if item['name'] == kind][0]['values']
    #print total_response_size_entries

    total_response_sizes = [float(item['value']) for item in total_response_size_entries]
    #print total_response_sizes

    total = sum(total_response_sizes)
    return total


def ops_service_usage(client, date_begin, date_end):

    url = '{baseuri}/me/stats/usage?timeRange={date_begin}~{date_end}'.format(baseuri=OPS_DEVELOPERS_URI, **locals())
    log.info("Getting metrics at: {}".format(url))

    response = client._make_request(
        url, data={}, use_get=True,
    )

    payload = response.json()

    total_response_size = _summarize_metrics(payload, 'total_response_size')
    message_count = _summarize_metrics(payload, 'message_count')

    data = {
        'time-range':    '{date_begin} to {date_end}'.format(**locals()),
        'response-size': total_response_size,
        'message-count': message_count,
    }

    log.info('OPS service usage for client_key={client_key} from {date_begin} to {date_end} is {data}'.format(
        client_key=client.key, **locals()))

    return data


if __name__ == '__main__':  # pragma: nocover
    from patzilla.boot.framework import setup_environment
    client = setup_environment()["state"].client("ops")
    data = ops_service_usage(client, '06/11/2014', '09/12/2014')
    print('Time range:    {0}'.format(data['time-range']))
    print('Response size: {0}G'.format(data['response-size'] / float(10**9)))
    print('Message count: {0}'.format(data['message-count']))
