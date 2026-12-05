import re
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .config import AppConfig, config
from .schemas import StreamRequest
from .sdp_service import SDPProcessor
from .runtime_base import ContainerRuntime
from .docker_runtime import DockerRuntime
from .k8s_runtime import KubernetesRuntime
from .gui import WebGUIRenderer


class GatewayOrchestrator:
    def __init__(self, cfg: AppConfig):
        self.cfg = cfg
        self.sdp_processor = SDPProcessor(blue_interface_ip=cfg.blue_if_ip)
        self.runtime: ContainerRuntime = self._create_runtime(cfg)
        self.gui_renderer = WebGUIRenderer(cfg)

    @staticmethod
    def _create_runtime(cfg: AppConfig) -> ContainerRuntime:
        if cfg.runtime_backend == "kubernetes":
            return KubernetesRuntime(cfg)
        if cfg.runtime_backend == "docker":
            return DockerRuntime(cfg)
        raise ValueError(f"Ismeretlen RUNTIME_BACKEND: {cfg.runtime_backend}")

    def create_stream(self, req: StreamRequest) -> dict:
        try:
            parsed = self.sdp_processor.parse(req.red_sdp)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        red_ip = parsed.red_mcast_ip
        red_port = parsed.red_port

        try:
            if req.blue_multicast_ip:
                self.sdp_processor.validate_multicast_ip(req.blue_multicast_ip)
                blue_ip = req.blue_multicast_ip
            else:
                blue_ip = self.sdp_processor.increment_second_octet(red_ip)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Hibás Blue IP cím: {e}")

        blue_port = req.blue_port if req.blue_port else red_port
        safe_name = (
            re.sub(r"[^a-zA-Z0-9-]", "-", req.stream_name).strip("-")
            if req.stream_name
            else uuid.uuid4().hex[:8]
        )

        try:
            resource_name = self.runtime.start_cloner(
                stream_id=safe_name,
                red_ip=red_ip,
                red_port=red_port,
                blue_ip=blue_ip,
                blue_port=blue_port,
            )
        except RuntimeError as e:
            raise HTTPException(status_code=500, detail=str(e))

        receiver_sdp = self.sdp_processor.build_2022_7(parsed, blue_ip, blue_port)

        return {
            "stream_id": safe_name,
            "runtime_backend": self.cfg.runtime_backend,
            "container_name": resource_name,
            "red": {
                "multicast_ip": red_ip,
                "port": red_port,
                "interface_ip": self.cfg.red_if_ip,
            },
            "blue": {
                "multicast_ip": blue_ip,
                "port": blue_port,
                "interface_ip": self.cfg.blue_if_ip,
            },
            "receiver_sdp": receiver_sdp,
        }


orchestrator = GatewayOrchestrator(config)


@asynccontextmanager
async def lifespan(app: FastAPI):
    orchestrator.runtime.prepare_environment()
    yield


app = FastAPI(
    title="ST 2022-7 Redundancy Gateway",
    version="2.0.0",
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse)
def web_gui():
    return orchestrator.gui_renderer.render()


@app.post("/streams")
def create_redundant_stream(req: StreamRequest):
    return orchestrator.create_stream(req)


@app.get("/streams")
def list_streams():
    return orchestrator.runtime.list_cloners()


@app.delete("/streams/{stream_id}")
def delete_stream(stream_id: str):
    try:
        deleted_name = orchestrator.runtime.stop_cloner(stream_id)
        return {"deleted": deleted_name}
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))