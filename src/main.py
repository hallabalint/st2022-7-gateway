import re
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .config import RED_IF_IP, BLUE_IF_IP
from .schemas import StreamRequest
from .sdp_service import (
    parse_red_sdp,
    increment_second_octet,
    validate_multicast_ip,
    build_2022_7_sdp,
)
from .docker_service import (
    start_cloner_container,
    list_cloner_containers,
    stop_and_remove_container,
)
from .gui import render_web_gui

app = FastAPI(title="ST 2022-7 Redundancy Gateway", version="1.2.0")


@app.get("/", response_class=HTMLResponse)
def web_gui():
    return render_web_gui()


@app.post("/streams")
def create_redundant_stream(req: StreamRequest):
    try:
        parsed = parse_red_sdp(req.red_sdp)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    red_ip = parsed["red_mcast_ip"]
    red_port = parsed["red_port"]

    try:
        if req.blue_multicast_ip:
            validate_multicast_ip(req.blue_multicast_ip)
            blue_ip = req.blue_multicast_ip
        else:
            blue_ip = increment_second_octet(red_ip)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Hibás Blue IP cím: {e}")

    blue_port = req.blue_port if req.blue_port else red_port
    safe_name = (
        re.sub(r"[^a-zA-Z0-9_-]", "", req.stream_name)
        if req.stream_name
        else uuid.uuid4().hex[:8]
    )

    try:
        container_name = start_cloner_container(
            stream_id=safe_name,
            red_ip=red_ip,
            red_port=red_port,
            blue_ip=blue_ip,
            blue_port=blue_port,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    receiver_sdp = build_2022_7_sdp(parsed, blue_ip, blue_port)

    return {
        "stream_id": safe_name,
        "container_name": container_name,
        "red": {"multicast_ip": red_ip, "port": red_port, "interface_ip": RED_IF_IP},
        "blue": {"multicast_ip": blue_ip, "port": blue_port, "interface_ip": BLUE_IF_IP},
        "receiver_sdp": receiver_sdp,
    }


@app.get("/streams")
def list_streams():
    return list_cloner_containers()


@app.delete("/streams/{stream_id}")
def delete_stream(stream_id: str):
    try:
        deleted_name = stop_and_remove_container(stream_id)
        return {"deleted": deleted_name}
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))