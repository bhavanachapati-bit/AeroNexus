"""WhatsApp Cloud API client with clearly labelled simulation mode."""

import os
import uuid
from datetime import datetime, timezone

import requests

from utils.logger import get_logger

logger = get_logger("aeronexus.whatsapp")


def send_whatsapp_message(
    phone: str,
    message_body: str,
    template_name: str = "flight_disruption_update",
    template_params: list[str] | None = None,
    use_live: bool = False,
) -> dict:
    """Send a WhatsApp notification via Meta Cloud API or simulate delivery."""
    access_token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    api_version = os.getenv("WHATSAPP_API_VERSION", "v20.0").strip()

    normalized_phone = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
    if use_live and access_token and phone_number_id:
        endpoint = f"https://graph.facebook.com/{api_version}/{phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        if template_params:
            payload = {
                "messaging_product": "whatsapp",
                "to": normalized_phone.lstrip("+"),
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": "en"},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [
                                {"type": "text", "text": str(p)} for p in template_params
                            ],
                        }
                    ],
                },
            }
        else:
            payload = {
                "messaging_product": "whatsapp",
                "to": normalized_phone.lstrip("+"),
                "type": "text",
                "text": {"body": message_body},
            }

        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            msg_id = (data.get("messages") or [{}])[0].get("id", f"wa-{uuid.uuid4().hex[:10]}")
            return {
                "status": "Sent",
                "mode": "live_api",
                "provider_message_id": msg_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("WhatsApp Cloud API call failed (%s); recording fallback simulation.", exc)

    # Simulation mode
    return {
        "status": "Simulated",
        "mode": "simulation",
        "provider_message_id": f"sim-{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
