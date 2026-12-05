from abc import ABC, abstractmethod
from .config import AppConfig


class ContainerRuntime(ABC):
    def __init__(self, cfg: AppConfig):
        self.cfg = cfg

    def build_socat_args(
        self, red_ip: str, red_port: int, blue_ip: str, blue_port: int
    ) -> list[str]:
        return [
            "-u",
            f"UDP4-RECVFROM:{red_port},bind={red_ip},ip-add-membership={red_ip}:{self.cfg.red_if_ip},reuseaddr,fork",
            f"UDP4-DATAGRAM:{blue_ip}:{blue_port},ip-multicast-if={self.cfg.blue_if_ip},ip-multicast-ttl={self.cfg.mcast_ttl}",
        ]

    def get_resource_name(self, stream_id: str) -> str:
        return f"{self.cfg.container_prefix}{stream_id}"

    @abstractmethod
    def prepare_environment(self) -> None:
        """Induláskor lefutó előkészítés (pl. image előtöltés)."""

    @abstractmethod
    def start_cloner(
        self,
        stream_id: str,
        red_ip: str,
        red_port: int,
        blue_ip: str,
        blue_port: int,
    ) -> str:
        """Elindítja a klónozó konténert vagy Podot, és visszaadja a nevét."""

    @abstractmethod
    def list_cloners(self) -> list[dict]:
        """Listázza az aktív klónozó példányokat."""

    @abstractmethod
    def stop_cloner(self, stream_id: str) -> str:
        """Leállítja és törli az adott streamhez tartozó konténert vagy Podot."""
        