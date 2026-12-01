"""Keep authoritative equip stat updates synchronized with equip-copy landing."""


def equip_event(event):
    if event["type"] == "equip":
        return event
    if event["type"] == "backrow_transfer":
        return event.get("equip")
    return None


def order_equip_stat_events(events):
    """Attach pre-landing stat telemetry to its matching equip presentation.

    The native core may report the changed value during effect resolution,
    while the equip-copy event is deliberately queued until chain end.
    Leave independent changes in their original order.
    """
    result = [dict(event) for event in events]
    omitted = set()
    for i, event in enumerate(result):
        if event["type"] != "live_stats":
            continue
        target = (event["player"], event["slot"])
        for j in range(i + 1, len(result)):
            candidate = result[j]
            if candidate.get("type") in {"summon", "destroy", "tribute", "return_to_hand", "banish", "control_transfer", "field_to_grave"}:
                if ((candidate.get("player"), candidate.get("slot")) == target
                        or (candidate.get("old_player"), candidate.get("old_slot")) == target):
                    break
            equip = equip_event(candidate)
            if equip is None or (equip["target_player"], equip["target_slot"]) != target:
                continue
            if equip.get("stat_resolution") != event.get("stat_resolution"):
                continue
            link, equip_link = event.get("stat_chain_link"), equip.get("stat_chain_link")
            if link is not None and equip_link is not None and link != equip_link:
                continue
            updated = {**equip, "post_equip_stats": event}
            if candidate["type"] == "equip":
                result[j] = updated
            else:
                result[j] = {**candidate, "equip": updated}
            omitted.add(i)
            break
    return [event for i, event in enumerate(result) if i not in omitted]
