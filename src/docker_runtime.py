import docker
from docker.errors import NotFound, APIError, ImageNotFound
from .config import AppConfig
from .runtime_base import ContainerRuntime


class DockerRuntime(ContainerRuntime):
    def __init__(self, cfg: AppConfig):
        super().__init__(cfg)
        self.client = docker.from_env()

    def prepare_environment(self) -> None:
        try:
            self.client.images.get(self.cfg.socat_image)
        except ImageNotFound:
            print(f"[DockerRuntime] {self.cfg.socat_image} letöltése...")
            self.client.images.pull(self.cfg.socat_image)

    def start_cloner(
        self,
        stream_id: str,
        red_ip: str,
        red_port: int,
        blue_ip: str,
        blue_port: int,
    ) -> str:
        container_name = self.get_resource_name(stream_id)
        socat_cmd = self.build_socat_args(red_ip, red_port, blue_ip, blue_port)

        try:
            try:
                old = self.client.containers.get(container_name)
                old.remove(force=True)
            except NotFound:
                pass

            container = self.client.containers.run(
                image=self.cfg.socat_image,
                name=container_name,
                command=socat_cmd,
                network_mode="host",
                detach=True,
                restart_policy={"Name": "unless-stopped"},
                labels={
                    "managed_by": self.cfg.managed_label,
                    "red_ip": f"{red_ip}:{red_port}",
                    "blue_ip": f"{blue_ip}:{blue_port}",
                },
            )
            return container.name
        except APIError as e:
            raise RuntimeError(f"Docker API hiba: {e.explanation}")

    def list_cloners(self) -> list[dict]:
        containers = self.client.containers.list(
            all=True, filters={"label": f"managed_by={self.cfg.managed_label}"}
        )
        return [
            {
                "stream_id": c.name.replace(self.cfg.container_prefix, ""),
                "container_name": c.name,
                "status": c.status,
                "red_ip": c.labels.get("red_ip"),
                "blue_ip": c.labels.get("blue_ip"),
                "backend": "docker",
            }
            for c in containers
        ]

    def stop_cloner(self, stream_id: str) -> str:
        container_name = self.get_resource_name(stream_id)
        try:
            container = self.client.containers.get(container_name)
            container.remove(force=True)
            return container_name
        except NotFound:
            raise KeyError(f"A Docker konténer nem található: {container_name}")