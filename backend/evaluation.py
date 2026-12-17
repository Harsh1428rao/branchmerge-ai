"""Reproducible synthetic retrieval regression suite; not a production accuracy claim."""
import json
import math
import argparse
from memory import rank,retrieval_query

ARTIFACTS=[
    {"id":1,"problem":"JWT authentication 401 Unauthorized on protected endpoint",
     "cause":"Missing Bearer prefix in Authorization header",
     "fix":"Add Bearer prefix to Authorization header","evidence":"Protected request returned 200 OK."},
    {"id":2,"problem":"PostgreSQL database connection refused",
     "cause":"Wrong Docker service hostname","fix":"Use db hostname instead of localhost","evidence":"Database connection established."},
    {"id":3,"problem":"React state not updating after array mutation",
     "cause":"Array mutated in place","fix":"Create new array using spread syntax","evidence":"UI rerendered."},
    {"id":4,"problem":"Groq API 403 access denied",
     "cause":"VPN network blocked","fix":"Disconnect VPN, use permitted network","evidence":"Provider request succeeded."},
]
CASES=[
    ("JWT authentication 401",[],[1]),
    ("Authorization header Bearer",[],[1]),
    ("What was the fix?",[{"role":"user","content":"JWT authentication 401"}],[1]),
    ("Docker hostname PostgreSQL",[],[2]),
    ("React array mutation",[],[3]),
    ("Groq VPN access denied",[],[4]),
    ("JWT authentication and Groq VPN",[],[1,4]),
    ("Explain binary search in C++",[],[]),
    ("How to bake banana bread",[],[]),
    ("Why is entry forbidden for the secured resource?",[],[1]),
]

def evaluate(semantic=False):
    vectors=None
    if semantic:
        from memory import model,artifact_text
        encoder=model()
        vectors=encoder.encode([artifact_text(a) for a in ARTIFACTS],normalize_embeddings=True)
    rows=[];precisions=[];recalls=[];reciprocal=[];negative=[]
    for question,history,expected in CASES:
        query=retrieval_query(question,history)
        candidates=[dict(a) for a in ARTIFACTS]
        if vectors is not None:
            q=encoder.encode(query,normalize_embeddings=True)
            for a,v in zip(candidates,vectors):a["semantic"]=float(q@v)
        got=[a["id"] for a in rank(query,candidates)]
        hits=set(got)&set(expected)
        if expected:
            precisions.append(len(hits)/max(1,len(got)))
            recalls.append(len(hits)/len(expected))
            reciprocal.append(next((1/(i+1) for i,x in enumerate(got) if x in expected),0))
        else:negative.append(bool(got))
        rows.append({"question":question,"expected":expected,"retrieved":got,
                     "exact_set_match":set(got)==set(expected)})
    mean=lambda values:round(sum(values)/max(1,len(values)),4)
    return {"mode":"hybrid local embeddings" if semantic else "lexical only",
            "dataset":"synthetic fixtures; not live chats or answer correctness",
            "limit":5,"cases":len(rows),"precision_at_5":mean(precisions),
            "recall_at_5":mean(recalls),"mrr":mean(reciprocal),
            "unrelated_false_positive_rate":mean(negative),
            "exact_set_matches":sum(r["exact_set_match"] for r in rows),"results":rows}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--semantic",action="store_true",help="Use local embedding model; may require an initial model download.")
    args=parser.parse_args()
    print(json.dumps(evaluate(args.semantic),indent=2))
