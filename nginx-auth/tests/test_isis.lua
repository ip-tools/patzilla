-- luarocks make
-- luatest --verbose --no-capture

local assert = require('luassert')
local spy = require('luassert.spy')

local base64 = require('base64')
local cjson = require('cjson')
local sha1 = require('sha1')

-- Resolve modules like `lib/isis` the same way `access.lua` does.
package.path = 'lua/?.lua;' .. package.path

local config = require('config')
local isis = require('lib/isis')
local util = require('lib/util')

local NOW = 1796260400

local USER = {
    userid = 999,
    username = 'Hotzenplotz',
    fullname = 'Räuber Hotzenplotz',
    tags = { 'foo', 'bar' },
    modules = { 'feat1', 'feat2' },
}

-- Mimic/emulate the `ngx` API.
local function make_ngx(options)
    options = options or {}

    local env = {
        header = {},
        var = {
            scheme = options.scheme or 'http',
        },
        INFO  = 'INFO:    ',
        WARN  = 'WARNING: ',
        ERROR = 'ERROR:   ',
        HTTP_GET = 2,
        HTTP_POST = 8,
        time = function()
            return NOW
        end,
        utctime = function()
            return NOW
        end,
        decode_base64 = base64.decode,
        encode_base64 = base64.encode,
        hmac_sha1 = sha1.hmac,
    }

    if options.session_cookie ~= nil then
        env.var['cookie_' .. config.auth.session_cookie_name] = options.session_cookie
    end

    env.location = {
        capture = spy.new(function(_, _)
            return options.response or {
                status = 200,
                body = cjson.encode({ authenticated = true, user = USER }),
                header = {},
            }
        end),
    }

    env.log = spy.new(function() end)

    ngx = env
    return env
end

-- A successful response from the identity session endpoint.
local function session_response(user, extra)
    local payload = { authenticated = true, user = user or USER }
    for key, value in pairs(extra or {}) do
        payload[key] = value
    end

    return {
        status = 200,
        body = cjson.encode(payload),
        header = {},
    }
end

-- Run a function with a temporary session cookie name and restore it afterwards.
local function with_session_cookie_name(name, callback)
    local previous = config.auth.session_cookie_name
    config.auth.session_cookie_name = name
    local ok, err = pcall(callback)
    config.auth.session_cookie_name = previous
    assert(ok, err)
end

local tests = {}

function tests.test_isis_verify_session_cookie_without_session_cookie()
    -- Without a native session cookie, the identity service is not consulted.
    local env = make_ngx()
    assert.is_nil(isis.verify_session_cookie())
    assert.spy(env.location.capture).was_not.called()

    env = make_ngx({ session_cookie = '' })
    assert.is_nil(isis.verify_session_cookie())
    assert.spy(env.location.capture).was_not.called()

    assert.is_nil(env.var.user_id)
    assert.is_nil(env.header['X-User-Id'])
end

function tests.test_isis_verify_session_cookie_rejects_invalid_identity_responses()
    -- Failed subrequests, malformed responses, and unauthenticated replies are
    -- all treated like an anonymous request.
    local cases = {
        {
            label = 'upstream failure',
            response = { status = 401, body = cjson.encode({ authenticated = true, user = USER }) },
        },
        {
            label = 'missing body',
            response = { status = 200, body = nil, header = {} },
        },
        {
            label = 'non-object JSON',
            response = { status = 200, body = 'false', header = {} },
        },
        {
            label = 'malformed JSON',
            response = { status = 200, body = '{"authenticated":', header = {} },
        },
        {
            label = 'not authenticated',
            response = session_response(USER, { authenticated = false }),
        },
        {
            label = 'missing user',
            response = { status = 200, body = cjson.encode({ authenticated = true }), header = {} },
        },
    }

    for _, case in ipairs(cases) do
        local env = make_ngx({ session_cookie = 'session-token', response = case.response })
        assert.is_nil(isis.verify_session_cookie(), case.label)
        assert.is_nil(env.var.user_id, case.label)
        assert.is_nil(env.header['X-User-Id'], case.label)
    end
end

function tests.test_isis_verify_session_cookie_accepts_authenticated_session()
    -- An authenticated session propagates the user and a renewed cookie.
    local renewed_cookie = 'patzilla_session=renewed; Path=/; HttpOnly'
    local response = session_response()
    response.header['Set-Cookie'] = renewed_cookie

    local env = make_ngx({ session_cookie = 'session-token', response = response })
    local user = isis.verify_session_cookie()

    assert.are.same(USER, user)

    assert.spy(env.location.capture).was.called(1)
    local call = env.location.capture.calls[1]
    assert.is_equal('/api/identity/session', call.vals[1])
    assert.is_equal(ngx.HTTP_GET, call.vals[2].method)

    assert.is_equal(USER.userid, env.var.user_id)
    assert.is_equal(USER.userid, env.header['X-User-Id'])
    assert.is_equal(USER.username, env.header['X-User-Username'])
    assert.is_equal(USER.fullname, env.header['X-User-Fullname'])
    assert.are.same(USER.tags, cjson.decode(env.header['X-User-Tags']))
    assert.are.same(USER.modules, cjson.decode(env.header['X-User-Modules']))
    assert.is_equal(renewed_cookie, env.header['Set-Cookie'])
end

function tests.test_isis_verify_session_cookie_accepts_minimal_user()
    -- Optional user attributes and a missing renewed cookie are handled gracefully.
    local minimal_user = { userid = 42, username = 'Minimal' }
    local env = make_ngx({
        session_cookie = 'session-token',
        response = session_response(minimal_user),
    })

    local user = isis.verify_session_cookie()

    assert.are.same(minimal_user, user)
    assert.is_equal('', env.header['X-User-Fullname'])
    assert.is_nil(env.header['X-User-Tags'])
    assert.is_nil(env.header['X-User-Modules'])
    assert.is_nil(env.header['Set-Cookie'])
end

function tests.test_isis_verify_session_cookie_uses_configured_cookie_name()
    -- The lookup honors the configured native session cookie name.
    with_session_cookie_name('custom_session', function()
        local env = make_ngx({ session_cookie = 'session-token', response = session_response() })

        assert.are.same(USER, isis.verify_session_cookie())
        assert.spy(env.location.capture).was.called(1)
    end)
end

function tests.test_isis_set_password_login_cookies_expires_native_session()
    -- Password login sets the authentication cookie and expires the native session.
    local env = make_ngx()
    isis.set_password_login_cookies(USER)

    local cookies = env.header['Set-Cookie']
    assert.is_equal('table', type(cookies))
    assert.is_equal(2, #cookies)
    assert.is_truthy(cookies[1]:match('^Auth=[^;]+; Path=/; HttpOnly$'))
    assert.is_equal(
        'patzilla_session=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT',
        cookies[2]
    )
    assert.is_nil(cookies[2]:find('Secure', 1, true))
end

function tests.test_isis_set_password_login_cookies_secure_deletion_for_prefixed_session()
    -- Browsers require Secure when deleting __Secure-/__Host- prefixed cookies.
    for _, name in ipairs({ '__Secure-session', '__Host-session' }) do
        with_session_cookie_name(name, function()
            local env = make_ngx()
            isis.set_password_login_cookies(USER)

            local cookies = env.header['Set-Cookie']
            assert.is_equal(2, #cookies)
            assert.is_truthy(cookies[1]:match('^Auth=[^;]+; Path=/; HttpOnly$'))
            assert.is_equal(
                name .. '=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure',
                cookies[2]
            )
        end)
    end
end

return tests
