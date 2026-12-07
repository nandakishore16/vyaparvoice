import logging
from decimal import Decimal
from urllib.parse import quote

logger = logging.getLogger(__name__)
MODALITIES = ("audio_input", "audio_output", "text_input", "text_output")
PRICING_SOURCE = "https://cloud.google.com/model-garden/pricing"


class LiveUsage:
    def __init__(self, settings):
        self.settings = settings
        self.tokens = dict.fromkeys(MODALITIES, 0)
        self.unclassified = 0
        self.cached = 0
        self.reports = 0
        self.turns = 0

    def add(self, usage):
        self.reports += 1
        self.cached += usage.cached_content_token_count or 0
        for direction, details, total in (
            ("input", usage.prompt_tokens_details, usage.prompt_token_count),
            ("input", usage.tool_use_prompt_tokens_details, usage.tool_use_prompt_token_count),
            ("output", usage.response_tokens_details, usage.response_token_count),
        ):
            classified = 0
            for detail in details or []:
                if detail.modality in ("TEXT", "AUDIO"):
                    count = detail.token_count or 0
                    self.tokens[f"{detail.modality.lower()}_{direction}"] += count
                    classified += count
            self.unclassified += max(0, (total or sum(d.token_count or 0 for d in details or [])) - classified)
        self.tokens["text_output"] += usage.thoughts_token_count or 0
        if usage.total_token_count is not None:
            subtotal = sum(getattr(usage, field) or 0 for field in (
                "prompt_token_count", "response_token_count", "tool_use_prompt_token_count", "thoughts_token_count"
            ))
            if all(not getattr(usage, field) for field in (
                "prompt_tokens_details", "response_tokens_details", "tool_use_prompt_tokens_details"
            )) or subtotal:
                self.unclassified += max(0, usage.total_token_count - subtotal)

    def snapshot(self):
        rates = {name: getattr(self.settings, f"live_{name}_usd_per_million") for name in MODALITIES}
        applicable = self.settings.gemini_live_model.strip() == "gemini-3.8-live"
        cost = sum(self.tokens[name] * rate for name, rate in rates.items()) / Decimal(1_000_000)
        return {
            "model": self.settings.gemini_live_model.strip(), "tokens": dict(self.tokens),
            "unclassified_tokens": self.unclassified, "cached_tokens": self.cached,
            "reports": self.reports, "turns": self.turns,
            "estimated_usd": float(cost) if applicable and any(self.tokens.values()) else None,
            "partial": bool(self.unclassified or self.cached or self.reports < self.turns),
            "pricing": {"source": PRICING_SOURCE, "checked": "2026-12-05",
                        "usd_per_million": {name: str(rate) for name, rate in rates.items()}},
            "infrastructure_usd_month": (
                str(self.settings.live_projected_infrastructure_usd_month)
                if self.settings.live_projected_infrastructure_usd_month is not None else None
            ),
        }


class LiveTrace:
    def __init__(self, settings):
        self.root = None
        self.reference = None
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            try:
                from langfuse import get_client

                client = get_client()
                self.root = client.start_observation(name="vyaparvoice-live-session", as_type="span")
                trace_id = self.root.trace_id
                project_id = settings.langfuse_project_id.strip()
                if trace_id and trace_id != "0" * 32:
                    url = (f"{settings.langfuse_host.rstrip('/')}/project/{quote(project_id, safe='')}/traces/{trace_id}"
                           if project_id else None)
                    self.reference = {"id": trace_id, "url": url}
            except Exception as error:
                logger.warning("Live telemetry initialization failed (%s)", type(error).__name__)

    def event(self, name, **metadata):
        if self.root is not None:
            try:
                child = self.root.start_observation(name=name, as_type="span", metadata=metadata)
                child.end()
            except Exception as error:
                logger.warning("Live telemetry event failed (%s)", type(error).__name__)

    def close(self, **metadata):
        if self.root is not None:
            try:
                self.root.update(metadata=metadata)
                self.root.end()
            except Exception as error:
                logger.warning("Live telemetry close failed (%s)", type(error).__name__)
