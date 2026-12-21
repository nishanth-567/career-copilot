interface ChallengeSignals {
  captchaPresent: boolean;
  siteBlock: boolean;
}

interface ChallengeField {
  identifyingText: string;
  insideCaptchaRegion: boolean;
}

type ChallengeState = "none" | "captcha" | "blocked";

const SITE_BLOCK_PHRASES = [
  "access denied",
  "unusual traffic",
  "automated requests",
  "temporarily blocked",
  "request has been blocked",
  "we have blocked your request",
  "too many requests",
];

const CareerCopilotChallenge = {
  classify(signals: ChallengeSignals): ChallengeState {
    if (signals.siteBlock) return "blocked";
    return signals.captchaPresent ? "captcha" : "none";
  },
  shouldStopFill(state: ChallengeState): boolean {
    return state === "blocked";
  },
  isChallengeField(field: ChallengeField): boolean {
    return field.insideCaptchaRegion ||
      /\b(captcha|recaptcha|hcaptcha|arkose|challenge token|human verification)\b/i.test(field.identifyingText);
  },
  isSiteBlockText(text: string): boolean {
    const normalized = text.toLowerCase().replace(/\s+/g, " ");
    return SITE_BLOCK_PHRASES.some((phrase) => normalized.includes(phrase));
  },
};
