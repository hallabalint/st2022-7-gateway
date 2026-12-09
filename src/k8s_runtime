from kubernetes import client, config as k8s_config
from kubernetes.client.rest import ApiException
from .config import AppConfig
from .runtime_base import ContainerRuntime


class KubernetesRuntime(ContainerRuntime):
    def __init__(self, cfg: AppConfig):
        super().__init__(cfg)
        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()

        self.core_api = client.CoreV1Api()
        self.namespace = cfg.k8s_namespace

    def prepare_environment(self) -> None:
        # Kubernetesben a kubelet automatikusan lehúzza az image-et a node-on
        pass

    def start_cloner(
        self,
        stream_id: str,
        red_ip: str,
        red_port: int,
        blue_ip: str,
        blue_port: int,
    ) -> str:
        # Kubernetes DNS-1123 névkonvenció miatt kisbetűsítés
        pod_name = self.get_resource_name(stream_id).lower()
        socat_args = self.build_socat_args(red_ip, red_port, blue_ip, blue_port)

        # Ha már létezik azonos nevű Pod, töröljük újralétrehozás előtt
        try:
            self.core_api.delete_namespaced_pod(
                name=pod_name, namespace=self.namespace, grace_period_seconds=0
            )
        except ApiException as e:
            if e.status != 404:
                raise RuntimeError(f"Kubernetes Pod törlési hiba: {e.reason}")

        pod_manifest = client.V1Pod(
            metadata=client.V1ObjectMeta(
                name=pod_name,
                labels={
                    "managed_by": self.cfg.managed_label,
                    "stream_id": stream_id,
                },
                annotations={
                    "red_ip": f"{red_ip}:{red_port}",
                    "blue_ip": f"{blue_ip}:{blue_port}",
                },
            ),
            spec=client.V1PodSpec(
                host_network=True,
                restart_policy="Always",
                containers=[
                    client.V1Container(
                        name="socat-cloner",
                        image=self.cfg.socat_image,
                        args=socat_args,
                        resources=client.V1ResourceRequirements(
                            requests={"cpu": "50m", "memory": "32Mi"},
                            limits={"cpu": "200m", "memory": "64Mi"},
                        ),
                    )
                ],
            ),
        )

        try:
            created = self.core_api.create_namespaced_pod(
                namespace=self.namespace, body=pod_manifest
            )
            return created.metadata.name
        except ApiException as e:
            raise RuntimeError(f"Kubernetes Pod létrehozási hiba: {e.reason}")

    def list_cloners(self) -> list[dict]:
        pods = self.core_api.list_namespaced_pod(
            namespace=self.namespace,
            label_selector=f"managed_by={self.cfg.managed_label}",
        )
        results = []
        for p in pods.items:
            annotations = p.metadata.annotations or {}
            labels = p.metadata.labels or {}
            node_name = p.spec.node_name or "pending"
            phase = (p.status.phase or "Unknown").lower()

            results.append(
                {
                    "stream_id": labels.get(
                        "stream_id", p.metadata.name.replace(self.cfg.container_prefix, "")
                    ),
                    "container_name": f"{p.metadata.name} ({node_name})",
                    "status": phase,
                    "red_ip": annotations.get("red_ip"),
                    "blue_ip": annotations.get("blue_ip"),
                    "backend": "kubernetes",
                }
            )
        return results

    def stop_cloner(self, stream_id: str) -> str:
        pod_name = self.get_resource_name(stream_id).lower()
        try:
            self.core_api.delete_namespaced_pod(
                name=pod_name, namespace=self.namespace, grace_period_seconds=0
            )
            return pod_name
        except ApiException as e:
            if e.status == 404:
                raise KeyError(f"A Kubernetes Pod nem található: {pod_name}")
            raise RuntimeError(f"Kubernetes hiba: {e.reason}")