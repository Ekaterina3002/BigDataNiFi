import json
import os
import ssl
import time
import subprocess
import urllib.request
import urllib.parse
import urllib.error
import uuid

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

BASE_URL = "https://localhost:8443/nifi-api"

FLOW_FILE = (
    ROOT / "nifi/flows/kafka_to_postgresql.json"
)

GROUP_NAME = "Kafka to PostgreSQL"

USERNAME = os.getenv("NIFI_USERNAME", "admin")
PASSWORD = os.getenv(
    "NIFI_PASSWORD",
    "BigDataNiFi2026"
)

DB_PASSWORD = os.getenv(
    "POSTGRES_PASSWORD",
    "postgres"
)

CLIENT_ID = str(uuid.uuid4())

SSL_CONTEXT = ssl._create_unverified_context()


def login():

    body = urllib.parse.urlencode({
        "username": USERNAME,
        "password": PASSWORD
    }).encode()

    req = urllib.request.Request(
        BASE_URL + "/access/token",
        data=body,
        headers={
            "Content-Type":
                "application/x-www-form-urlencoded"
        },
        method="POST"
    )

    with urllib.request.urlopen(
        req,
        context=SSL_CONTEXT,
        timeout=30
    ) as response:

        return response.read().decode().strip()


def request(path, token, method="GET", data=None):

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    body = (
        json.dumps(data).encode()
        if data is not None
        else None
    )

    req = urllib.request.Request(
        BASE_URL + path,
        headers=headers,
        data=body,
        method=method
    )

    try:

        with urllib.request.urlopen(
            req,
            context=SSL_CONTEXT,
            timeout=120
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

        print(error.read().decode())

        raise


def get_root(token):

    return request(
        "/flow/process-groups/root",
        token
    )["processGroupFlow"]


def import_group(root_id, token):

    print("Importing NiFi flow definition")

    output = subprocess.check_output(
        [
            "curl", "-kfSs",
            "-X", "POST",
            "-H",
            f"Authorization: Bearer {token}",
            "-F",
            f"file=@{FLOW_FILE};type=application/json",
            "-F",
            f"groupName={GROUP_NAME}",
            "-F",
            "positionX=400",
            "-F",
            "positionY=200",
            "-F",
            f"clientId={CLIENT_ID}",
            "-F",
            "disconnectedNodeAcknowledged=false",
            BASE_URL
            + f"/process-groups/{root_id}"
            + "/process-groups/upload"
        ],
        text=True
    )

    entity = json.loads(output)

    group_id = entity["component"]["id"]

    print("Imported group:", group_id)

    return group_id


def get_services(group_id, token):

    result = request(
        f"/flow/process-groups/{group_id}"
        "/controller-services",
        token
    )

    return result["controllerServices"]


def get_service(service_id, token):

    return request(
        f"/controller-services/{service_id}",
        token
    )


def configure_password(service_id, token):

    entity = get_service(service_id, token)

    component = entity["component"]

    if component["state"] == "ENABLED":

        print("DBCP already enabled")

        return

    descriptors = component["descriptors"]

    matches = [
        key
        for key, descriptor in descriptors.items()
        if descriptor.get("sensitive")
        and (
            "password" in key.lower()
            or "password" in
            descriptor.get(
                "displayName", ""
            ).lower()
        )
    ]

    assert len(matches) == 1, matches

    property_name = matches[0]

    request(
        f"/controller-services/{service_id}",
        token,
        "PUT",
        {
            "revision": entity["revision"],
            "component": {
                "id": service_id,
                "properties": {
                    property_name: DB_PASSWORD
                }
            }
        }
    )

    print("JDBC password configured")


def enable_service(service_id, token):

    entity = get_service(service_id, token)

    component = entity["component"]

    if component["state"] == "ENABLED":

        print(
            "Already enabled:",
            component["name"]
        )

        return

    request(
        f"/controller-services/{service_id}/run-status",
        token,
        "PUT",
        {
            "revision": entity["revision"],
            "state": "ENABLED",
            "disconnectedNodeAcknowledged": False
        }
    )

    for attempt in range(60):

        entity = get_service(service_id, token)

        if entity["component"]["state"] == "ENABLED":

            print(
                "Enabled:",
                component["name"]
            )

            return

        time.sleep(2)

    raise RuntimeError(
        "Service not enabled: "
        + component["name"]
    )


def start_processors(group_id, token):

    request(
        f"/flow/process-groups/{group_id}",
        token,
        "PUT",
        {
            "id": group_id,
            "state": "RUNNING",
            "disconnectedNodeAcknowledged": False
        }
    )

    for attempt in range(60):

        flow = request(
            f"/flow/process-groups/{group_id}",
            token
        )["processGroupFlow"]["flow"]

        processors = flow["processors"]

        states = {
            item["component"]["name"]:
                item["component"]["state"]
            for item in processors
        }

        if len(states) == 3 and all(
            state == "RUNNING"
            for state in states.values()
        ):

            for name, state in states.items():
                print(name, state)

            return

        time.sleep(2)

    raise RuntimeError(
        f"Processors not running: {states}"
    )


def main():

    print("=== NIFI FLOW RESTORATION ===")

    token = login()

    root = get_root(token)

    matches = [
        item["component"]
        for item in root["flow"]["processGroups"]
        if item["component"]["name"] == GROUP_NAME
    ]

    assert len(matches) <= 1

    if matches:

        group_id = matches[0]["id"]

        print(
            "Existing flow found:",
            group_id
        )

    else:

        group_id = import_group(
            root["id"],
            token
        )

    services = get_services(group_id, token)

    services = {
        item["component"]["name"]:
            item["component"]["id"]
        for item in services
    }

    assert set(services) == {
        "DBCPConnectionPool",
        "JsonTreeReader",
        "Kafka3ConnectionService"
    }, services

    configure_password(
        services["DBCPConnectionPool"],
        token
    )

    for name in [
        "Kafka3ConnectionService",
        "DBCPConnectionPool",
        "JsonTreeReader"
    ]:

        enable_service(
            services[name],
            token
        )

    start_processors(group_id, token)

    print("=== NIFI FLOW READY ===")


if __name__ == "__main__":
    main()
