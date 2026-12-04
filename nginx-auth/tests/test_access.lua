local assert = require('luassert')
local match = require('luassert.match')

local cjson = require('cjson')

local conftest = require('tests/conftest')
local config = require('config')
local util = require('lib/util')

-- local inspect = require('inspect')

local SESSION_COOKIE_NAME = config.auth.session_cookie_name


-- A successful response from the identity session endpoint.
local function session_response(user)
    return {
        status = 200,
        body = cjson.encode({ authenticated = true, user = user or conftest.USER }),
        header = {},
    }
end

-- Run the access phase script for a request and return its `ngx` environment.
local function run_access(request_uri, options)
    options = options or {}
    local env = conftest.make_ngx({ request_uri = request_uri, request_path = options.path })
    env.var['cookie_' .. SESSION_COOKIE_NAME] = options.cookie
    env.var.cookie_Auth = options.legacy_cookie
    env.var.host = options.host or env.var.host
    if options.cookie then
        env.location.capture = function(_, _)
            return options.response or session_response(options.user)
        end
    end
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

function tests.test_util_log()
    conftest.make_ngx({ request_uri = '/' })
    util.log('Hotzenplotz')
end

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
        '/api/identity/session',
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
    -- Access using an authenticated session is permitted.
    local env = run_access('/api/foo', { cookie = 'session-token' })

    assert_allowed(env)
    assert.is_equal(999, env.header['X-User-Id'])
    assert.is_equal('Hotzenplotz', env.header['X-User-Username'])
    assert.is_equal('Räuber Hotzenplotz', env.header['X-User-Fullname'])
    assert.is_equal('["foo","bar"]', env.header['X-User-Tags'])
    assert.is_equal('["feat1","feat2"]', env.header['X-User-Modules'])
end

function tests.test_access_admin_requires_staff_tag()
    local staff = util.deepcopy(conftest.USER)
    staff.tags = { 'staff' }

    assert_api_denied(run_access('/api/admin/users', { cookie = 'session-token' }))
    assert_login_required(run_access('/admin/users', { cookie = 'session-token' }))
    assert_allowed(run_access('/api/admin/users', { cookie = 'session-token', user = staff }))
    assert_allowed(run_access('/admin/users', { cookie = 'session-token', user = staff }))
end

function tests.test_access_legacy_auth_cookie_is_ignored()
    -- The former nginx-auth HMAC cookie no longer authenticates requests.
    assert_api_denied(run_access('/api/foo', { legacy_cookie = 'legacy-token' }))
end

function tests.test_access_invalid_session_is_anonymous()
    -- Failed, malformed, or unauthenticated identity responses are treated like anonymous requests.
    local responses = {
        { status = 401, body = cjson.encode({ authenticated = true, user = conftest.USER }), header = {} },
        { status = 200, body = '{"authenticated":', header = {} },
        { status = 200, body = cjson.encode({ authenticated = false, user = nil }), header = {} },
        { status = 200, body = cjson.encode({ authenticated = true }), header = {} },
    }
    for _, response in ipairs(responses) do
        assert_api_denied(run_access('/api/foo', { cookie = 'session-token', response = response }))
    end
end

function tests.test_access_logout_expires_legacy_cookie()
    -- Logging out expires the former nginx-auth cookie. The session cookie is cleared by the application.
    local env = run_access('/logout')

    assert_allowed(env)
    assert.is_equal('Auth=; Path=/; Max-Age=0', env.header['Set-Cookie'])
end

function tests.test_access_rules_apply_to_normalized_path()
    -- `options.path` is what nginx makes of the raw request URI.
    assert_api_denied(run_access('/static/../api/admin/users', { path = '/api/admin/users' }))
    assert_api_denied(run_access('/api/%61dmin/users', {
        path = '/api/admin/users',
        cookie = 'session-token',
    }))
    assert_login_required(run_access('//admin', {
        path = '/admin',
        cookie = 'session-token',
    }))
end

function tests.test_access_missing_request_path()
    -- An outdated nginx configuration denies requests instead of applying rules to the raw URI.
    local env = conftest.make_ngx({ request_uri = '/static/test.png' })
    env.var.request_path = nil
    assert(loadfile('lua/access.lua'))()

    assert.spy(env.exit).was_called_with(500)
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
