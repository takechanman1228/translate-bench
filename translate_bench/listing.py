"""Which measured translations to show in current rankings.

Historical scores and judge identities stay in the reproducible measurement files.
Only retire an entry when its replacement is in the same release.
"""

REPLACEMENTS = {"gpt-6.2-astra": "gpt-6.3-astra"}


def listed_ids(ids):
    """Keep registry order and handle older releases without the replacement."""
    available = dict.fromkeys(ids)
    return [sid for sid in available if REPLACEMENTS.get(sid) not in available]
