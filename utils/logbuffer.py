"""
utils/logbuffer.py — ține ultimele linii de log în memorie, ca dashboard-ul să
poată afișa o „consolă live" (fără să afecteze log-urile normale din panou).

Cum se leagă:
  - main.py apeleaza attach() DUPA logging.basicConfig (ca sa nu strice consola host).
  - dashboard-ul citeste get_lines() si le afiseaza, reimprospatand periodic.

Totul ruleaza in acelasi proces, deci buffer-ul e partajat intre bot si dashboard.
"""
import logging
from collections import deque
from threading import Lock

_MAX = 800
_buffer = deque(maxlen=_MAX)
_lock = Lock()
_attached = False


class _RingHandler(logging.Handler):
    def emit(self, record):
        try:
            line = self.format(record)
        except Exception:
            return
        with _lock:
            _buffer.append(line)


def attach():
    """Adauga handler-ul la root logger (o singura data)."""
    global _attached
    if _attached:
        return
    h = _RingHandler()
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logging.getLogger().addHandler(h)
    _attached = True


def get_lines() -> list:
    with _lock:
        return list(_buffer)
