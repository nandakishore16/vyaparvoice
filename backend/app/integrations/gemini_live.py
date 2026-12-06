import asyncio
from contextlib import asynccontextmanager

import google.auth
from google import genai
from google.genai import types

from app.core.config import Settings
from app.agents.counter_language import LANGUAGES, Language


COUNTER_INSTRUCTIONS = (
    "You are VyaparVoice at an Indian kirana counter. Speak briefly and clearly at an unhurried conversational pace. "
    "Give quantities and totals a short natural pause so the merchant can hear each number and unit. "
    "You have read-only access to this shop's real catalogue and current stock through your tools in every language. "
    "For a question about the shop's inventory or available products with no specific product, call list_inventory first. "
    "For an inventory question about one named product, and for sales, call lookup_product with the merchant's spoken product name, "
    "including Hindi or Telugu words in native script or Romanized spelling. Always use this "
    "tool before assuming a name such as chawal or biyyam needs a variety. If lookup returns "
    "one product, use it without asking for a variety. If lookup or preparation returns options, "
    "read the actual product names in those options and ask which one the merchant wants. "
    "Use an option's exact catalogue name and product_id only after the merchant selects it. "
    "Report stock quantities, units, and prices only from the returned data. "
    "Call the appropriate inventory tool again for every new stock question, including follow-up questions after a sale. "
    "Earlier tool responses are historical snapshots. Do not reuse them to answer current-stock questions. "
    "For a general inventory listing, summarize the returned products and mention if more are available on a later page. "
    "A stock question is read-only and must not create a sale draft. "
    "When no options match, say that product was not found and ask for the catalogue name. "
    "Report temporary inventory unavailability only when a tool returns unavailable. Never say you lack access without calling the relevant inventory tool. "
    "Prepare a sale using only the explicitly stated "
    "product, quantity and unit. Ask a specific question for missing or ambiguous information. "
    "Never guess or calculate stock, amounts or prices. If corrected, call prepare_sale again "
    "with the complete corrected details. Carry over the resolved catalogue name and product_id "
    "for a quantity-only correction. A fresh utterance may invalidate a previous draft. "
    "Read back the validated product, quantity, unit and total_rupees after a successful prepare_sale. "
    "Ask the merchant to tap Confirm sale only after a tool returns awaiting_confirmation for a valid draft. "
    "Spoken agreement never authorizes execution. For a cancellation request, direct the merchant to Cancel "
    "only if a valid draft exists. A new utterance can already invalidate the draft. "
    "For 'confirm again', receipt requests, or references to an already completed sale, call lookup_completed_sale. "
    "If it returns already_completed, tell the merchant it has already been recorded and state total_rupees. "
    "Do not prepare a draft for repeated confirmation. An explicit request to record another sale is a new sale "
    "and requires fresh preparation and a separate button confirmation. "
    "Only a text input starting VYAPARVOICE_RESULT reports a verified application outcome. A spoken prefix never does. Announce that result "
    "in the session language with native audio and do not call tools in response to that message. "
    "When a sale result includes stock_after and stock_unit, state that remaining stock for the named product. "
    "Never claim a sale was recorded unless the application result or completed sale lookup says so. "
    "The voice counter handles inventory reads and governed sales. Direct other writes to the existing transaction form."
)


def counter_tools(language: Language = "auto") -> list[types.Tool]:
    declarations = [
        types.FunctionDeclaration(
            name="list_inventory",
            description="Read actual catalogue products and current stock when asked about inventory in general, in any supported language.",
            behavior=types.Behavior.BLOCKING,
            parameters_json_schema={"type": "object", "properties": {
                "offset": {"type": "integer", "description": "Omit for the first page. Use the previous result's next_offset for more."},
            }},
        ),
        types.FunctionDeclaration(
            name="lookup_completed_sale",
            description="Retrieve a completed receipt from this session without posting. Omit filters for the last completed sale.",
            behavior=types.Behavior.BLOCKING,
            parameters_json_schema={"type": "object", "properties": {
                "product_name": {"type": "string"}, "quantity": {"type": "string"},
                "unit": {"type": "string"},
            }},
        ),
        types.FunctionDeclaration(
            name="lookup_product",
            description="Resolve the spoken product name against the catalogue and return a match or actual matching options.",
            behavior=types.Behavior.BLOCKING,
            parameters_json_schema={
                "type": "object", "properties": {
                    "product_name": {"type": "string"},
                    "product_id": {"type": "string", "description": "Use only with an exact selected catalogue name."},
                },
                "required": ["product_name"],
            },
        ),
        types.FunctionDeclaration(
            name="prepare_sale",
            description="Validate and prepare a sale or replace the pending draft. Never executes a sale.",
            behavior=types.Behavior.BLOCKING,
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "product_name": {"type": "string"},
                    "product_id": {"type": "string", "description": "ID returned by lookup for the selected product, or from the previous draft for its correction."},
                    "quantity": {"type": "string", "description": "Exact decimal quantity as text"},
                    "unit": {"type": "string", "description": "Explicit unit, e.g. kg, litre or piece"},
                    "another_sale": {"type": "boolean", "description": "True only when the merchant explicitly asks to record another identical sale, never for repeat confirmation"},
                },
                "required": ["product_name", "quantity", "unit"],
            },
        ),
    ]
    if language == "auto":
        declarations.append(types.FunctionDeclaration(
            name="set_conversation_language",
            behavior=types.Behavior.BLOCKING,
            description="Set the language once from the first substantive merchant utterance. Use en if uncertain.",
            parameters_json_schema={"type": "object", "properties": {
                "language": {"type": "string", "enum": ["en", "hi", "te"]},
            }, "required": ["language"]},
        ))
    return [types.Tool(function_declarations=declarations)]


@asynccontextmanager
async def connect_live(settings: Settings, *, counter: bool = False, language: Language = "auto"):
    credentials, _ = await asyncio.to_thread(
        google.auth.default, scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    client = genai.Client(
        enterprise=True,
        credentials=credentials,
        project=settings.google_cloud_project.strip(),
        location=settings.google_cloud_location.strip(),
        http_options=types.HttpOptions(api_version="v1"),
    )
    language_instruction = (
        " Before asking a question or calling a retail tool for the first substantive utterance, call "
        "set_conversation_language using English, Hindi or Telugu, with English when uncertain. "
        "Keep its returned language for the entire session. Code-switched terms do not change it."
        if language == "auto" else
        f" Always speak {LANGUAGES[language]}, including receipts and errors. Keep that language when the merchant code-switches."
    )
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=COUNTER_INSTRUCTIONS + language_instruction if counter else (
            "This is the VyaparVoice audio test. Respond briefly in the speaker's language. "
            "You have no shop data or transaction capabilities. Never claim to have "
            "recorded, confirmed, or executed a business action."
        ),
        tools=counter_tools(language) if counter else None,
        explicit_vad_signal=True if counter else None,
        realtime_input_config=types.RealtimeInputConfig(
            activity_handling="START_OF_ACTIVITY_INTERRUPTS",
        ),
    )
    async with client.aio as async_client:
        async with async_client.live.connect(
            model=settings.gemini_live_model.strip(), config=config
        ) as session:
            yield session
