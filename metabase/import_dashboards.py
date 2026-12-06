import json
import urllib.request
import urllib.error
import getpass

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://localhost:3000"
INPUT = ROOT / "metabase/dashboards.json"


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

    try:

        with urllib.request.urlopen(
            req, timeout=120
        ) as response:

            content = response.read()

            return (
                json.loads(content)
                if content
                else None
            )

    except urllib.error.HTTPError as error:

        print(
            "API ERROR:",
            method,
            path,
            error.code
        )

        print(error.read().decode("utf-8"))

        raise


def main():

    print("=== METABASE DASHBOARD IMPORT ===")

    config = json.loads(
        INPUT.read_text(encoding="utf-8")
    )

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

    databases = request(
        "/api/database",
        token=session
    )

    matches = [
        item for item in databases["data"]
        if item["name"] == "BigDataNiFi"
    ]

    assert len(matches) == 1, (
        "Connect the BigDataNiFi database first"
    )

    database_id = matches[0]["id"]

    collection_name = input(
        "Collection name "
        "[original name]: "
    ).strip() or config["collection"]

    collections = request(
        "/api/collection",
        token=session
    )

    if any(
        item.get("name") == collection_name
        and not item.get("archived")
        for item in collections
    ):

        print(
            "Collection already exists. "
            "Import cancelled to avoid duplicates."
        )

        return

    collection = request(
        "/api/collection",
        "POST",
        {
            "name": collection_name,
            "description":
                "BigDataNiFi analytical dashboards"
        },
        session
    )

    collection_id = collection["id"]

    total_cards = 0

    for source in config["dashboards"]:

        dashboard = request(
            "/api/dashboard",
            "POST",
            {
                "name": source["name"],
                "description": source.get("description"),
                "collection_id": collection_id
            },
            session
        )

        dashboard_id = dashboard["id"]

        dashcards = []

        for index, item in enumerate(
            source["cards"], start=1
        ):

            card = request(
                "/api/card",
                "POST",
                {
                    "name": item["name"],
                    "description": item.get("description"),
                    "display": item["display"],
                    "collection_id": collection_id,
                    "type": "question",
                    "dataset_query": {
                        "database": database_id,
                        "type": "native",
                        "native": {
                            "query": item["sql"],
                            "template-tags": {}
                        }
                    },
                    "visualization_settings": item.get(
                        "visualization_settings", {}
                    )
                },
                session
            )

            dashcards.append({
                "id": -index,
                "card_id": card["id"],
                "row": item["row"],
                "col": item["col"],
                "size_x": item["size_x"],
                "size_y": item["size_y"],
                "parameter_mappings": [],
                "series": [],
                "visualization_settings": item.get(
                    "dashboard_visualization_settings", {}
                )
            })

        request(
            f"/api/dashboard/{dashboard_id}",
            "PUT",
            {
                "dashcards": dashcards
            },
            session
        )

        restored = request(
            f"/api/dashboard/{dashboard_id}",
            token=session
        )

        actual_cards = [
            item for item in restored["dashcards"]
            if item.get("card_id") is not None
        ]

        assert len(actual_cards) == len(
            source["cards"]
        )

        for item in actual_cards:

            result = request(
                f"/api/card/{item['card_id']}/query",
                "POST",
                {},
                session
            )

            assert result.get("status") == "completed", (
                item["card_id"],
                result.get("error")
            )

        total_cards += len(actual_cards)

        print(
            f"PASS: {source['name']} "
            f"({len(actual_cards)} cards)"
        )

    assert total_cards == 21

    print("\nDashboards:", len(config["dashboards"]))
    print("Cards:", total_cards)
    print("=== IMPORT COMPLETED ===")


if __name__ == "__main__":
    main()
