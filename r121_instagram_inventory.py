"""Read-only inspection of recent Instagram media before history reconciliation.

Never calls POST, edits Instagram, or updates local/GitHub history. Every
pagination or identity ambiguity blocks recovery. The account identity is
separately verified by the preceding live token health job.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo


class InventoryInconclusive(ValueError):
    pass


def inventory(request, token, *, since=date(2026, 12, 11), max_pages=10):
    """Return IDs and Toronto days for published Instagram media since cutoff.

    Requires at least one older media object as a completeness sentinel.
    This is a conservative criterion for a known established Instagram page.
    """
    toronto = ZoneInfo("America/Toronto")
    seen = set()
    after = None
    pages = 0
    newer = []
    older_found = False
    while pages < max_pages:
        params = {
            "fields": "id,media_type,timestamp,permalink",
            "limit": 100,
        }
        if after:
            params["after"] = after
        response = request("GET", "me/media", token, params)
        pages += 1
        if not isinstance(response, dict) or not isinstance(response.get("data"), list):
            raise InventoryInconclusive("Instagram media inventory unavailable")
        items = response["data"]
        for item in items:
            if not isinstance(item, dict):
                raise InventoryInconclusive("Malformed Instagram media record")
            item_id = str(item.get("id", ""))
            timestamp = item.get("timestamp", "")
            if not item_id.isdigit() or not isinstance(timestamp, str):
                raise InventoryInconclusive("Media ID or timestamp missing")
            try:
                when = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if when.tzinfo is None:
                    raise ValueError("missing timezone")
                day = when.astimezone(toronto).date()
            except ValueError as exc:
                raise InventoryInconclusive("Unparseable Instagram media timestamp") from exc
            if item_id in seen:
                raise InventoryInconclusive("Repeated Instagram pagination object")
            seen.add(item_id)
            if day >= since:
                newer.append((item_id, day.isoformat(), str(item.get("media_type",""))))
            else:
                older_found = True
        # Assuming media list newest-first, the check still blocks if a
        # recent media item occurs on any page inspected.
        if older_found:
            break
        paging = response.get("paging", {})
        if not isinstance(paging, dict):
            raise InventoryInconclusive("Invalid Instagram pagination")
        next_page = paging.get("next")
        if not next_page:
            break
        cursor = paging.get("cursors", {})
        if not isinstance(cursor, dict):
            raise InventoryInconclusive("Missing pagination cursor")
        next_after = cursor.get("after")
        if not isinstance(next_after, str) or not next_after or next_after == after:
            raise InventoryInconclusive("Unusable or repeated pagination cursor")
        after = next_after
    if not older_found:
        raise InventoryInconclusive(
            "No independently observed pre-cutoff media; cannot verify complete history"
        )
    return newer


if __name__ == "__main__":
    import os
    from publish_instagram import api_request

    token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
    if not token or os.environ.get("INSTAGRAM_PUBLISH_ENABLED") != "false":
        raise SystemExit("HISTORY_RECONCILIATION_NOT_AUTHORIZED")
    try:
        found = inventory(api_request, token)
    except (InventoryInconclusive, RuntimeError) as exc:
        print("INSTAGRAM_INVENTORY_UNCERTAIN", type(exc).__name__)
        raise SystemExit(1) from None
    if found:
        print("INSTAGRAM_HAS_POSTS_SINCE_DEC11_MANUAL_REVIEW_REQUIRED")
        for _, day, kind in found[:20]:
            print("Found media on", day, "type", kind)
        raise SystemExit(1)
    print("INSTAGRAM_NO_MEDIA_AFTER_DEC10_OBSERVED")
    print("Read-only inventory complete; no history record changed.")
