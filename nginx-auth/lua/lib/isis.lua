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

-- Forward `Set-Cookie` headers issued by the application on an internal subrequest.
-- Multiple cookies arrive as a table, a single cookie as a string.
local function forward_set_cookie(response)
    local set_cookie = response.header and response.header['Set-Cookie']
    if not set_cookie then
        return
    end
    ngx.header['Set-Cookie'] = set_cookie
end

function authenticate_user(mode, username, password)

    ngx.req.set_header('Content-Type', 'application/json')
    local response = ngx.location.capture(
        '/api/identity/auth',
        { method = ngx.HTTP_POST, body = cjson.encode({username=username, password=password}) }
    )

    if response.status == 200 then
        local ok, user = pcall(cjson.decode, response.body)
        if not ok or type(user) ~= 'table' then
            log_auth_outcome(mode, false, username, 'invalid-response')
            return nil, 'login-failed'
        end
        if user.tags and util.table_contains(user.tags, 'login:disabled') then
            log_auth_outcome(mode, false, username, 'login-disabled')
            return nil, 'login-disabled'
        else
            -- The application owns the session cookie, pass it through to the browser.
            forward_set_cookie(response)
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

function delete_legacy_cookie()
    -- Expire the former nginx-auth cookie. Its `Path` was always `/`.
    ngx.header['Set-Cookie'] = config.auth.legacy_cookie_name .. "=; Path=/; Max-Age=0"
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

    local ok, payload = pcall(cjson.decode, response.body)
    if not ok or not payload or not payload.authenticated or not payload.user then
        return nil
    end

    -- Forward a renewed session cookie, issued by the application on the subrequest, to the client.
    forward_set_cookie(response)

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

return {
    authenticate_user=authenticate_user,
    get_basic_credentials=get_basic_credentials,
    delete_legacy_cookie=delete_legacy_cookie,
    verify_session_cookie=verify_session_cookie,
}
