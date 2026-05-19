import re
from datetime import datetime, timedelta

DATE_FORMATS = [
    "%d.%m.%Y %H:%M",
    "%d.%m %H:%M",
    "%H:%M",
]


def parse_reminder_time(value: str):
    """Возвращает datetime или None. Поддерживает несколько простых форматов."""
    value = value.strip().lower()
    now = datetime.now()

    relative = re.search(r"через\s+(\d+)\s*(минут|минуту|минуты|час|часа|часов|день|дня|дней)", value)
    if relative:
        amount = int(relative.group(1))
        unit = relative.group(2)
        if unit.startswith("минут"):
            return now + timedelta(minutes=amount)
        if unit.startswith("час"):
            return now + timedelta(hours=amount)
        return now + timedelta(days=amount)

    tomorrow = re.search(r"завтра\s*(?:в)?\s*(\d{1,2}:\d{2})", value)
    if tomorrow:
        hour, minute = map(int, tomorrow.group(1).split(":"))
        return (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)

    today = re.search(r"сегодня\s*(?:в)?\s*(\d{1,2}:\d{2})", value)
    if today:
        hour, minute = map(int, today.group(1).split(":"))
        return now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(value, fmt)
            if fmt == "%H:%M":
                dt = now.replace(hour=dt.hour, minute=dt.minute, second=0, microsecond=0)
                if dt <= now:
                    dt += timedelta(days=1)
            elif fmt == "%d.%m %H:%M":
                dt = dt.replace(year=now.year)
            return dt
        except ValueError:
            continue
    return None


def extract_text_and_time(message_text: str):
    """Понимает формат: /add текст | время или напомни текст через 10 минут."""
    raw = message_text.strip()
    if "|" in raw:
        text, time_text = raw.split("|", 1)
        text = text.replace("/add", "", 1).strip()
        return text, parse_reminder_time(time_text)

    lowered = raw.lower()
    lowered = lowered.replace("напомни мне", "напомни")
    if lowered.startswith("напомни"):
        text_part = raw[7:].strip()
        patterns = [
            r"\s+через\s+\d+\s*(?:минут|минуту|минуты|час|часа|часов|день|дня|дней)",
            r"\s+завтра\s*(?:в)?\s*\d{1,2}:\d{2}",
            r"\s+сегодня\s*(?:в)?\s*\d{1,2}:\d{2}",
            r"\s+в\s*\d{1,2}:\d{2}",
        ]
        for pattern in patterns:
            match = re.search(pattern, text_part.lower())
            if match:
                reminder_text = text_part[:match.start()].strip(" ,.-")
                time_text = match.group(0).strip()
                if time_text.startswith("в "):
                    time_text = time_text[2:]
                return reminder_text, parse_reminder_time(time_text)
    return None, None


def format_reminder(row):
    dt = datetime.strptime(row["remind_at"], "%Y-%m-%d %H:%M:%S")
    return f"#{row['id']} — {row['text']}\n🕒 {dt.strftime('%d.%m.%Y %H:%M')}"
