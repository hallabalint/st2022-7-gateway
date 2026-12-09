import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    runtime_backend: str = os.getenv("RUNTIME_BACKEND", "docker").lower()  # "docker" vagy "kubernetes"
    red_if_ip: str = os.getenv("RED_INTERFACE_IP", "10.31.0.1")
    blue_if_ip: str = os.getenv("BLUE_INTERFACE_IP", "10.32.0.1")
    mcast_ttl: str = os.getenv("MULTICAST_TTL", "16")
    k8s_namespace: str = os.getenv("K8S_NAMESPACE", "default")

    socat_image: str = "alpine/socat:latest"
    container_prefix: str = "st2022-7-blue-"
    managed_label: str = "st2022-7-api"


config = AppConfig()

RED_IF_IP = config.red_if_ip
BLUE_IF_IP = config.blue_if_ip
MCAST_TTL = config.mcast_ttl
SOCAT_IMAGE = config.socat_image
CONTAINER_PREFIX = config.container_prefix
MANAGED_LABEL = config.managed_label