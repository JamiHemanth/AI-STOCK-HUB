import uuid

from stockhub.modules.realtime.router import _event_allowed


def test_event_policy_enforces_branch_scope() -> None:
    branch_id = uuid.uuid4()
    other_branch_id = uuid.uuid4()
    event = {"payload": {"branch_id": str(branch_id)}}
    assert _event_allowed(event, {branch_id: {"inventory.read"}}, set())
    assert not _event_allowed(event, {other_branch_id: {"inventory.read"}}, set())
    assert _event_allowed(event, {}, {"branches.all"})


def test_unscoped_event_is_not_sent_to_branch_user() -> None:
    assert not _event_allowed({"payload": {}}, {uuid.uuid4(): {"inventory.read"}}, set())


def test_event_policy_honors_required_permission_within_branch() -> None:
    branch_id = uuid.uuid4()
    event = {
        "required_permission": "inventory.read",
        "payload": {"branch_id": str(branch_id)},
    }
    assert _event_allowed(event, {branch_id: {"inventory.read"}}, set())
    assert not _event_allowed(event, {branch_id: {"sales.create"}}, set())
