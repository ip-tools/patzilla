local cjson = require('cjson')
local base64 = require('base64')

local spy = require('luassert.spy')


-- Resolve modules like `lib/isis` the same way `access.lua` does.
package.path = 'lua/?.lua;' .. package.path

local util = require('lib/util')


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


-- Mimic/emulate the `ngx` API.
-- TODO: Find a better/real emulator.
local ngx_emulator = {
    header = {},
    var = {
        host = "patzilla.example.org",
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
    encode_args = encode_args,
    decode_args = decode_args,
}


-- Mimic the identity service which `isis.authenticate_user` talks to.
local SESSION_COOKIE = 'patzilla_session=session-token; Path=/; HttpOnly'
local LEGACY_COOKIE_EXPIRY = 'Auth=; Path=/; Max-Age=0'

local function identity_response(credentials)
    if credentials.username == 'Hotzenplotz' and credentials.password == 'geheim' then
        return {
            status = 200,
            body = cjson.encode(USER),
            header = { ['Set-Cookie'] = { SESSION_COOKIE, LEGACY_COOKIE_EXPIRY } },
        }
    end

    if credentials.username == 'disabled' then
        local disabled = util.deepcopy(USER)
        disabled.tags = { 'login:disabled' }
        return { status = 200, body = cjson.encode(disabled), header = {} }
    end

    return { status = 401, body = cjson.encode({ status = 'error' }), header = {} }
end


-- Provide a fresh `ngx` environment, recording all calls which decide about the request.
local function make_ngx(options)
    options = options or {}

    local env = util.deepcopy(ngx_emulator)
    env.var.request_uri = options.request_uri
    env.var.request_path = options.request_path or options.request_uri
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

    for _, name in ipairs({ 'exec', 'exit', 'log', 'redirect', 'say' }) do
        env[name] = spy.new(function() end)
    end

    ngx = env
    return env
end


return {
    decode_args=decode_args,
    make_ngx=make_ngx,
    now=now,
    SESSION_COOKIE=SESSION_COOKIE,
    LEGACY_COOKIE_EXPIRY=LEGACY_COOKIE_EXPIRY,
    USER=USER,
}
