import re, time
from collections import defaultdict, deque

flood_tracker = defaultdict(lambda: deque())
repeat_tracker = {}

URL_RE = re.compile(r'(https?://|t\.me/|@\w+|\.ru|\.com|\.net)', re.I)

def check_flood(user_id, limit=5, window=10):
    now = time.time()
    q = flood_tracker[user_id]
    q.append(now)
    while q and now - q[0] > window:
        q.popleft()
    return len(q) > limit

def check_repeat(user_id, text):
    last = repeat_tracker.get(user_id)
    repeat_tracker[user_id] = text
    return last and last == text

def check_links(text):
    return bool(URL_RE.search(text))

def check_rules(text, rules):
    text_l = text.lower()
    for pattern, action, rtype in rules:
        if rtype == "word" and pattern in text_l:
            return pattern, action
        if rtype == "link" and check_links(text_l):
            return pattern, action
    return None, None
