-- luarocks make
-- luatest --verbose --no-capture

local assert = require('luassert')
local match = require('luassert.match')
local spy = require('luassert.spy')

local base64 = require('base64')
local cjson = require('cjson')
local sha1 = require('sha1')

local isis = require('../lua/lib/isis')
local util = require('../lua/lib/util')

-- local inspect = require('inspect')

function now()
    return 1796260400
end

-- Mimic/emulate the `ngx` API.
-- TODO: Find a better emulator.
ngx_emulator = {
    header = {},
    var = {
        host = "patzilla.example.org"
    },
    INFO  = "INFO:    ",
    WARN  = "WARNING: ",
    ERROR = "ERROR:   ",
    log = print,
    exec = print,
    say = print,
    exit = print,
    time = now,
    utctime = now,
    decode_base64 = base64.decode,
    encode_base64 = base64.encode,
    hmac_sha1 = sha1.hmac,
    encode_args = cjson.encode,  -- FIXME: This is slightly wrong. It should encode for HTTP query args instead.
}

function load_module(name)
    -- Unload and load a Lua module.
    package.loaded[name] = nil
    return require(name)
end

local tests = {}

function tests.test_access_anonymous_index()
    -- Anonymous access to /index is permitted, but redirect to authentication page.

    ngx = util.deepcopy(ngx_emulator)
    ngx.var.request_uri = "/index"
    ngx.var.cookie_Auth = nil
    ngx.log = spy.new(function() end)
    ngx.exec = spy.new(function() end)

    local access = load_module("../lua/access")
    assert.is_equal(true, access)

    assert.spy(ngx.log).was.called_with(match._, match.has_match('Require authentication to "/index"'))
    assert.spy(ngx.exec).was.called_with(match.has_match('/auth'))
end

function tests.test_access_anonymous_login()
    -- Access to login page is permitted.
    ngx = util.deepcopy(ngx_emulator)
    ngx.var.request_uri = "/login"
    ngx.var.cookie_Auth = nil

    local access = load_module("../lua/access")
    assert.is_equal(true, access)
end

function tests.test_access_anonymous_logout()
    -- Access to logout page is permitted.
    ngx = util.deepcopy(ngx_emulator)
    ngx.var.request_uri = "/logout"
    ngx.var.cookie_Auth = nil
    local access = load_module("../lua/access")
    assert.is_equal(true, access)
end

function tests.test_access_anonymous_static()
    -- Access to static resources is permitted.
    ngx = util.deepcopy(ngx_emulator)
    ngx.var.request_uri = "/static/test.png"
    ngx.var.cookie_Auth = nil
    local access = load_module("../lua/access")
    assert.is_equal(true, access)
end

function tests.test_access_anonymous_api()
    -- Access without permission is denied.
    ngx = util.deepcopy(ngx_emulator)
    ngx.var.request_uri = '/api/foo'
    ngx.var["cookie_Auth"] = nil
    ngx.say = spy.new(function() end)
    local access = load_module("../lua/access")
    assert.is_equal(true, access)
    assert.spy(ngx.say).was.called_with(match.has_match('access--denied'))
end

function tests.test_access_authenticated_api()
    -- Access using an authenticated user is permitted.

    ngx = util.deepcopy(ngx_emulator)
    local user = {
        userid = 999,
        username = 'Hotzenplotz',
        fullname = 'Räuber Hotzenplotz',
        tags = { 'foo', 'bar' },
        modules = { 'feat1', 'feat2' },
    }
    ngx.var.request_uri = '/api/foo'
    ngx.var.cookie_Auth = isis.encode_token(user, 1796260599)
    ngx.say = spy.new(function() end)
    ngx.log = spy.new(function() end)

    local access = load_module("../lua/access")
    assert.is_equal(true, access)

    assert.is_equal(999, ngx.header['X-User-Id'])
    assert.is_equal('Hotzenplotz', ngx.header['X-User-Username'])
    assert.is_equal('Räuber Hotzenplotz', ngx.header['X-User-Fullname'])
    assert.is_equal('["foo","bar"]', ngx.header['X-User-Tags'])
    assert.is_equal('["feat1","feat2"]', ngx.header['X-User-Modules'])

    assert.spy(ngx.log).was.called_with(match._, match.has_match('Renewed cookie'))
end

function tests.test_access_patentview_api()
    -- Access to `patentview` domains is permitted.

    ngx = util.deepcopy(ngx_emulator)
    ngx.say = spy.new(function() end)
    local user = { userid = 'Hotzenplotz' }
    ngx.var.host = 'patentview.example.org'
    ngx.var.request_uri = '/api/foo'

    local access = load_module("../lua/access")
    assert.is_equal(true, access)

    -- Note: This assertion includes `is_not`, which negates the rest of the expression.
    assert.is_not.spy(ngx.say).was.called_with(match.has_match('access--denied'))
end

return tests
