-- -*- coding: utf-8 -*-
-- (c) 2014 Andreas Motl, Elmyra UG <andreas.motl@elmyra.de>


-- ------------------------------------------
--  generic utilities
-- ------------------------------------------

-- http://stackoverflow.com/questions/2282444/how-to-check-if-a-table-contains-an-element-in-lua
function table_contains(table, element)
  for _, value in pairs(table) do
    if value == element then
      return true
    end
  end
  return false
end

function log(message, level)
    level = level or ngx.INFO
    ngx.log(level, message)
end

return {
    table_contains=table_contains,
    log=log,
}
