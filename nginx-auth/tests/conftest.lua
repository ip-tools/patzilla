local cjson = require('cjson')

local spy = require('luassert.spy')


-- Resolve modules like `lib/isis` the same way `access.lua` does.
package.path = 'lua/?.lua;' .. package.path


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

-- Deep-copy a table, used to give each test its own `ngx` environment.
local function deepcopy(orig)
    local orig_type = type(orig)
    local copy
    if orig_type == 'table' then
        copy = {}
        for orig_key, orig_value in next, orig, nil do
            copy[deepcopy(orig_key)] = deepcopy(orig_value)
        end
        setmetatable(copy, deepcopy(getmetatable(orig)))
    else
        copy = orig
    end
    return copy
end

-- Percent-encode a single value like `ngx.encode_args` does.
local function url_encode(value)
    return (tostring(value):gsub('([^%w%-%._~])', function(char)
        return string.format('%%%02X', string.byte(char))
    end))
end

-- A small replacement for `ngx.encode_args`, which is not part of the default
-- Lua environment. `access.lua` uses it to preserve the original request URI.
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


-- Mimic/emulate the `ngx` API.
-- TODO: Find a better/real emulator.
local ngx_emulator = {
    header = {},
    var = {
        host = 'patzilla.example.org',
        scheme = 'http',
    },
    INFO  = 'INFO:    ',
    WARN  = 'WARNING: ',
    ERROR = 'ERROR:   ',
    HTTP_GET = 2,
    HTTP_UNAUTHORIZED = 401,
    HTTP_INTERNAL_SERVER_ERROR = 500,
    time = now,
    utctime = now,
    encode_args = encode_args,
}


-- Provide a fresh `ngx` environment, recording all calls which decide about the request.
local function make_ngx(options)
    options = options or {}

    local env = deepcopy(ngx_emulator)
    env.var.request_uri = options.request_uri
    env.var.request_path = options.request_path or options.request_uri
    env.var.http_referer = options.referer
    env.var.scheme = options.scheme or 'http'
    env.var.host = options.host or env.var.host

    env.location = {
        capture = function(_, _)
            return options.response or {
                status = 200,
                body = cjson.encode({ authenticated = true, user = options.user or USER }),
                header = {},
            }
        end,
    }

    for _, name in ipairs({ 'exec', 'exit', 'log', 'redirect', 'say' }) do
        env[name] = spy.new(function() end)
    end

    ngx = env
    return env
end


return {
    deepcopy=deepcopy,
    make_ngx=make_ngx,
    now=now,
    USER=USER,
}
