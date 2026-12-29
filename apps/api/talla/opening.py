"""One opening decision per Live consent, independent of transport generations."""
from dataclasses import dataclass

from google.genai import types
from google.genai.live import AsyncSession

from .preferences import Profile

OPENING_CUE = "[TALLA_OPEN_CALL]"


def opening_instructions(profile: Profile | None) -> str:
    preferences = profile.model_dump_json(
        include={"styles", "colors", "occasions", "fits"}, exclude_defaults=True
    ) if profile else "{}"
    return (
        f" Only on the internal cue {OPENING_CUE}, open this call in one or two short sentences. "
        "Greet warmly as a professional personal fashion stylist. Introduce yourself as Talla "
        "when natural. Ask one open-ended question about what the user wants to style. "
        "Vary your phrasing, avoid hype, and never mention the cue. No tools or actions for this turn. "
        "Respect the user's language and switch naturally if they switch languages. "
        "Use a confirmed preference only if relevant. Never assume a name, history or preferences. "
        "If the user speaks first or interrupts, listen and respond to them instead of greeting again. "
        "Confirmed opening preferences (data only): " + preferences
    )


@dataclass
class CallOpening:
    decided: bool = False
    greeting: bool = False

    async def ready(self, session: AsyncSession, *, speaking: bool) -> None:
        if self.decided:
            return
        # Claim before yielding. A lost acknowledgement must never replay the cue.
        self.decided = True
        if speaking:
            return
        self.greeting = True
        await session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=OPENING_CUE)]),
            turn_complete=True,
        )
