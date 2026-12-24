"""Exact source anchors. A changed pin must fail before publication."""
def once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise ValueError(f'expected one {old[:80]!r}, found {n}')
    return text.replace(old, new)
