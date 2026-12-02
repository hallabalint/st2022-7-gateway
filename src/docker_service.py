import docker
from docker.errors import NotFound, APIError
from .config import (
    RED_IF_IP,
    BLUE_IF_IP,
    MCAST_TTL,
    SOCAT_IMAGE,
    CONTAINER_PREFIX,
    MANAGED_LABEL,
)

docker_client = docker.from_env()


def start_cloner_container(
    stream_id: str,
    red_ip: str,
    red_port: int,
    blue_ip: str,
    blue_port: int,
) -> str:
    container_name = f"{CONTAINER_PREFIX}{stream_id}"

    socat_cmd = [
        "-u",
        f"UDP4-RECVFROM:{red_port},bind={red_ip},ip-add-membership={red_ip}:{RED_IF_IP},reuseaddr,fork",
        f"UDP4-DATAGRAM:{blue_ip}:{blue_port},ip-multicast-if={BLUE_IF_IP},ip-multicast-ttl={MCAST_TTL}",
    ]

    try:
        try:
            old = docker_client.containers.get(container_name)
            old.remove(force=True)
        except NotFound:
            pass

        container = docker_client.containers.run(
            image=SOCAT_IMAGE,
            name=container_name,
            command=socat_cmd,
            network_mode="host",
            detach=True,
            restart_policy={"Name": "unless-stopped"},
            labels={
                "managed_by": MANAGED_LABEL,
                "red_ip": f"{red_ip}:{red_port}",
                "blue_ip": f"{blue_ip}:{blue_port}",
            },
        )
        return container.name
    except APIError as e:
        raise RuntimeError(f"Docker hiba: {e.explanation}")


def list_cloner_containers() -> list[dict]:
    containers = docker_client.containers.list(
        all=True, filters={"label": f"managed_by={MANAGED_LABEL}"}
    )
    return [
        {
            "stream_id": c.name.replace(CONTAINER_PREFIX, ""),
            "container_name": c.name,
            "status": c.status,
            "red_ip": c.labels.get("red_ip"),
            "blue_ip": c.labels.get("blue_ip"),
        }
        for c in containers
    ]


def stop_and_remove_container(stream_id: str) -> str:
    container_name = f"{CONTAINER_PREFIX}{stream_id}"
    try:
        container = docker_client.containers.get(container_name)
        container.remove(force=True)
        return container_name
    except NotFound:
        raise KeyError("A stream konténer nem található.")