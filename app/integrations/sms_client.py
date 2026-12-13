"""Platform SMS client stub.

Belongs to the platform's notification-centre ticket. The SAI outbound
guard test bans any reference to this module from app/modules/sai; the
injection harness (tests/guard_injection/) uses exactly this client to prove
the guard fails when a sai route references it.
"""

from __future__ import annotations


def send_sms(phone_number: str, content: str) -> None:
    raise NotImplementedError("sms delivery is owned by the notification-centre ticket")
