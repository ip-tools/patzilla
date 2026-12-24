<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" data-pdf-mode="${h.runtime_settings.config.get('mode', '')}">
<head>

    <title><%block name="title">
        % if page_title is not None:
            ${theme['ui.productname']} » ${page_title}
        % else:
            ${theme['ui.productname']}
        % endif
    </%block></title>

    <meta http-equiv="Content-Type" content="text/html; charset=UTF-8"/>
    <meta http-equiv="X-UA-Compatible" content="IE=edge">
    ## <meta name="keywords" content="${_(u'META_SITE_Keywords')}" />
    ## <meta name="description" content="${_(u'META_SITE_Description')}" />

    <meta name="application-name" content="${theme['ui.productname']}" />
    ## +Snippets
    <meta itemprop="name" content="${theme['ui.productname']}">
    <%block name="plus_description"></%block>

    <link rel="search" type="application/opensearchdescription+xml" title="${theme['ui.productname']}" href="/static/meta/opensearch.xml" />
    <link rel="shortcut icon" href="${url.app}/favicon.ico" />

    ## This must be rendered inline to get rid of monster url parameters as early as possible.
    <script type="application/javascript">
% if h.development_mode():
<%include file="urlcleaner.js"/>
% else:
<%include file="urlcleaner.min.js"/>
% endif
    </script>

</head>

<body>

    <!-- Application container element -->
    <div id="root-region"></div>
    ${self.application()}
</body>

</html>

<%def name="application_configuration()">
    <!-- Application configuration -->
    <script type="application/javascript">
        ${h.configuration_fiddler().render() | n}
    </script>
</%def>

<%def name="application_bundle(name)">
    <!-- Application bundle -->
    % if h.development_mode():
    <script type="text/javascript" src="/static/assets/commons.bundle.js"></script>
    <script type="text/javascript" src="/static/assets/app-${name}.bundle.js"></script>
    % else:
    <script type="text/javascript" src="/static/assets/commons.bundle.min.js"></script>
    <script type="text/javascript" src="/static/assets/app-${name}.bundle.min.js"></script>
    % endif
</%def>

<%def name="vendor_stylesheet()">
    <!-- Vendor stylesheet -->
    % if 'ui.stylesheet' in theme:
    <link rel="stylesheet" href="${theme['ui.stylesheet']}">
    % endif
</%def>
