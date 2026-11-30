type RecognitionEvent = {
  results: ArrayLike<ArrayLike<{
    transcript: string;
  }>>;
};

type RecognitionError = {
  error: string;
};

export type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: RecognitionError) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};

export function createRecognition(
  language: string
): Recognition | null {
  const browser = window as SpeechWindow;

  const Constructor =
    browser.SpeechRecognition ||
    browser.webkitSpeechRecognition;

  if (!Constructor) return null;

  const recognition = new Constructor();

  recognition.lang = language;
  recognition.continuous = false;
  recognition.interimResults = false;

  return recognition;
}

export function speak(
  text: string,
  language = "en-IN"
) {
  if (!("speechSynthesis" in window)) return;

  window.speechSynthesis.cancel();

  const utterance = new SpeechSynthesisUtterance(text);

  utterance.lang = language;
  utterance.rate = 0.95;

  const voice = window.speechSynthesis
    .getVoices()
    .find(v => v.lang === language);

  if (voice) utterance.voice = voice;

  window.speechSynthesis.speak(utterance);
}
