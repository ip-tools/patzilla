-- Source - https://stackoverflow.com/q/55424093
-- Posted by Kousha
-- Retrieved 2026-12-03, License - CC BY-SA 4.0

package = "patzilla-nginx-auth"
version = "0.0-0"
source = {
	url = "git://github.com/ip-tools/patzilla.git"
}
description = {
   summary = "Nginx/Lua authentication layer for PatZilla",
   detailed = [[]],
   homepage = "https://github.com/ip-tools/patzilla/tree/main/nginx-auth",
}
dependencies = {
   "base64",
   -- "inspect",
   "lua >= 5.1",
   "luatest",
   "lua-cjson",
   "sha1",
}
build = {
    type = "builtin",
    modules = {
    }
}
