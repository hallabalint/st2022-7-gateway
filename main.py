import os
import re
import uuid
import ipaddress
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import docker
from docker.errors import NotFound, APIError

app = FastAPI(title="ST 2022-7 Redundancy Gateway API", version="1.0.0")
docker_client = docker.from_env()

RED_IF_IP = os.getenv("RED_INTERFACE_IP", "192.168.10.50")
BLUE_IF_IP = os.getenv("BLUE_INTERFACE_IP", "192.168.20.50")
MCAST_TTL = os.getenv("MULTICAST_TTL", "16")


class StreamRequest(BaseModel):
    red_sdp: str = Field(..., description="A forrás eszköz eredeti Red SDP tartalma")
    blue_multicast_ip: Optional[str] = Field(
        None,
        description="Opcionális egyedi Blue multicast IP. Ha üres, a Red IP 2. oktettje + 1 lesz.",
    )
    blue_port: Optional[int] = Field(
        None,
        description="Opcionális egyedi Blue UDP port. Ha üres, megegyezik a Red porttal.",
    )
    stream_name: Optional[str] = Field(
        None, description="Opcionális egyedi azonosító a konténer nevéhez"
    )


def increment_second_octet(ip_str: str) -> str:
    ip_obj = ipaddress.IPv4Address(ip_str)
    if not ip_obj.is_multicast:
        raise ValueError(f"A megadott cím ({ip_str}) nem érvényes multicast IP.")
    octets = list(ip_obj.packed)
    if octets[1] >= 255:
        raise ValueError("A 2. oktett már 255, nem növelhető tovább.")
    octets[1] += 1
    return f"{octets[0]}.{octets[1]}.{octets[2]}.{octets[3]}"


def parse_red_sdp(sdp_text: str) -> dict:
    lines = [line.strip() for line in sdp_text.strip().splitlines() if line.strip()]
    session_lines = []
    media_lines = []
    in_media = False

    red_mcast_ip = None
    red_port = None
    red_source_ip = None

    for line in lines:
        if line.startswith("m="):
            in_media = True
            # Pl.: m=audio 5004 RTP/AVP 96
            parts = line.split()
            if len(parts) >= 2:
                red_port = int(parts[1])

        if not in_media:
            session_lines.append(line)
        else:
            media_lines.append(line)

        if line.startswith("c=IN IP4 "):
            # Pl.: c=IN IP4 239.1.1.10/32
            ip_part = line.split("c=IN IP4 ")[1].split("/")[0].strip()
            red_mcast_ip = ip_part

        if line.startswith("a=source-filter:"):
            # Pl.: a=source-filter: incl IN IP4 239.1.1.10 192.168.10.100
            parts = line.split()
            if len(parts) >= 6:
                red_source_ip = parts[5]

    if not red_mcast_ip or not red_port:
        raise ValueError("Nem található érvényes multicast IP (c=) vagy port (m=) az SDP-ben.")

    return {
        "session_lines": session_lines,
        "media_lines": media_lines,
        "red_mcast_ip": red_mcast_ip,
        "red_port": red_port,
        "red_source_ip": red_source_ip,
    }


