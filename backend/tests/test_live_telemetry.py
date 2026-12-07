import json

from google.genai import types

from app.core.config import Settings
from app.integrations.live_telemetry import LiveTrace, LiveUsage


def test_prices_measured_modalities_with_tool_input_and_reasoning():
    settings = Settings(_env_file=None, gemini_live_model="gemini-3.8-live",
                        live_projected_infrastructure_usd_month="12.50")
    usage = LiveUsage(settings)
    assert usage.snapshot()["estimated_usd"] is None
    usage.turns = 1
    usage.add(types.UsageMetadata(
        prompt_token_count=1500,
        prompt_tokens_details=[{"modality": "AUDIO", "token_count": 1000},
                               {"modality": "TEXT", "token_count": 500}],
        tool_use_prompt_token_count=20, tool_use_prompt_tokens_details=[{"modality": "TEXT", "token_count": 20}],
        response_token_count=300, response_tokens_details=[{"modality": "AUDIO", "token_count": 300}],
        thoughts_token_count=100, total_token_count=1920,
    ))
    result = usage.snapshot()
    assert result["tokens"] == {"audio_input": 1000, "audio_output": 300, "text_input": 520, "text_output": 100}
    assert result["estimated_usd"] == 0.00744
    assert result["partial"] is False
    assert json.loads(json.dumps(result))["infrastructure_usd_month"] == "12.50"


def test_does_not_guess_modalities_or_price_other_models():
    actual = types.UsageMetadata(prompt_token_count=100, response_token_count=50, total_token_count=150)
    for model in ["gemini-3.8-live", "gemini-live-2.5-flash-native-audio"]:
        usage = LiveUsage(Settings(_env_file=None, gemini_live_model=model))
        usage.add(actual)
        result = usage.snapshot()
        assert result["estimated_usd"] is None
        assert result["unclassified_tokens"] == 150
        assert result["partial"] is True


def test_langfuse_transport_errors_do_not_escape(monkeypatch):
    class BrokenTrace:
        trace_id = "synthetic-trace"

        def start_observation(self, **kwargs):
            raise RuntimeError("observability unavailable")

        def update(self, **kwargs):
            raise RuntimeError("observability unavailable")

    class Client:
        def start_observation(self, **kwargs):
            return BrokenTrace()

    monkeypatch.setattr("langfuse.get_client", Client)
    trace = LiveTrace(Settings(_env_file=None, langfuse_public_key="test", langfuse_secret_key="test"))
    assert trace.reference == {"id": "synthetic-trace", "url": None}
    trace.event("transaction-outcome", outcome="executed")
    trace.close(outcomes={"executed": 1})
