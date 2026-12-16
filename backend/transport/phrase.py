"""Découpage d'une phrase en départ et destination (F2, cahier §8.2) : « de Yop Sicogi à l'ESATIC »,
« je veux aller au Plateau depuis Abobo gare », « Riviera 2 -> Treichville ».

D'abord des expressions régulières ; si elles ne trouvent rien, un modèle de langage hébergé par Groq (API compatible
OpenAI), seulement si la variable GROQ_API_KEY est définie côté serveur. La clé ne quitte jamais le serveur. Le modèle
ne fait que découper la phrase : il ne choisit pas les lieux, la recherche floue s'en charge ensuite. En cas d'erreur
ou de délai dépassé, on reste sur le résultat des expressions régulières.
"""
import json
import logging
import os
import re
import urllib.request

from .lieux import COMMUNE_NAMES, simplify

log = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT_S = 4

# Ce qui précède le premier lieu : « je veux aller », « comment aller », « itinéraire »…
LEAD = (r"(?:(?:bonjour|salut|svp|stp)\s+)*(?:(?:je|j|on|comment|pour|quel|quelle|le|un)\s+)*"
        r"(?:(?:veux|voudrais|vais|dois|peux|faut|fais|faire|va|chemin|trajet|itineraire|route|aller|me|rendre|"
        r"partir|pars|part|rentrer|rentre|quitter|quitte|sors|suis|venir|il|y|pour|est|passer|go)\s+)*")
FROM = r"(?:de|depuis|du|des|d|a\s+partir\s+de|a\s+partir\s+du|en\s+partant\s+de|en\s+partant\s+du)"
TO = r"(?:a|au|aux|vers|jusqu\s+a|jusqu\s+au|jusqu\s+aux|pour|en\s+direction\s+de|direction)"
TAIL = r"(?:\s+(?:stp|svp|s\s+il\s+(?:te|vous)\s+plait|merci|maintenant|tout\s+de\s+suite|aujourd\s+hui|ce\s+soir|ce\s+matin|demain))*$"

PATTERNS = [
    # de X à Y
    re.compile(rf"^{LEAD}{FROM}\s+(?P<a>.+?)\s+{TO}\s+(?P<b>.+?){TAIL}"),
    # à Y depuis X (« de » seul est exclu : « aller à Gare de Bassam »)
    re.compile(rf"^{LEAD}{TO}\s+(?P<b>.+?)\s+(?:depuis|a\s+partir\s+de|a\s+partir\s+du|en\s+partant\s+de|en\s+partant\s+du)\s+(?P<a>.+?){TAIL}"),
    # X vers Y, X -> Y, X jusqu'à Y
    re.compile(rf"^{LEAD}(?P<a>.+?)\s+(?:vers|jusqu\s+a|jusqu\s+au|direction)\s+(?P<b>.+?){TAIL}"),
    # aller à Y
    re.compile(rf"^{LEAD}{TO}\s+(?P<b>.+?){TAIL}"),
]
ONE_A = re.compile(r"^(?P<a>.+?)\s+(?:a|au)\s+(?P<b>.+)$")  # « yop a plateau », si « a » n'apparaît qu'une fois


def prepare(text):
    text = re.sub(r"\s*(?:->|=>|→|⇒|>)\s*", " vers ", text or "")
    return simplify(text)


def split_regex(text):
    """(départ ou None, destination) trouvés par les expressions régulières, ou None."""
    t = re.sub(TAIL, "", prepare(text))
    for pattern in PATTERNS:
        m = pattern.match(t)
        if m and m.group("b").strip():
            a = (m.groupdict().get("a") or "").strip() or None
            b = m.group("b").strip()
            b = re.sub(rf"^{LEAD}{TO}\s+", "", b) or b  # « de X pour aller à Y »
            return a, b
    words = t.split()
    if words.count("a") + words.count("au") == 1:
        m = ONE_A.match(t)
        if m:
            return m.group("a"), m.group("b")
    return None


SYSTEM = (
    "Tu reçois une demande de trajet en transport à Abidjan (Côte d'Ivoire), écrite par un usager, parfois en "
    "nouchi ou avec des abréviations (Yop = Yopougon, Treich = Treichville, Adjamé, Koumassi, Riviera, Angré...). "
    "Extrais le lieu de départ et le lieu de destination. Recopie les noms de lieux tels que l'usager les écrit, "
    "en corrigeant seulement les fautes évidentes ; n'invente aucun lieu. Si un lieu est absent, mets null. "
    "Si l'usager précise la commune d'un lieu, donne-la parmi : " + ", ".join(COMMUNE_NAMES.values()) + ". "
    'Réponds uniquement avec un objet JSON : {"depart": string|null, "destination": string|null, '
    '"commune_depart": string|null, "commune_destination": string|null}.'
)


def llm_enabled():
    return bool(os.environ.get("GROQ_API_KEY"))


def split_llm(text):
    """{depart, destination, commune_depart, commune_destination} donnés par le modèle, ou None."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return None
    body = {
        "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:300]}],
        "temperature": 0,
        "max_completion_tokens": 600,
        "response_format": {"type": "json_object"},
    }
    if body["model"].startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"
    req = urllib.request.Request(GROQ_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "babi-transit"})
    try:
        with urllib.request.urlopen(req, timeout=GROQ_TIMEOUT_S) as r:
            content = json.load(r)["choices"][0]["message"]["content"]
        data = json.loads(content)
    except Exception as e:  # réseau, délai, quota, réponse illisible : on se passe du modèle
        log.warning("découpage par le modèle impossible : %s", type(e).__name__)
        return None
    out = {}
    for k in ("depart", "destination", "commune_depart", "commune_destination"):
        v = data.get(k) if isinstance(data, dict) else None
        out[k] = v.strip()[:100] if isinstance(v, str) and v.strip() else None
    return out if out["destination"] or out["depart"] else None
