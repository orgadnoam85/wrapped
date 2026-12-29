"""What is kept of a message. Text goes in, a length comes out."""
import re

# Blocks an app adds around a message. The person never typed them.
APP = re.compile(r'<(system-reminder|ide_[a-z_]+|browser_instruction|attached_files|user_info|git_status|open_and_recently_viewed_files|additional_data|timestamp|system_notification|environment_context|tools-used-before-summary|cursor_commands|external_links|image_files|manually_attached_skills|agent_skills|rules)\b[^>]*>.*?</\1>', re.S)
QUERY = re.compile(r'<user_query>(.*?)</user_query>', re.S)
CODEX_IDE = re.compile(r'^# Context from my IDE setup:.*?^## My request(?: for Codex)?:\s*', re.S | re.M)
PASTED = re.compile(r'<pasted_content\b[^>]*>.*?</pasted_content[^>]*>', re.S)


def own_text(text):
    """The message without what an app wrapped around it. Pasted text stays: sending it was the message."""
    q = QUERY.findall(text)
    if q: text = '\n'.join(q)
    return APP.sub(' ', CODEX_IDE.sub('', text)).strip()


def facts(text):
    """How long a message was, and its words only when that is all there was and there are three or fewer. Those are dropped later unless they repeat."""
    typed = PASTED.sub(' ', text).strip()
    short = re.sub(r'\s+', ' ', typed).lower()
    alone = typed == text.strip() and short and len(short) <= 24 and len(short.split()) <= 3 and not re.search(r'[\d@/\\_=:.]{3,}|\d{3,}', short)
    return dict(words=len(typed.split()), said=short if alone else None)
