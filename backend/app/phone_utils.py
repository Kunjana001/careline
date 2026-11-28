import re

DIGIT_WORDS = {
    "zero": "0",
    "oh": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}

DIGIT_NAMES = {
    str(value): word
    for word, value in DIGIT_WORDS.items()
    if word != "oh"
}


def normalize_phone(text):
    text = str(text or "").lower()

    pattern = r"\b(" + "|".join(DIGIT_WORDS) + r")\b"

    text = re.sub(
        pattern,
        lambda m: DIGIT_WORDS[m.group()],
        text,
    )

    digits = re.sub(r"\D", "", text)

    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]

    return digits if len(digits) == 10 else None


def spoken_phone(text):
    phone = normalize_phone(text)

    if not phone:
        return None

    first = ", ".join(DIGIT_NAMES[d] for d in phone[:5])
    second = ", ".join(DIGIT_NAMES[d] for d in phone[5:])

    return first + ". " + second


def normalize_transcript(text):
    pattern = (
        r"(?<!\w)"
        r"(?:(?:zero|oh|one|two|three|four|five|six|"
        r"seven|eight|nine|\d+)[\s,.-]+){9}"
        r"(?:zero|oh|one|two|three|four|five|six|"
        r"seven|eight|nine|\d+)(?!\w)"
    )

    return re.sub(
        pattern,
        lambda m: normalize_phone(m.group()) or m.group(),
        text,
        flags=re.I,
    )
