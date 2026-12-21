export function isConsentOrAttestation(question: string): boolean {
  return /\b(consent|agree|agreement|acknowledge|attest|certify|permission|release|waiver|terms and conditions|privacy policy|i authorize|authorization to electronically sign|signature)\b/i.test(question);
}

function isSensitiveQuestion(question: string): boolean {
  return /\b(gender|sex|race|ethnicity|veteran|disability|disabled|pronouns?|religion|sexual orientation|marital status|age|date of birth|birth date|citizenship|immigration|visa|sponsorship|work authorization|authorized to work|criminal history|criminal record|medical condition|health condition)\b/i.test(question);
}

export function exactScreeningAnswer(
  answers: Record<string, string>,
  question: string,
): string | undefined {
  if (!question.trim() || isConsentOrAttestation(question) || isSensitiveQuestion(question)) return undefined;
  const normalizedQuestion = question.trim().replace(/\s+/g, " ");
  const match = Object.entries(answers).find(
    ([savedQuestion]) => savedQuestion.trim().replace(/\s+/g, " ") === normalizedQuestion,
  );
  return match?.[1].trim() ? match[1] : undefined;
}
