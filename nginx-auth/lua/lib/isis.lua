-- -*- coding: utf-8 -*-
-- (c) 2014 Andreas Motl, Elmyra UG <andreas.motl@elmyra.de>
--[[

(c) 2013, Stavros Korokithakis
http://www.stavros.io/posts/writing-an-nginx-authentication-module-in-lua/

(c) 2013, phear
https://github.com/phaer/nginx-lua-auth

]]

local cjson = require('cjson')
local config = require('config')
local util = require('lib/util')

function authenticate_user(mode, username, password)

    ngx.req.set_header('Content-Type', 'application/json')
    local response = ngx.location.capture(
        '/api/identity/auth',
        { method = ngx.HTTP_POST, body = cjson.encode({username=username, password=password}) }
    )

    if response.status == 200 then
        user = cjson.decode(response.body)
        if user.tags and util.table_contains(user.tags, 'login:disabled') then
            log_auth_outcome(mode, false, username, 'login-disabled')
            return nil, 'login-disabled'
        else
            log_auth_outcome(mode, true, username)
            return user, 'ok'
        end
    end

    log_auth_outcome(mode, false, username, 'login-failed')
    return nil, 'login-failed'

end

function log_auth_outcome(mode, success, username, reason)
    local success_string = success and 'succeeded' or 'failed'
    local reason_string = reason and reason or ''
    ngx.log(ngx.INFO, 'Authentication of user "' .. username .. '" ' .. success_string .. '. Reason: ' .. reason_string .. '. (mode=' .. mode .. ')')
end

function get_basic_credentials()
    local header = headers['Authorization']
    if header == nil or header:find(" ") == nil then
        return
    end

    local divider = header:find(' ')
    if header:sub(0, divider-1) ~= 'Basic' then
        return
    end

    local auth = ngx.decode_base64(header:sub(divider+1))
    if auth == nil or auth:find(':') == nil then
        return
    end

    divider = auth:find(':')
    local user = auth:sub(0, divider-1)
    local pass = auth:sub(divider+1)

    return user, pass
end

-- TODO: encode_token(), decode_token()
-- TODO: put username and/or userid into token

--[[
TODO: maybe use Jwt for token encoding, see also:
- https://github.com/Olivine-Labs/lua-jwt
- https://github.com/webscriptio/lib/blob/master/jwt.lua
]]

-- The signature covers the expiration timestamp, so it can not be changed by the client.
local function sign(timestamp, payload)
    return ngx.encode_base64(ngx.hmac_sha1(config.auth.hmac_secret, timestamp .. ":" .. payload))
end

function encode_token(user, timestamp)
    local payload = cjson.encode(user)
    return timestamp .. ":" .. ngx.encode_base64(payload) .. ":" .. sign(timestamp, payload)
end

-- Return user and expiration timestamp, or nothing if the token is malformed or not signed by us.
function decode_token(token)

    -- Split token into timestamp, payload and HMAC signature
    local timestamp, payload_wire, signature = token:match('^(%d+):([^:]+):([^:]+)$')
    if not timestamp then
        return
    end

    -- Verify the signature before looking into the payload.
    local payload = ngx.decode_base64(payload_wire)
    if not payload or sign(timestamp, payload) ~= signature then
        return
    end

    return cjson.decode(payload), tonumber(timestamp)
end

function set_cookie(user)
    -- set a session cookie: https://en.wikipedia.org/wiki/HTTP_cookie#Session_cookie
    local expires_after = config.auth.cookie_expiration
    local expiration = ngx.time() + expires_after
    local token = encode_token(user, expiration)

    local cookie = config.auth.cookie_name .. "=" .. token .. "; "
    -- @TODO: Don't include subdomains
    cookie = cookie .. "Path=/; "
    -- cookie = cookie .. "Domain=" .. ngx.var.server_name .. "; "

    -- don't use expiry when setting session cookies
    --cookie = cookie .. "Expires=" .. ngx.cookie_time(expiration) .. "; "
    --cookie = cookie .. "Max-Age=" .. expires_after .. "; "

    -- https://en.wikipedia.org/wiki/HTTP_cookie#Secure_cookie
    if ngx.var.scheme == 'https' then
        cookie = cookie .. "Secure; "
    end

    -- https://en.wikipedia.org/wiki/HTTP_cookie#HttpOnly_cookie
    cookie = cookie .. "HttpOnly"
    ngx.header['Set-Cookie'] = cookie
