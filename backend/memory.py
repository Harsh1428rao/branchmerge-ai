"""Local embeddings and hybrid ranking; no paid embedding API required."""
import json, logging, os, re
from functools import lru_cache

log = logging.getLogger(__name__)
MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
STOP = set('the and was how that this what with did our we you in for from are have has were it a an of to is'.split())

def words(text):
    return set(re.findall(r'\w{2,}', text.lower())) - STOP

@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL, device='cpu')

def compute_embedding(text):
    if os.getenv('LOCAL_EMBEDDINGS', 'true').lower() != 'true':
        return None
    try:
        return json.dumps(model().encode(text, normalize_embeddings=True).tolist())
    except Exception:
        log.exception('Local embedding unavailable; using lexical retrieval')
        return None

def embed(text, scope=None):
    if os.getenv("LOCAL_EMBEDDINGS", "true").lower() != "true":return None
    from cache import cached_embedding
    return cached_embedding(scope,MODEL,text,compute_embedding)

def artifact_text(a):
    return ' '.join([*(a[k] for k in ('problem','cause','fix','evidence')), a.get('revalidation_note') or ''])

def rank(query, rows, limit=5):
    q = words(query)
    ranked = []
    for a in rows:
        lexical = len(q & words(artifact_text(a))) / max(1, len(q))
        semantic = float(a.get('semantic') or 0)
        if lexical > 0 or semantic >= .30:
            score = .7 * max(0, semantic) + .3 * lexical
            ranked.append((score, a['id'], a))
    return [a for _, _, a in sorted(ranked, key=lambda x: (x[0], x[1]), reverse=True)[:limit]]

def is_referential(question):
    q=re.sub(r"[^a-z0-9 ]","",question.lower()).strip()
    simple={"why","how so","tell me more","explain more","what was the fix","what was the cause","what did we do","what happened","and then","what next","what about the branch","what about that","what about it","why did that happen"}
    pattern=r"^(?:what caused|why did we do|why did|how did we (?:fix|resolve|solve)|how (?:can|do) (?:i|we) (?:fix|resolve|solve)|can you explain|explain|what does|what is) (?:it|this|that|them|those)(?: again| mean| happen| work)?$"
    return q in simple or bool(re.fullmatch(pattern,q))

def retrieval_query(question, history):
    """Expand narrowly recognized follow-ups with the most recent concrete user topic."""
    q=question.strip()
    if not is_referential(q):return q
    previous=next((m["content"] for m in reversed(history) if m["role"]=="user" and not is_referential(m["content"])),None)
    return (q+"\nPrevious user topic: "+previous[:600]) if previous else q
