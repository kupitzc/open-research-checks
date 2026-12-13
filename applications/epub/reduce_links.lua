-- A render-only filter. Preserve words, citation links and footnote
-- anchors. Quietly remove navigational interlinks back into the wider blog.
function Link(el)
  local target = el.target
  local local_html = not target:match("^%a[%w+.-]*:") and not target:match("^//")
                     and target:lower():match("%.html[%?#]?")
  local base = os.getenv("BOOK_INTERNAL_URL_PREFIX")
  local site_blog = base and base ~= "" and target:sub(1, #base) == base
  local label = pandoc.utils.stringify(el.content)
  if (local_html or site_blog) and label ~= "The longer version" then
    return el.content
  end
end
