import re
from typing import Literal

Language = Literal["auto", "en", "hi", "te"]
LANGUAGES = {"en": "English", "hi": "Hindi", "te": "Telugu"}
MESSAGES = {
    "No matching catalogue product.": (
        "सूची में इस नाम का कोई सामान नहीं मिला।", "జాబితాలో ఈ పేరుతో ఏ సరుకూ దొరకలేదు.",
    ),
    "Which product, quantity and unit should I use for this sale?": (
        "इस बिक्री के लिए कौन-सा सामान, कितनी मात्रा और कौन-सी इकाई?",
        "ఈ అమ్మకానికి ఏ సరుకు, ఎంత పరిమాణం, ఏ యూనిట్?",
    ),
    "Which exact catalogue product?": ("सूची में कौन-सा सामान?", "జాబితాలో ఏ సరుకు?"),
    "Which catalogue product?": ("सूची में कौन-सा सामान?", "జాబితాలో ఏ సరుకు?"),
    "Please clarify the quantity or amount.": ("कृपया मात्रा या रकम बताएं।", "పరిమాణం లేదా మొత్తాన్ని చెప్పండి."),
    "Enter a whole number of pieces.": ("पीस की संख्या पूर्ण अंक में दें।", "వస్తువుల సంఖ్యను పూర్ణ సంఖ్యలో ఇవ్వండి."),
    "Confirmation expired": ("पुष्टि का समय समाप्त हो गया।", "నిర్ధారణ గడువు ముగిసింది."),
    "Invalid counter command.": ("काउंटर निर्देश अमान्य है।", "కౌంటర్ ఆదేశం చెల్లదు."),
    "Wait for the latest sale readback before confirming.": (
        "पुष्टि करने से पहले बिक्री का पूरा विवरण सुन लें।", "నిర్ధారించే ముందు అమ్మకం వివరాలు పూర్తిగా వినండి.",
    ),
    "This proposal is stale, already used or from another session.": (
        "यह प्रस्ताव अब मान्य नहीं है।", "ఈ ప్రతిపాదన ఇప్పుడు చెల్లదు.",
    ),
    "The shop database could not complete the request.": (
        "दुकान का डेटाबेस अनुरोध पूरा नहीं कर सका।", "దుకాణం డేటాబేస్ అభ్యర్థనను పూర్తి చేయలేకపోయింది.",
    ),
    "The result is uncertain. Check the ledger before retrying this proposal.": (
        "नतीजा स्पष्ट नहीं है। दोबारा कोशिश करने से पहले बही देखें।",
        "ఫలితం స్పష్టంగా లేదు. మళ్లీ ప్రయత్నించే ముందు లెడ్జర్ చూడండి.",
    ),
    "Please tell me which completed sale you mean.": (
        "बताएं कि आप किस दर्ज बिक्री की बात कर रहे हैं।", "మీరు ఏ నమోదైన అమ్మకం గురించి అడుగుతున్నారో చెప్పండి.",
    ),
    "There is no matching completed sale in this session.": (
        "इस सत्र में ऐसी कोई दर्ज बिक्री नहीं है।", "ఈ సెషన్‌లో సరిపోలే నమోదైన అమ్మకం లేదు.",
    ),
    "Gemini Live is not configured.": ("Gemini Live सेट नहीं है।", "Gemini Live సెటప్ కాలేదు."),
    "Google Cloud Application Default Credentials are unavailable.": (
        "Google Cloud का कनेक्शन उपलब्ध नहीं है।", "Google Cloud కనెక్షన్ అందుబాటులో లేదు.",
    ),
    "Gemini Live timed out. Start a new session to retry.": (
        "Gemini Live का समय समाप्त हुआ। नया सत्र शुरू करें।", "Gemini Live సమయం ముగిసింది. కొత్త సెషన్ ప్రారంభించండి.",
    ),
    "Gemini Live connection failed. Check Google Cloud access, model and region.": (
        "Gemini Live से कनेक्शन नहीं हुआ। सेटिंग देखें।", "Gemini Live కనెక్షన్ విఫలమైంది. సెట్టింగులను చూడండి.",
    ),
}


def localize(message: str, language: str) -> str:
    if language == "en":
        return message
    index = 0 if language == "hi" else 1
    if message in MESSAGES:
        return MESSAGES[message][index]
    prefix = "Choose a catalogue product: "
    if message.startswith(prefix):
        template = ("इनमें से कौन-सा सामान चाहिए? {}", "వీటిలో ఏ సరుకు కావాలి? {}")[index]
        return template.format(message.removeprefix(prefix))
    stock = re.fullmatch(r"Only (.+) available\.", message)
    if stock:
        template = ("सिर्फ {} उपलब्ध है।", "{} మాత్రమే అందుబాటులో ఉంది।")[index]
        return template.format(stock[1])
    unit = re.fullmatch(r"Please specify quantity in (.+)\.", message)
    if unit:
        template = ("मात्रा {} में बताएं।", "పరిమాణాన్ని {}లో చెప్పండి.")[index]
        return template.format(unit[1])
    return ("यह अनुरोध पूरा नहीं हो सका।", "ఈ అభ్యర్థనను పూర్తి చేయలేకపోయాం.")[index]
