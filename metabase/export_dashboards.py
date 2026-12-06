import json
import urllib.request
import getpass

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://localhost:3000"

COLLECTION_NAME = "Лабораторная работа № 5 — BigDataNiFi"

OUTPUT = ROOT / "metabase/dashboards.json"


def request(path, method="GET", data=None, token=None):

    headers = {
        "Content-Type": "application/json"
    }

    if token:
        headers["X-Metabase-Session"] = token

    body = (
        json.dumps(data).encode("utf-8")
        if data is not None
        else None
    )

    req = urllib.request.Request(
        BASE_URL + path,
        data=body,
        headers=headers,
        method=method
    )

    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def main():

    print("=== METABASE DASHBOARD EXPORT ===")

    email = input("Metabase email: ")
    password = getpass.getpass("Metabase password: ")

    session = request(
        "/api/session",
        "POST",
        {
            "username": email,
            "password": password
        }
    )["id"]

    collections = request(
        "/api/collection",
        token=session
    )

    matches = [
        item for item in collections
        if item.get("name") == COLLECTION_NAME
        and not item.get("archived")
    ]

    assert len(matches) == 1, (
        "Collection not found or duplicated"
    )

    collection = matches[0]
    collection_id = collection["id"]

    items = request(
        f"/api/collection/{collection_id}/items",
        token=session
    )

    dashboards = [
        item for item in items["data"]
        if item.get("model") == "dashboard"
        and not item.get("archived")
    ]

    assert len(dashboards) == 6

    result = {
        "collection": COLLECTION_NAME,
        "dashboards": []
    }

    total_cards = 0

    for item in dashboards:

        dashboard = request(
            f"/api/dashboard/{item['id']}",
            token=session
        )

        exported = {
            "name": dashboard["name"],
            "description": dashboard.get("description"),
            "cards": []
        }

        for dashcard in dashboard.get("dashcards", []):

            card_id = dashcard.get("card_id")

            if card_id is None:
                continue

            card = request(
                f"/api/card/{card_id}",
                token=session
            )

            dataset = card["dataset_query"]

            assert dataset["type"] == "native"

            exported["cards"].append({
                "name": card["name"],
                "description": card.get("description"),
                "sql": dataset["native"]["query"],
                "display": card["display"],
                "visualization_settings": card.get(
                    "visualization_settings", {}
                ),
                "dashboard_visualization_settings":
                    dashcard.get("visualization_settings", {}),
                "row": dashcard.get("row", 0),
                "col": dashcard.get("col", 0),
                "size_x": dashcard.get("size_x", 12),
                "size_y": dashcard.get("size_y", 6)
            })

        count = len(exported["cards"])
        total_cards += count

        result["dashboards"].append(exported)

        print(
            f"Exported: {dashboard['name']} "
            f"({count} cards)"
        )

    assert total_cards == 21, total_cards

    result["dashboards"].sort(
        key=lambda item: item["name"]
    )

    OUTPUT.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("\nDashboards:", len(result["dashboards"]))
    print("Cards:", total_cards)
    print("Output:", OUTPUT)
    print("=== EXPORT COMPLETED ===")


if __name__ == "__main__":
    main()
