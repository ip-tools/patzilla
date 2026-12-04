-- luarocks make
-- luatest --verbose --no-capture

local assert = require('luassert')
local match = require('luassert.match')
local spy = require('luassert.spy')

local base64 = require('base64')
local cjson = require('cjson')
local sha1 = require('sha1')

-- Resolve modules like `lib/isis` the same way `authentication.lua` does.
package.path = 'lua/?.lua;' .. package.path

local config = require('config')
local isis = require('lib/isis')
local util = require('lib/util')

-- local inspect = require('inspect')

local NOW = 1796260400

local USER = {
    userid = 999,
    username = 'Hotzenplotz',
    fullname = 'Räuber Hotzenplotz',
    tags = { 'foo', 'bar' },
    modules = { 'feat1', 'feat2' },
}

local function now()
    return NOW
end

-- Percent-encode a single value like `ngx.encode_args` does.
local function url_encode(value)
    return (tostring(value):gsub('([^%w%-%._~])', function(char)
        return string.format('%%%02X', string.byte(char))
    end))
end

-- A small replacement for `ngx.encode_args`, which is not part of the default
-- Lua environment. It is used by `util.get_uri` to build redirect URLs.
local function encode_args(args)
    local parts = {}
    for key, value in pairs(args or {}) do
        if value ~= nil then
            parts[#parts + 1] = url_encode(key) .. '=' .. url_encode(value)
        end
    end
    table.sort(parts)
    return table.concat(parts, '&')
end

local function url_decode(value)
    value = value:gsub('+', ' ')
    return (value:gsub('%%(%x%x)', function(hex)
        return string.char(tonumber(hex, 16))
    end))
end

-- A small replacement for `ngx.decode_args`, used by `util.decode_referer`.
local function decode_args(query)
    local args = {}
    for pair in (query or ''):gmatch('[^&]+') do
        local key, value = pair:match('^([^=]*)=(.*)$')
        if key then
            args[url_decode(key)] = url_decode(value)
        else
            args[url_decode(pair)] = ''
        end
    end
    return args
end

-- Mimic the identity service which `isis.authenticate_user` talks to.
local function identity_response(credentials)
    if credentials.username == 'Hotzenplotz' and credentials.password == 'geheim' then
        return { status = 200, body = cjson.encode(USER) }
    end

    if credentials.username == 'disabled' then
        local disabled = util.deepcopy(USER)
        disabled.tags = { 'login:disabled' }
        return { status = 200, body = cjson.encode(disabled) }
    end

    return { status = 401, body = cjson.encode({ status = 'error' }) }
end

-- Mimic/emulate the `ngx` API.
-- TODO: Find a better emulator.
local ngx_emulator = {
    header = {},
    var = {
        request_uri = '/index',
        scheme = 'http',
    },
    INFO  = "INFO:    ",
    WARN  = "WARNING: ",
    ERROR = "ERROR:   ",
    HTTP_POST = 8,
    HTTP_UNAUTHORIZED = 401,
    HTTP_INTERNAL_SERVER_ERROR = 500,
    time = now,
    utctime = now,
    decode_base64 = base64.decode,
    encode_base64 = base64.encode,
    hmac_sha1 = sha1.hmac,
    encode_args = encode_args,
    decode_args = decode_args,
}

-- Provide a fresh `ngx` environment, recording all calls which decide about the request.
local function make_ngx(options)
    options = options or {}

    local env = util.deepcopy(ngx_emulator)
    env.var.request_uri = options.request_uri or '/index'
    env.var.http_referer = options.referer
    env.var.scheme = options.scheme or 'http'

    env.req = {
        get_headers = function()
            return options.headers or {}
        end,
        get_method = function()
            return options.method or 'GET'
        end,
        get_post_args = function()
            return options.post_args or {}, nil
        end,
        set_header = spy.new(function() end),
    }

    env.location = {
        capture = function(_, request)
            local credentials = cjson.decode(request.body)
            return (options.identity or identity_response)(credentials)
        end,
    }

    for _, name in ipairs({ 'log', 'say', 'exit', 'redirect' }) do
        env[name] = spy.new(function() end)
    end

    ngx = env
    return env
end

-- Run the authentication phase script for a request and return its `ngx` environment.
local function run_authentication(options)
    local env = make_ngx(options)
    assert(loadfile('lua/authentication.lua'))()
    return env
end

-- Run the authentication phase script using the given authentication mode.
local function run_authentication_with_mode(mode, options)
    local previous = config.auth.mode
    config.auth.mode = mode
    local ok, result = pcall(run_authentication, options)
    config.auth.mode = previous
    assert(ok, result)
    return result
end

-- Split a redirect target into its path and query arguments.
local function parse_redirect(uri)
    local path, query = uri:match('^([^?]*)%??(.*)$')
    return path, decode_args(query)
end

local function assert_redirect(env, expected_path, expected_args)
    assert.is_equal(1, #env.redirect.calls)

    local uri = env.redirect.calls[1].vals[1]
    local path, args = parse_redirect(uri)
    assert.is_equal(expected_path, path)
    for key, value in pairs(expected_args or {}) do
        assert.is_equal(value, args[key])
    end
    return uri
end

local function assert_no_redirect(env)
    assert.spy(env.redirect).was_not.called()
end

local function assert_cookie_set(env)
    local cookie = env.header['Set-Cookie']
    assert.is_not_nil(cookie)
    assert.is_truthy(cookie:match('^Auth=[^;]+; Path=/;'))
    return cookie
end

local tests = {}

function tests.test_authentication_basic_auth_success()
    -- Valid basic credentials issue a cookie and reload the page.
    local env = run_authentication_with_mode('basic-auth', {
        headers = { Authorization = 'Basic ' .. base64.encode('Hotzenplotz:geheim') },
    })

    assert.is_equal('text/html', env.header.content_type)
    assert.spy(env.say).was.called_with(match.has_match('location.reload'))
    assert.spy(env.req.set_header).was.called_with('Content-Type', 'application/json')
    assert_cookie_set(env)
    assert_no_redirect(env)
    assert.spy(env.exit).was_not.called()
end

function tests.test_authentication_basic_auth_missing_credentials()
    -- A missing or unsupported Authorization header is treated like bad credentials.
    for _, headers in ipairs({
        {},
        { Authorization = 'Bearer token' },
        { Authorization = 'Basic ' .. base64.encode('Hotzenplotz:wrong') },
    }) do
        local env = run_authentication_with_mode('basic-auth', { headers = headers })

        assert.is_equal(401, env.status)
        assert.is_equal('text/plain', env.header.content_type)
        assert.is_equal('Basic realm=""', env.header.www_authenticate)
        assert.spy(env.say).was.called_with('401 Unauthorized')
        assert.is_nil(env.header['Set-Cookie'])
        assert_no_redirect(env)
    end
end

function tests.test_isis_set_cookie_secure_attribute_depends_on_scheme()
    -- Only cookies issued over HTTPS are marked with the Secure attribute.
    local env = make_ngx({ scheme = 'https' })
    isis.set_cookie(USER)

    local cookie = env.header['Set-Cookie']
    assert.is_not_nil(cookie)
    assert.is_truthy(cookie:match('^Auth=[^;]+; Path=/; Secure; HttpOnly$'))

    env = make_ngx({ scheme = 'http' })
    isis.set_cookie(USER)

    cookie = env.header['Set-Cookie']
    assert.is_not_nil(cookie)
    assert.is_truthy(cookie:match('^Auth=[^;]+; Path=/; HttpOnly$'))
    assert.is_nil(cookie:find('Secure', 1, true))
end

function tests.test_isis_get_basic_credentials_rejects_malformed_credentials()
    -- Both undecodable credentials and decoded values without a colon are
    -- rejected by the early return.
    local env = make_ngx()

    headers = { Authorization = 'Basic ' .. base64.encode('Hotzenplotz') }
    local username, password = isis.get_basic_credentials()
    assert.is_nil(username)
    assert.is_nil(password)

    env.decode_base64 = function()
        return nil
    end
    headers = { Authorization = 'Basic invalid' }
    username, password = isis.get_basic_credentials()
    assert.is_nil(username)
    assert.is_nil(password)
end

function tests.test_util_decode_referer_without_query_arguments()
    -- Referers without a query string yield the plain path and no arguments.
    make_ngx({ referer = '/admin' })
    local path, args = util.decode_referer()

    assert.is_equal('/admin', path)
    assert.are.same({}, args)
end

function tests.test_authentication_login_form_get_redirects_to_login()
    -- GET requests are redirected to the login form, preserving the target URI.
    local env = run_authentication_with_mode('login-form', { request_uri = '/' })
    assert_redirect(env, '/login', {})

    env = run_authentication_with_mode('login-form', { request_uri = '/index?foo=bar' })
    assert_redirect(env, '/login', { came_from = '/index?foo=bar' })
end

function tests.test_authentication_login_form_post_success_with_referer()
    -- After signing in, the browser is sent back to the referer target.
    local env = run_authentication_with_mode('login-form', {
        method = 'POST',
        post_args = { username = 'Hotzenplotz', password = 'geheim' },
        referer = '/login?came_from=%2Fadmin',
    })

    assert_redirect(env, '/admin', {})
    assert_cookie_set(env)
    assert.spy(env.log).was.called_with(match._, match.has_match('Redirecting back to /admin'))
end

function tests.test_authentication_login_form_post_success_without_referer()
    -- Without a target, signing in lands on the index page.
    local env = run_authentication_with_mode('login-form', {
        method = 'POST',
        post_args = { username = 'Hotzenplotz', password = 'geheim' },
    })

    assert_redirect(env, '/', {})
    assert_cookie_set(env)
end

function tests.test_authentication_login_form_post_success_overrides_came_from()
    -- An explicit `came_from` form field takes precedence over the referer.
    local env = run_authentication_with_mode('login-form', {
        method = 'POST',
        post_args = {
            username = 'Hotzenplotz',
            password = 'geheim',
            came_from = '/dashboard',
        },
        referer = '/login?came_from=%2Fignored',
    })

    assert_redirect(env, '/dashboard', {})
    assert_cookie_set(env)
end

function tests.test_authentication_login_form_post_failure()
    -- Bad credentials redirect back to the login form with error details.
    for _, credentials in ipairs({
        { username = 'Hotzenplotz', password = 'wrong', reason = 'login-failed' },
        { username = 'disabled', password = 'geheim', reason = 'login-disabled' },
    }) do
        local env = run_authentication_with_mode('login-form', {
            method = 'POST',
            post_args = { username = credentials.username, password = credentials.password },
            referer = '/login?came_from=%2Fadmin',
        })

        assert_redirect(env, '/login', {
            came_from = '/admin',
            username = credentials.username,
            error = 'true',
            reason = credentials.reason,
        })
        assert.is_nil(env.header['Set-Cookie'])
        assert.spy(env.log).was.called_with(match._, match.has_match('Redirecting back to /login'))
    end
end

function tests.test_authentication_login_form_other_method_is_ignored()
    -- Methods other than GET and POST do not invoke an authentication handler.
    local env = run_authentication_with_mode('login-form', { method = 'PUT' })

    assert_no_redirect(env)
    assert.spy(env.say).was_not.called()
    assert.spy(env.exit).was_not.called()
end

function tests.test_authentication_unsupported_mode()
    -- Unknown authentication modes fail loudly instead of permitting access.
    local env = run_authentication_with_mode('oauth', { request_uri = '/index' })

    assert.is_equal('text/plain', env.header.content_type)
    assert.spy(env.say).was.called_with(match.has_match('Internal Server Error'))
    assert.spy(env.say).was.called_with(match.has_match('does not implement mode "oauth"'))
    assert.spy(env.exit).was.called_with(500)
end

return tests