def build_2022_7_sdp(parsed: dict, blue_mcast_ip: str, blue_port: int) -> str:
    # Session-szintű sorok megtartása, a globális c= és group:DUP eltávolítása
    clean_session = [
        l
        for l in parsed["session_lines"]
        if not l.startswith("c=") and not l.startswith("a=group:")
    ]
    clean_session.append("a=group:DUP primary secondary")

    # Red médiablokk összeállítása
    red_block = []
    has_red_c = False
    for line in parsed["media_lines"]:
        if line.startswith("a=mid:"):
            continue
        if line.startswith("c=IN IP4 "):
            has_red_c = True
        red_block.append(line)

    if not has_red_c:
        red_block.insert(1, f"c=IN IP4 {parsed['red_mcast_ip']}/32")
    red_block.append("a=mid:primary")

    # Blue médiablokk összeállítása (Red másolata módosított címekkel)
    blue_block = []
    for line in red_block:
        if line == "a=mid:primary":
            blue_block.append("a=mid:secondary")
        elif line.startswith("m="):
            parts = line.split()
            parts[1] = str(blue_port)
            blue_block.append(" ".join(parts))
        elif line.startswith("c=IN IP4 "):
            blue_block.append(f"c=IN IP4 {blue_mcast_ip}/32")
        elif line.startswith("a=source-filter:"):
            # Formátum: a=source-filter: incl IN IP4 <dest_ip> <src_ip>
            parts = line.split()
            if len(parts) >= 6:
                parts[4] = blue_mcast_ip
                parts[5] = BLUE_IF_IP  # A Blue ág forrása a konténer Blue IP-je
                blue_block.append(" ".join(parts))
            else:
                blue_block.append(line)
        else:
            blue_block.append(line)

    full_sdp = "\r\n".join(clean_session + red_block + blue_block) + "\r\n"
    return full_sdp


@app.post("/streams")
def create_redundant_stream(req: StreamRequest):
    try:
        parsed = parse_red_sdp(req.red_sdp)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    red_ip = parsed["red_mcast_ip"]
    red_port = parsed["red_port"]

    try:
        blue_ip = (
            req.blue_multicast_ip
            if req.blue_multicast_ip
            else increment_second_octet(red_ip)
        )
        # Ellenőrizzük a kézzel megadott IP érvényességét is
        ipaddress.IPv4Address(blue_ip)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Hibás Blue IP cím: {e}")

    blue_port = req.blue_port if req.blue_port else red_port
    safe_name = (
        re.sub(r"[^a-zA-Z0-9_-]", "", req.stream_name)
        if req.stream_name
        else uuid.uuid4().hex[:8]
    )
    container_name = f"st2022-7-blue-{safe_name}"

    socat_cmd = [
        "-u",
        f"UDP4-RECVFROM:{red_port},bind={red_ip},ip-add-membership={red_ip}:{RED_IF_IP},reuseaddr,fork",
        f"UDP4-DATAGRAM:{blue_ip}:{blue_port},ip-multicast-if={BLUE_IF_IP},ip-multicast-ttl={MCAST_TTL}",
    ]

    try:
        # Ha már létezik ilyen nevű konténer, töröljük újraindítás előtt
        try:
            old = docker_client.containers.get(container_name)
            old.remove(force=True)
        except NotFound:
            pass

        container = docker_client.containers.run(
            image="alpine/socat:latest",
            name=container_name,
            command=socat_cmd,
            network_mode="host",
            detach=True,
            restart_policy={"Name": "unless-stopped"},
            labels={"managed_by": "st2022-7-api", "red_ip": red_ip, "blue_ip": blue_ip},
        )
    except APIError as e:
        raise HTTPException(status_code=500, detail=f"Docker hiba: {e.explanation}")

    receiver_sdp = build_2022_7_sdp(parsed, blue_ip, blue_port)

    return {
        "stream_id": safe_name,
        "container_name": container.name,
        "red": {"multicast_ip": red_ip, "port": red_port, "interface_ip": RED_IF_IP},
        "blue": {"multicast_ip": blue_ip, "port": blue_port, "interface_ip": BLUE_IF_IP},
        "receiver_sdp": receiver_sdp,
    }


@app.get("/streams")
def list_streams():
    containers = docker_client.containers.list(
        all=True, filters={"label": "managed_by=st2022-7-api"}
    )
    return [
        {
            "container_name": c.name,
            "status": c.status,
            "red_ip": c.labels.get("red_ip"),
            "blue_ip": c.labels.get("blue_ip"),
        }
        for c in containers
    ]


@app.delete("/streams/{stream_id}")
def delete_stream(stream_id: str):
    container_name = f"st2022-7-blue-{stream_id}"
    try:
        container = docker_client.containers.get(container_name)
        container.remove(force=True)
        return {"deleted": container_name}
    except NotFound:
        raise HTTPException(status_code=404, detail="A stream konténer nem található.")