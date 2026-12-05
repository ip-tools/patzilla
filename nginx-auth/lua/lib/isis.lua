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

-- Forward `Set-Cookie` headers issued by the application on an internal subrequest.
-- Multiple cookies arrive as a table, a single cookie as a string.
local function forward_set_cookie(response)
    local set_cookie = response.header and response.header['Set-Cookie']
    if not set_cookie then
        return
    end
    ngx.header['Set-Cookie'] = set_cookie
end

function verify_session_cookie()

    local session_token = ngx.var['cookie_' .. config.auth.session_cookie_name]
    if not session_token or session_token == "" then
        return nil
    end

    local response = ngx.location.capture('/api/identity/session', { method = ngx.HTTP_GET })

    -- Forward renewal and clearing cookies even when the session turned out to be
    -- invalid or expired.
    forward_set_cookie(response)

    if response.status ~= 200 or not response.body then
        return nil
    end

    local ok, payload = pcall(cjson.decode, response.body)
    if not ok or not payload or not payload.authenticated or not payload.user then
        return nil
    end

    -- Only the user id is forwarded to the upstream application. The application
    -- loads the remaining profile data itself.
    local user = payload.user
    ngx.var.user_id = user.userid

    return user

end

return {
    verify_session_cookie=verify_session_cookie,
}
