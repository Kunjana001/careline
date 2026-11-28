const digitWords: Record<string, string> = {
  zero: "0",
  oh: "0",
  one: "1",
  two: "2",
  three: "3",
  four: "4",
  five: "5",
  six: "6",
  seven: "7",
  eight: "8",
  nine: "9",
};

export function formatTranscript(text: string): string {
  const pattern =
    /\b(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|\d)(?:[\s,.-]+(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|\d)){9}\b/gi;

  return text.replace(pattern, (match) => {
    const digits = match
      .toLowerCase()
      .split(/[\s,.-]+/)
      .map((word) => digitWords[word] ?? word)
      .join("");

    return /^\d{10}$/.test(digits) ? digits : match;
  });
}