end

function delete_cookie()
    -- `Path` needs to match the one used by `set_cookie`.
    local cookie = config.auth.cookie_name .. "=; Path=/; Max-Age=0"
    ngx.header['Set-Cookie'] = cookie
end

function verify_cookie()

    local var_name = "cookie_" .. config.auth.cookie_name
    local token = ngx.var[var_name]

    -- Check that the cookie exists.
    if token ~= nil then

        -- If there's a cookie, decode it and verify its signature.
        local user, timestamp = decode_token(token)

        -- user must be present in cookie
        if type(user) ~= 'table' then
            ngx.log(ngx.WARN, 'Rejected invalid authentication cookie')
            return
        end

        -- Verify that the token did not expire.
        local ttl = timestamp - ngx.time()

        -- TODO: prevent timing attacks, see also:
        --[[
        http://codahale.com/a-lesson-in-timing-attacks/
        http://emerose.com/timing-attacks-explained
        http://seb.dbzteam.org/crypto/python-oauth-timing-hmac.pdf
        http://carlos.bueno.org/2011/10/timing.html
        http://www.levigross.com/2014/02/07/constant-time-comparison-functions-in-python-haskell-clojure-java-etc/
        see also: patzilla.util.web.identity
        ]]
        if ttl >= 0 then

            -- propagate userid/username to upstream service via http request headers
            ngx.var.user_id = user.userid

            -- propagate userid/username to downstream client via http response headers
            ngx.log(ngx.INFO, 'userid: ' .. user.userid)
            ngx.header['X-User-Id'] = user.userid
            ngx.header['X-User-Username'] = user.username
            ngx.header['X-User-Fullname'] = user.fullname
            if user.tags then
                ngx.header['X-User-Tags'] = cjson.encode(user.tags)
            end
            if user.modules then
                ngx.header['X-User-Modules'] = cjson.encode(user.modules)
            end

            -- automatic token renewal
            if ttl <= config.auth.cookie_renewal then
                ngx.log(ngx.INFO, 'Renewed cookie')
                set_cookie(user)
            end

            return user
        end
    end

end

function verify_session_cookie()

    local session_token = ngx.var['cookie_' .. config.auth.session_cookie_name]
    if not session_token or session_token == "" then
        return nil
    end

    local response = ngx.location.capture('/api/identity/session', { method = ngx.HTTP_GET })
    if response.status ~= 200 or not response.body then
        return nil
    end

    -- Forward a renewed session cookie, issued by the application on the subrequest, to the client.
    if response.header['Set-Cookie'] then
        ngx.header['Set-Cookie'] = response.header['Set-Cookie']
    end

    local ok, payload = pcall(cjson.decode, response.body)
    if not ok or not payload or not payload.authenticated or not payload.user then
        return nil
    end

    local user = payload.user
    ngx.var.user_id = user.userid
    ngx.header['X-User-Id'] = user.userid
    ngx.header['X-User-Username'] = user.username
    ngx.header['X-User-Fullname'] = user.fullname or ''
    if user.tags then
        ngx.header['X-User-Tags'] = cjson.encode(user.tags)
    end
    if user.modules then
        ngx.header['X-User-Modules'] = cjson.encode(user.modules)
    end

    return user

end

function set_password_login_cookies(user)
    -- This sets the [REDACTED] cookie.
    isis.set_cookie(user)
    local auth_cookie = ngx.header["Set-Cookie"]

    -- Match the native cookie's host-only scope and Path=/.
    local name = config.auth.session_cookie_name
    local expired_session = name ..
        "=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT"

    -- Browsers require Secure when deleting cookies with these prefixes.
    if name:sub(1, 9) == "__Secure-" or name:sub(1, 7) == "__Host-" then
        expired_session = expired_session .. "; Secure"
    end

    ngx.header["Set-Cookie"] = {auth_cookie, expired_session}
end

return {
    authenticate_user=authenticate_user,
    encode_token=encode_token,
    get_basic_credentials=get_basic_credentials,
    set_cookie=set_cookie,
    delete_cookie=delete_cookie,
    verify_cookie=verify_cookie,
    verify_session_cookie=verify_session_cookie,
    decode_referer=decode_referer,
    set_password_login_cookies=set_password_login_cookies,
}
