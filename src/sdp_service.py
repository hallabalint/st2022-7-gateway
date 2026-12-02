import ipaddress
from .config import BLUE_IF_IP


def increment_second_octet(ip_str: str) -> str:
    ip_obj = ipaddress.IPv4Address(ip_str)
    if not ip_obj.is_multicast:
        raise ValueError(f"A megadott cím ({ip_str}) nem érvényes multicast IP.")
    octets = list(ip_obj.packed)
    if octets[1] >= 255:
        raise ValueError("A 2. oktett már 255, nem növelhető tovább.")
    octets[1] += 1
    return f"{octets[0]}.{octets[1]}.{octets[2]}.{octets[3]}"


def validate_multicast_ip(ip_str: str) -> None:
    ip_obj = ipaddress.IPv4Address(ip_str)
    if not ip_obj.is_multicast:
        raise ValueError(f"A megadott cím ({ip_str}) nem érvényes multicast IP.")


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
            parts = line.split()
            if len(parts) >= 2:
                red_port = int(parts[1])

        if not in_media:
            session_lines.append(line)
        else:
            media_lines.append(line)

        if line.startswith("c=IN IP4 "):
            ip_part = line.split("c=IN IP4 ")[1].split("/")[0].strip()
            red_mcast_ip = ip_part

        if line.startswith("a=source-filter:"):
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
    clean_session = [
        l
        for l in parsed["session_lines"]
        if not l.startswith("c=") and not l.startswith("a=group:")
    ]
    clean_session.append("a=group:DUP primary secondary")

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
            parts = line.split()
            if len(parts) >= 6:
                parts[4] = blue_mcast_ip
                parts[5] = BLUE_IF_IP
                blue_block.append(" ".join(parts))
            else:
                blue_block.append(line)
        else:
            blue_block.append(line)

    return "\r\n".join(clean_session + red_block + blue_block) + "\r\n"