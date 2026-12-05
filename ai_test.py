"""The AI readiness test: can an AI answer common guest questions from the Listing alone?

Airbnb and Booking.com now match guests to listings by meaning: their AI reads the
listing text. This test asks ten fixed guest questions (fixed, so a before/after
comparison is fair). An answer only counts when it quotes a sentence that really
is in the listing, so the AI cannot raise the score by inventing answers.
The whole page counts (a guest's AI reads it all), but each answer says whether the
host, the guests' reviews or the platform wrote it.
"""
import json
import re

QUESTIONS = (
    ("ideal_for", "Who is this place ideal for (families, remote workers, couples...)?"),
    ("beds", "How many beds, of what kind, in how many rooms?"),
    ("wifi_workspace", "Is there Wi-Fi and a place to work?"),
    ("parking", "Is there parking, or how do you arrive by car?"),
    ("sights", "How many minutes on foot to the main sight or the centre?"),
    ("transport", "How far is the nearest metro, train or bus stop?"),
    ("check_in", "How does check-in work (self check-in, keys, times)?"),
    ("access", "Is there a lift or stairs? Is it suitable for someone who walks with difficulty?"),
    ("kids", "Is there equipment for small children (crib, high chair)?"),
    ("quiet", "Is the area quiet or lively at night?"),
)

PROMPT = """You are a guest's AI travel assistant. Answer each question ONLY from the listing text below.
For every answer, copy the exact sentence or phrase from the listing that supports it into "quote".
In "source", say who wrote the quoted words: "host" (the host's own description, house rules,
amenities, bed list), "guests" (a guest review) or "platform" (text written by Airbnb or Booking.com,
such as AI-made highlights or a neighbourhood description).
If the listing does not answer a question, use null for both "answer" and "quote". Never guess.

Reply with JSON only, in this shape:
{{"answers": [{{"key": "<question key>", "answer": "<short answer or null>", "quote": "<exact words from the listing or null>", "source": "host|guests|platform"}}]}}

Questions (key: question):
{questions}

Listing text:
<<<
{listing}
>>>"""

SOURCES = ("host", "guests", "platform")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def _plain(text):
    return re.sub(r"\s+", " ", text or "").strip().lower()


class AiReadinessTest:
    def __init__(self, ask):
        self.ask = ask  # prompt -> the AI's raw reply text

    def run(self, listing_text):
        questions = "\n".join(f"{key}: {question}" for key, question in QUESTIONS)
        reply = self.ask(PROMPT.format(questions=questions, listing=listing_text))
        try:
            answers = json.loads(_FENCE.sub("", (reply or "").strip()))["answers"]
            by_key = {a["key"]: a for a in answers if isinstance(a, dict) and "key" in a}
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"the AI test got an unreadable reply from the model ({e})") from e

        listing = _plain(listing_text)
        answered, missing = [], []
        for key, question in QUESTIONS:
            a = by_key.get(key) or {}
            quote = _plain(a.get("quote"))
            if quote and a.get("answer") and quote in listing:
                source = a.get("source") if a.get("source") in SOURCES else "unknown"
                answered.append({"key": key, "question": question, "answer": a["answer"],
                                 "quote": a["quote"], "source": source})
            else:
                missing.append(key)
        # answered only by reviews or by the platform's own text: the host should say it too
        host_should_write = [a["key"] for a in answered if a["source"] != "host"]
        return {"score": len(answered), "total": len(QUESTIONS), "answered": answered,
                "missing": missing, "host_should_write": host_should_write}
