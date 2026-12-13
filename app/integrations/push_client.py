"""Platform message-push client stub (WeChat / mini-program template
messages). Owned by the notification-centre ticket; banned inside
app/modules/sai by the outbound guard test.
"""

from __future__ import annotations


def push_message(user_id: str, template_id: str, payload: dict[str, str]) -> None:
    raise NotImplementedError("message push is owned by the notification-centre ticket")
