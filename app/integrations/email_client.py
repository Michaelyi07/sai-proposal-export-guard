"""Platform e-mail client stub.

Belongs to another ticket of the platform (notification centre). It exists
here only so the outbound guard test has a concrete platform client to ban:
app/modules/sai must NEVER import or reference this module — anything the
SAI module generates may leave the system only as a file after review
approval (order: 招商 AI 无外发通道守卫).
"""

from __future__ import annotations


def send_email(to_address: str, subject: str, body: str) -> None:
    raise NotImplementedError("email delivery is owned by the notification-centre ticket")
