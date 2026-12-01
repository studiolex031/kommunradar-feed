"""Central default-off-grind för externa sidoeffekter.

Alla scripts som kan skicka mejl, posta på sociala medier eller ändra externa
system ska fråga den här modulen först. Principen är densamma oavsett körväg
(schemalagd workflow, manuell dispatch eller direkt python-anrop):

  * Saknad, tom, falsk eller ogiltig flagga => avstängt.
  * Endast den exakta texten "true" (utan mellanslag, skiftesläge ok) räknas.
  * En aktiverad kanal räcker inte: även OUTBOUND_APPROVED måste vara true.
    Utan det separata godkännandet körs säkert testläge, aldrig skick.
  * --force kan inte kringgå grinden.

Modulen är avsiktligt liten och har inga beroenden utanför standardbiblioteket,
så att den kan testas och granskas separat.
"""
from dataclasses import dataclass
import os

MASTER = "OUTBOUND_ENABLED"
APPROVAL = "OUTBOUND_APPROVED"

CHANNELS = {
    "prospect_email": "OUTBOUND_PROSPECT_EMAILS_ENABLED",
    "followup_email": "FOLLOWUP_EMAILS_ENABLED",
    "social_publishing": "SOCIAL_PUBLISHING_ENABLED",
}

# Endast "true" är giltigt. "1", "yes", "on", "TRUE " (med blanksteg) osv.
# behandlas som ogiltiga och leder till avstängt/testläge.
_GILTIGT = "true"


@dataclass(frozen=True)
class Decision:
    channel: str
    mode: str          # "send" | "test" | "blocked"
    allowed: bool
    reason: str


def _flag(env, name):
    """Returnerar (satt, giltig, text). Avslöjar aldrig innehållet i hemligheter."""
    value = env.get(name)
    if value is None:
        return False, False, "saknas"
    value = str(value).strip()
    if not value:
        return True, False, "tom"
    if value.lower() != _GILTIGT:
        return True, False, "ogiltigt värde"
    return True, True, "true"


def decide(channel, env=None, dry_run=False, force=False):
    """Bedöm om en extern sidoeffekt får ske.

    force finns bara för att upptäcka och blockera gamla --force-anrop.
    """
    env = os.environ if env is None else env
    if channel not in CHANNELS:
        return Decision(channel, "blocked", False, f"okänd kanal: {channel}")
    if force:
        return Decision(channel, "blocked", False, "--force är avstängt (kan inte kringgå grinden)")
    if dry_run:
        return Decision(channel, "test", False, "uttryckligt dry-run: ingen extern sidoeffekt")

    _, master_ok, master_text = _flag(env, MASTER)
    if not master_ok:
        return Decision(channel, "blocked", False, f"{MASTER} {master_text}")

    kanal_namn = CHANNELS[channel]
    _, kanal_ok, kanal_text = _flag(env, kanal_namn)
    if not kanal_ok:
        return Decision(channel, "blocked", False, f"{kanal_namn} {kanal_text}")

    _, godkand_ok, godkand_text = _flag(env, APPROVAL)
    if not godkand_ok:
        return Decision(
            channel, "test", False,
            f"{APPROVAL} {godkand_text}: kanalen är aktiverad men separat godkännande saknas",
        )

    return Decision(channel, "send", True, "master, kanal och separat godkännande är true")


def log(decision):
    """Skriv en tydlig, hemlighetsfri förklaring till loggen."""
    print(f"[OUTBOUND-GUARD] kanal={decision.channel} läge={decision.mode} "
          f"orsak={decision.reason}")
    return decision


def check(channel, env=None, dry_run=False, force=False):
    return log(decide(channel, env=env, dry_run=dry_run, force=force))


def mask(email):
    """Maskerar mottagare i säkra testutskrifter."""
    text = str(email or "").strip()
    if "@" not in text:
        return "***"
    local, domain = text.rsplit("@", 1)
    return f"{local[:1]}***@{domain}"


def should_send(channel, env=None):
    """Bekvämt hjälpmedel för scripts som bara behöver ett ja/nej."""
    return decide(channel, env=env).allowed
