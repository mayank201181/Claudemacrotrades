import time

import requests

UA = {"User-Agent": "MacroDesk-altdata/1.0 (+https://github.com/mayank201181/Claudemacrotrades)"}


def get(url, timeout=60, tries=3):
    err = None
    for k in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (k + 1))
    raise err
