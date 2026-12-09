import ipaddress
from dataclasses import dataclass
from typing import Optional


@dataclass
class ParsedSDP:
    session_lines: list[str]
    media_lines: list[str]
    red_mcast_ip: str
    red_port: int
    red_source_ip: Optional[str] = None


class SDPProcessor:
    def __init__(self, blue_interface_ip: str):
        self.blue_interface_ip = blue_interface_ip

    @staticmethod
    def increment_second_octet(ip_str: str) -> str:
        ip_obj = ipaddress.IPv4Address(ip_str)
        if not ip_obj.is_multicast:
            raise ValueError(f"A megadott cím ({ip_str}) nem érvényes multicast IP.")
        octets = list(ip_obj.packed)
        if octets[1] >= 255:
            raise ValueError("A 2. oktett már 255, nem növelhető tovább.")
        octets[1] += 1
        return f"{octets[0]}.{octets[1]}.{octets[2]}.{octets[3]}"

    @staticmethod
    def validate_multicast_ip(ip_str: str) -> None:
        ip_obj = ipaddress.IPv4Address(ip_str)
        if not ip_obj.is_multicast:
            raise ValueError(f"A megadott cím ({ip_str}) nem érvényes multicast IP.")

    def parse(self, sdp_text: str) -> ParsedSDP:
        lines = [line.strip() for line in sdp_text.strip().splitlines() if line.strip()]
        session_lines: list[str] = []
        media_lines: list[str] = []
        in_media = False

        red_mcast_ip: Optional[str] = None
        red_port: Optional[int] = None
        red_source_ip: Optional[str] = None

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
                red_mcast_ip = line.split("c=IN IP4 ")[1].split("/")[0].strip()

            if line.startswith("a=source-filter:"):
                parts = line.split()
                if len(parts) >= 6:
                    red_source_ip = parts[5]

        if not red_mcast_ip or not red_port:
            raise ValueError("Nem található érvényes multicast IP (c=) vagy port (m=) az SDP-ben.")

        return ParsedSDP(
            session_lines=session_lines,
            media_lines=media_lines,
            red_mcast_ip=red_mcast_ip,
            red_port=red_port,
            red_source_ip=red_source_ip,
        )

    def build_2022_7(self, parsed: ParsedSDP, blue_mcast_ip: str, blue_port: int) -> str:
        clean_session = [
            line
            for line in parsed.session_lines
            if not line.startswith("c=") and not line.startswith("a=group:")
        ]
        clean_session.append("a=group:DUP primary secondary")

        red_block: list[str] = []
        has_red_c = False
        for line in parsed.media_lines:
            if line.startswith("a=mid:"):
                continue
            if line.startswith("c=IN IP4 "):
                has_red_c = True
            red_block.append(line)

        if not has_red_c:
            red_block.insert(1, f"c=IN IP4 {parsed.red_mcast_ip}/32")
        red_block.append("a=mid:primary")

        blue_block: list[str] = []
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
                    parts[5] = self.blue_interface_ip
                    blue_block.append(" ".join(parts))
                else:
                    blue_block.append(line)
            else:
                blue_block.append(line)

        return "\r\n".join(clean_session + red_block + blue_block) + "\r\n"