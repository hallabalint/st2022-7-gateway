# ST 2022-7 Redundancy Gateway

A prototype gateway for managing redundant **SMPTE ST 2022-7** multicast streams. It receives a source (Red) SDP, starts a `socat` cloner to forward the Red multicast stream to a Blue multicast address, and generates a receiver SDP that describes both paths as a `DUP` group.

The service provides a web interface and a FastAPI REST API. Its runtime layer is designed to manage cloner instances through either Docker or Kubernetes.

## Thesis context

The thesis investigates a practical ST 2022-7 redundancy gateway, including stream setup, SDP generation, and management of the Red and Blue paths.

## Current branch note

`src/main.py` imports `src.k8s_runtime`, but the runtime file in this branch is named `src/k8s_runtime` without a `.py` extension. Python's standard module importer will not load it under that import name. Rename the file to `src/k8s_runtime.py` before starting the application.

## Requirements

- Docker Engine and Docker Compose v2 for the Docker backend
- A Kubernetes cluster and `kubectl` for the Kubernetes backend
- Red and Blue host/node interfaces configured for multicast traffic
- Access to pull `alpine/socat`

Both backends use host networking for the cloner. The Red and Blue interface IP settings must match interfaces on the Docker host or Kubernetes node where the cloner runs. Validate multicast routing and host-network behavior in the target environment.

## Docker Compose setup

1. Configure `RED_INTERFACE_IP`, `BLUE_INTERFACE_IP`, and `MULTICAST_TTL` under the `st2022-7-api` service in `docker-compose.yml`.
2. Build and start the gateway:

   ```sh
   docker compose up --build -d
   ```

3. Open the web UI at [http://localhost:8000](http://localhost:8000) or the interactive API docs at [http://localhost:8000/docs](http://localhost:8000/docs).
4. To view logs or stop the services:

   ```sh
   docker compose logs -f st2022-7-api
   docker compose down
   ```

Compose uses the Docker runtime by default. It mounts `/var/run/docker.sock` into the API container so it can manage cloner containers. Access to this socket is privileged; only run the API in a trusted environment.

## Kubernetes setup

The Kubernetes manifest is named `k8s_deploymnet.yml` in this repository. It creates a Deployment, ServiceAccount, and namespace-scoped Role/RoleBinding for managing cloner Pods.

1. Build the image and publish it to a registry accessible by the cluster:

   ```sh
   docker build -t <registry>/st2022-7-api:latest .
   docker push <registry>/st2022-7-api:latest
   ```

2. Update the `image` value in `k8s_deploymnet.yml` to the published image, and set `RED_INTERFACE_IP`, `BLUE_INTERFACE_IP`, and `K8S_NAMESPACE` to match the cluster setup.
3. Apply the manifest:

   ```sh
   kubectl apply -f k8s_deploymnet.yml
   ```

4. Access the API locally with port forwarding:

   ```sh
   kubectl port-forward deployment/st2022-7-api 8000:8000
   ```

   Then open [http://localhost:8000](http://localhost:8000). The API selects the Kubernetes backend through `RUNTIME_BACKEND=kubernetes` in the manifest. The cloner Pods use `hostNetwork`, so the node network configuration must support the requested multicast paths.

## Using the gateway

The web UI accepts the source Red SDP and optional stream name, Blue multicast IP, and Blue UDP port. If Blue values are omitted, the gateway increments the second octet of the Red multicast address and reuses the Red port. On success, the gateway starts the cloner and returns a receiver SDP that can be copied or downloaded for the receiver.

REST endpoints:

- `POST /streams` — create a cloner and return stream details and receiver SDP.
- `GET /streams` — list managed cloner containers or Pods.
- `DELETE /streams/{stream_id}` — stop and remove the named cloner.

The `POST /streams` JSON body requires `red_sdp`. Optional fields are `stream_name`, `blue_multicast_ip`, and `blue_port`. For example:

```sh
curl -X POST http://localhost:8000/streams \
  -H "Content-Type: application/json" \
  -d '{
    "stream_name": "studio-audio",
    "red_sdp": "v=0\no=- 12345 12345 IN IP4 192.168.10.100\ns=Studio Audio\nt=0 0\nc=IN IP4 239.1.10.20/32\nm=audio 5004 RTP/AVP 96\na=rtpmap:96 L24/48000/2"
  }'
```

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `RUNTIME_BACKEND` | Runtime used to manage cloners (`docker` or `kubernetes`) | `docker` |
| `RED_INTERFACE_IP` | Interface address used to receive/join the Red multicast stream | `192.168.10.50` |
| `BLUE_INTERFACE_IP` | Interface address used to send the Blue multicast stream | `192.168.20.50` |
| `MULTICAST_TTL` | TTL for outgoing Blue multicast packets | `16` |
| `K8S_NAMESPACE` | Namespace for Kubernetes cloner Pods | `default` |

Set these values in `docker-compose.yml` or `k8s_deploymnet.yml` for the selected deployment. The interface addresses must correspond to the network interfaces used for multicast on the host or cluster node.