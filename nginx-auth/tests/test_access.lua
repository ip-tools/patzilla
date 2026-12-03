-- luarocks make
-- luatest --verbose --no-capture

local assert = require('luassert')
local match = require('luassert.match')
local spy = require('luassert.spy')

local base64 = require('base64')
local cjson = require('cjson')
local sha1 = require('sha1')

-- Resolve modules like `lib/isis` the same way `access.lua` does.
package.path = 'lua/?.lua;' .. package.path

local config = require('config')
local isis = require('lib/isis')
local util = require('lib/util')

-- local inspect = require('inspect')

local NOW = 1796260400
local VALID_UNTIL = NOW + 199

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

-- Mimic/emulate the `ngx` API.
-- TODO: Find a better emulator.
local ngx_emulator = {
    header = {},
    var = {
        host = "patzilla.example.org"
    },
    INFO  = "INFO:    ",
    WARN  = "WARNING: ",
    ERROR = "ERROR:   ",
    HTTP_UNAUTHORIZED = 401,
    HTTP_INTERNAL_SERVER_ERROR = 500,
    time = now,
    utctime = now,
    decode_base64 = base64.decode,
    encode_base64 = base64.encode,
    hmac_sha1 = sha1.hmac,
    encode_args = cjson.encode,  -- FIXME: This is slightly wrong. It should encode for HTTP query args instead.
}

-- Provide a fresh `ngx` environment, recording all calls which decide about the request.
local function make_ngx(request_uri, request_path)
    local env = util.deepcopy(ngx_emulator)
    env.var.request_uri = request_uri
    env.var.request_path = request_path or request_uri
    for _, name in ipairs({ 'log', 'exec', 'say', 'exit' }) do
        env[name] = spy.new(function() end)
    end
    ngx = env
    return env
end

-- A signed authentication cookie, as issued after signing in.
local function make_token(user, expiration)
    make_ngx('/')
    return isis.encode_token(user or USER, expiration or VALID_UNTIL)
end

-- Run the access phase script for a request and return its `ngx` environment.
local function run_access(request_uri, options)
    options = options or {}
    local env = make_ngx(request_uri, options.path)
    env.var.cookie_Auth = options.cookie
    env.var.host = options.host or env.var.host
    assert(loadfile('lua/access.lua'))()
    return env
end

-- The script did not intervene, nginx continues to process the request.
local function assert_allowed(env, message)
    assert.spy(env.say, message).was_not.called()
    assert.spy(env.exec, message).was_not.called()
    assert.spy(env.exit, message).was_not.called()
end

local function assert_api_denied(env)
    assert.is_equal(401, env.status)
    assert.spy(env.say).was.called_with(match.has_match('access%-denied'))
    assert.spy(env.exit).was.called_with(401)
end

local function assert_login_required(env)
    assert.spy(env.exec).was.called_with('/auth')
end

local tests = {}

function tests.test_access_anonymous_index()
    -- Anonymous access to /index is permitted, but redirect to authentication page.
    local env = run_access('/index')

    assert.spy(env.log).was.called_with(match._, match.has_match('Require authentication to "/index"'))
    assert_login_required(env)
end

function tests.test_access_anonymous_whitelisted_paths()
    -- All routes in the anonymous whitelist are accessible without authentication.
    local paths = {
        '/auth',
        '/login',
        '/logout',
        '/static/test.png',
        '/api/identity/pwhash/secret',
        '/embed/item',
        '/ping',
        '/api/status/upstream/epo/ops',
    }
    for _, path in ipairs(paths) do
        local env = run_access(path)
        assert_allowed(env, ('Anonymous access to "%s" should be permitted'):format(path))
    end
end

function tests.test_access_anonymous_api()
    -- Access without permission is denied.
    assert_api_denied(run_access('/api/foo'))
end

function tests.test_access_authenticated_api()
    -- Access using an authenticated user is permitted.
    local env = run_access('/api/foo', { cookie = make_token() })

    assert_allowed(env)
    assert.is_equal(999, env.header['X-User-Id'])
    assert.is_equal('Hotzenplotz', env.header['X-User-Username'])
    assert.is_equal('Räuber Hotzenplotz', env.header['X-User-Fullname'])
    assert.is_equal('["foo","bar"]', env.header['X-User-Tags'])
    assert.is_equal('["feat1","feat2"]', env.header['X-User-Modules'])

    assert.spy(env.log).was.called_with(match._, match.has_match('Renewed cookie'))
end

