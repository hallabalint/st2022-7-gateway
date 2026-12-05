from typing import Optional
from pydantic import BaseModel, Field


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
        None, description="Opcionális egyedi azonosító a konténer/Pod nevéhez"
    )