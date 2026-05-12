# Carbon Telemetry Agent

On-prem telemetry agent (Go). Post-MVP. Collects GPU metrics via DCGM and ships to the platform.

---

## Registration

Edge nodes must register with the platform before they can appear in the optimizer's candidate pool. See [registration.md](registration.md) for the full step-by-step guide.

**Quick summary:**
1. Obtain a tenant API key from the platform (Settings → API Keys).
2. `POST /api/v1/edge/nodes/register` with your hardware profile — receive `node_id` and a dedicated `api_key`.
3. Send a heartbeat to `POST /api/v1/edge/nodes/{node_id}/heartbeat` every 30 seconds.
