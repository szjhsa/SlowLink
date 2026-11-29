"""Shared strong-code patterns used by matcher, code_rules and dedup."""

HYPHEN_REGISTER_RENEW_PATTERN = (
    r"(?<![A-Za-z0-9-])[A-Za-z0-9\u3400-\u9fff]{1,24}-"
    r"(?:Register|Renew)-"
    r"[A-Za-z0-9\u3400-\u9fff]{1,24}"
    r"(?:-[A-Za-z0-9\u3400-\u9fff]{1,24}){1,4}"
    r"(?=$|\s|[，。！？？；：、）】]|[,.;:)\]}>`~*](?![A-Za-z0-9_-]))"
)

# Project names may contain spaces ("光影Ultra hd movie server-30-Register_xx").
# The code must still fill the whole line, so trailing prose cannot be glued
# onto the suffix. A space next to the hyphen is not part of the name.
SPACED_REGISTER_RENEW_LINE_PATTERN = (
    r"(?m)^[ \t]*(?:\d{1,4}[.、)][ \t]*)?"
    r"(?![ \t]*\d{1,4}[.、)])"
    r"([^\s-]+(?:[ \t]+[^\s-]+)+-\d{1,6}"
    r"(?:-[^\s-]+)*-(?:Register|Renew)_"
    r"[A-Za-z0-9_@.#%+*\-]+?)"
    r"(?![A-Za-z0-9_@.#%+*\-])[^\n]*$"
)