function tests.test_access_admin_requires_staff_tag()
    local staff = util.deepcopy(USER)
    staff.tags = { 'staff' }

    assert_api_denied(run_access('/api/admin/users', { cookie = make_token() }))
    assert_login_required(run_access('/admin/users', { cookie = make_token() }))
    assert_allowed(run_access('/api/admin/users', { cookie = make_token(staff) }))
    assert_allowed(run_access('/admin/users', { cookie = make_token(staff) }))
end

function tests.test_access_expired_cookie()
    assert_api_denied(run_access('/api/foo', { cookie = make_token(USER, NOW - 1) }))
end

function tests.test_access_rewritten_expiration()
    -- Postponing the expiration of a token invalidates its signature.
    local token = make_token(USER, NOW - 1):gsub('^%d+', tostring(NOW + 3600))
    assert_api_denied(run_access('/api/foo', { cookie = token }))
end

function tests.test_access_tampered_payload()
    local timestamp, _, signature = make_token():match('^(%d+):([^:]+):([^:]+)$')
    local payload = base64.encode(cjson.encode({ userid = 1, tags = { 'staff' } }))
    local token = timestamp .. ':' .. payload .. ':' .. signature
    assert_api_denied(run_access('/api/admin/users', { cookie = token }))
end

function tests.test_access_malformed_cookie()
    -- Garbage is treated like an anonymous request instead of raising an error.
    for _, token in ipairs({ '', 'a', 'a:b', 'x:y:z', '::', '123:e30=:', '1:2:3:4' }) do
        assert_api_denied(run_access('/api/foo', { cookie = token }))
    end
end

function tests.test_access_logout_expires_cookie()
    -- Logging out must not renew the cookie, even when it is due for renewal.
    local env = run_access('/logout', { cookie = make_token() })

    assert_allowed(env)
    assert.is_equal('Auth=; Path=/; Max-Age=0', env.header['Set-Cookie'])
end

function tests.test_access_rules_apply_to_normalized_path()
    -- `options.path` is what nginx makes of the raw request URI.
    assert_api_denied(run_access('/static/../api/admin/users', { path = '/api/admin/users' }))
    assert_api_denied(run_access('/api/%61dmin/users', { path = '/api/admin/users', cookie = make_token() }))
    assert_login_required(run_access('//admin', { path = '/admin', cookie = make_token() }))
end

function tests.test_access_missing_request_path()
    -- An outdated nginx configuration denies requests instead of applying rules to the raw URI.
    local env = make_ngx('/static/test.png')
    env.var.request_path = nil
    assert(loadfile('lua/access.lua'))()

    assert.spy(env.exit).was.called_with(500)
end

-- Run the access phase script with the given hosts configured for anonymous access.
local function run_access_with_anonymous_hosts(hosts, request_uri, options)
    local configured = config.auth.anonymous_hosts
    config.auth.anonymous_hosts = hosts
    local ok, result = pcall(run_access, request_uri, options)
    config.auth.anonymous_hosts = configured
    assert(ok, result)
    return result
end

local PATENTVIEW = 'patentview.example.org'

function tests.test_access_patentview_api()
    -- Access to configured anonymous hosts is permitted.
    local env = run_access_with_anonymous_hosts({ PATENTVIEW }, '/api/foo', { host = PATENTVIEW })

    assert_allowed(env)
end

function tests.test_access_unconfigured_host_requires_login()
    -- Looking like a "patentview" domain is not enough.
    for _, host in ipairs({ PATENTVIEW, 'viewer.example.org', 'patview.example.org' }) do
        assert_api_denied(run_access('/api/foo', { host = host }))
    end
    for _, host in ipairs({ 'patentview.evil.example', 'patentview.example.org.evil.example' }) do
        assert_api_denied(run_access_with_anonymous_hosts({ PATENTVIEW }, '/api/foo', { host = host }))
    end
end

function tests.test_access_anonymous_host_protects_admin()
    local hosts = { PATENTVIEW }
    local options = { host = PATENTVIEW }

    assert_api_denied(run_access_with_anonymous_hosts(hosts, '/api/admin/users', options))
    assert_login_required(run_access_with_anonymous_hosts(hosts, '/admin/users', options))
end

function tests.test_access_without_anonymous_hosts_setting()
    -- A `config.lua` lacking the setting does not grant anonymous access.
    assert_api_denied(run_access_with_anonymous_hosts(nil, '/api/foo', { host = PATENTVIEW }))
end

return tests
