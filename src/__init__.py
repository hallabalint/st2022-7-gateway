import os

RED_IF_IP = os.getenv("RED_INTERFACE_IP", "192.168.10.50")
BLUE_IF_IP = os.getenv("BLUE_INTERFACE_IP", "192.168.20.50")
MCAST_TTL = os.getenv("MULTICAST_TTL", "16")

SOCAT_IMAGE = "alpine/socat:latest"
CONTAINER_PREFIX = "st2022-7-blue-"
MANAGED_LABEL = "st2022-7-api"