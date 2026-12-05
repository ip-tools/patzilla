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
local isis = require('lib/isis')
local util = require('lib/util')

-- Access rules must not be applied to `ngx.var.request_uri`. It is the raw request line,
-- where e.g. `/static/../api/admin` or `/api/%61dmin` do not look like what nginx routes to.
-- `ngx.var.uri` is already rewritten at this point, so `nginx.conf` preserves it.
local request_path = ngx.var.request_path
if not request_path then
    ngx.log(ngx.ERR, 'Missing `set $request_path $uri;` in nginx configuration')
    return ngx.exit(ngx.HTTP_INTERNAL_SERVER_ERROR)
end


-- ------------------------------------------
--  route firewall (whitelist)
-- ------------------------------------------

-- always permit access to ...

-- the authentication endpoints (password login & email magic links)
if request_path == "/auth" or request_path:find("^/auth/magic.*$") then
    return
end

-- the login form
if request_path:find("^/login.*$") then
    return
end

-- all static resources
if request_path:find("^/static.*$") then
    return
end

-- some api endpoints
if request_path:find("^/api/identity/pwhash.*$")
    or request_path:find("^/api/identity/magic%-link.*$")
    or request_path:find("^/api/identity/session.*$")
    or request_path:find("^/api/identity/logout.*$") then
    return
end

-- temporarily allow kindcode inquiry
if request_path:find("^/api/ops/.+/kindcodes$") then
    return
end

-- temporarily allow DPMAregister access
-- e.g. /api/dpma/register/patent/ES2023846
if request_path:find("^/api/dpma/register/.+$") then
    return
end

-- temporarily allow free embedding
if request_path:find("^/embed/.*$") then
    return
end

-- anonymous hosts, e.g. "patentview" domains
local is_admin_resource = request_path:find("^/admin.*$") or request_path:find("^/api/admin.*$")
local is_anonymous_host = util.table_contains(config.auth.anonymous_hosts or {}, ngx.var.host)
if not is_admin_resource and is_anonymous_host then
    return
end

-- allow /ping endpoints
if request_path:find("^/ping.*$") then
    return
end

-- allow /api/status endpoints
if request_path:find("^/api/status.*$") then
    return
end


-- ------------------------------------------
--  handle logout
-- ------------------------------------------
if request_path:find("^/logout.*$") then
    isis.delete_cookie()
    return
end


-- ------------------------------------------
--  verify cookie (nginx-auth HMAC cookie or Pyramid session cookie)
-- ------------------------------------------
local user = isis.verify_cookie() or isis.verify_session_cookie()
if user then

    -- permit admin access only to users with tag "staff"
    if is_admin_resource then
        if user.tags and util.table_contains(user.tags, 'staff') then
            return
        end
    else
        return
    end
end


-- ------------------------------------------
--  send proper '401 Unauthorized' response
-- ------------------------------------------

-- if request_path:find("^/static.*$") then
--     ngx.header.content_type = 'text/plain'
--     ngx.status = ngx.HTTP_UNAUTHORIZED
--     ngx.say('401 Unauthorized')
--     ngx.exit(ngx.status)
-- end

-- On API requests, respond with proper error json if cookie could not be verified
if request_path:find("^/api/.*$") then

    -- TODO: prefer window.location.href over ngx.var.http_referer
    local login_args = ngx.encode_args({came_from=ngx.var.http_referer})
    local error = {
        status='error',
        errors={{
            location    = 'Authentication subsystem',
            name        = 'access-denied',
            description = {
                url =           ngx.var.request_uri,
                status_code =   '401',
                reason =        'Unauthorized',
                headers =       {date = ngx.utctime() .. ' UTC'},
                content =       'Access to this resource was denied, the authentication token might have expired. ' ..
                                '&nbsp;&nbsp;' ..
                                '<a href="/login?' .. login_args .. '" role="button" class="btn">Sign in again...</a>',
            },
        }}
    }
    local payload = cjson.encode(error)

    ngx.header.content_type = 'application/json'
    ngx.status = ngx.HTTP_UNAUTHORIZED
    ngx.say(payload)
    ngx.exit(ngx.status)
    return
end

-- For all other requests, rewrite the URL so that we serve /auth if there's no valid token.
ngx.log(ngx.INFO, 'Require authentication to "' .. ngx.var.request_uri .. '"')
return ngx.exec("/auth")
