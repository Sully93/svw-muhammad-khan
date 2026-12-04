"""Keep only the URLs that this turn's tools returned in the operator's answer."""
import re

from google.genai import types

URL = re.compile(r"https?://[^\s)\]>\"']+")
MARKDOWN_LINK = re.compile(r"\[([^\]\n]*)\]\((https?://[^)\s]+)\)")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)


def returned_urls(callback_context, extra=()):
    events = callback_context.session.events
    texts = [text for event in events
             if event.invocation_id == callback_context.invocation_id and event.content
             for p in event.content.parts or [] if p.function_response
             for text in strings(p.function_response.response)]
    return {url.rstrip(".,;") for text in texts for url in URL.findall(text)} | set(extra)


def scrub(callback_context, llm_response, extra=()):
    """Replace links the tools never returned with their plain label."""
    content = llm_response.content
    parts = content.parts or [] if content else []
    if llm_response.partial or not parts or any(p.function_call for p in parts):
        return None
    allowed = returned_urls(callback_context, extra)

    def known(url):
        url = url.rstrip(".,;")
        return any(url == a or a.startswith(url) or url.startswith(a) for a in allowed)

    changed = False
    cleaned = []
    for part in parts:
        if not part.text or part.thought:
            cleaned.append(part)
            continue
        text = MARKDOWN_LINK.sub(lambda m: m.group(0) if known(m.group(2)) else m.group(1), part.text)
        text = URL.sub(lambda m: m.group(0) if known(m.group(0)) else "", text)
        changed = changed or text != part.text
        cleaned.append(types.Part(text=text) if text != part.text else part)
    if not changed:
        return None
    return llm_response.model_copy(update={"content": content.model_copy(update={"parts": cleaned})})
