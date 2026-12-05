import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    runtime_backend: str = os.getenv("RUNTIME_BACKEND", "docker").lower()  # "docker" vagy "kubernetes"
    red_if_ip: str = os.getenv("RED_INTERFACE_IP", "192.168.10.50")
    blue_if_ip: str = os.getenv("BLUE_INTERFACE_IP", "192.168.20.50")
    mcast_ttl: str = os.getenv("MULTICAST_TTL", "16")
    k8s_namespace: str = os.getenv("K8S_NAMESPACE", "default")

    socat_image: str = "alpine/socat:latest"
    container_prefix: str = "st2022-7-blue-"
    managed_label: str = "st2022-7-api"


config = AppConfig()