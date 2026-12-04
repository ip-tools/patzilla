-- Resolve modules like `lib/isis` the same way `access.lua` does.
package.path = 'lua/?.lua;' .. package.path

local base64 = require('base64')
local sha1 = require('sha1')

local spy = require('luassert.spy')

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
    encode_base64 = base64.encode,
    hmac_sha1 = sha1.hmac,
    encode_args = encode_args,
    decode_args = decode_args,
}


-- Provide a fresh `ngx` environment, recording all calls which decide about the request.
function make_ngx(request_uri, request_path)
    local env = util.deepcopy(ngx_emulator)
    env.var.request_uri = request_uri
    env.var.request_path = request_path or request_uri
    for _, name in ipairs({ 'log', 'exec', 'say', 'exit' }) do
        env[name] = spy.new(function() end)
    end
    ngx = env
    return env
end


return {
    decode_args=decode_args,
    make_ngx=make_ngx,
    ngx_emulator=ngx_emulator,
    now=now,
    NOW=NOW,
    USER=USER,
}
