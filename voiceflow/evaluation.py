import re

def words(text): return re.findall(r"\w+(?:'\w+)?",text.lower())

def wer(reference,hypothesis):
    """Word-level Levenshtein distance with case and punctuation normalization."""
    a,b=words(reference),words(hypothesis)
    if not a: raise ValueError('Reference must contain at least one word')
    previous=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        current=[i]
        for j,y in enumerate(b,1): current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(x!=y)))
        previous=current
    return {'reference_words':len(a),'hypothesis_words':len(b),'edits':previous[-1],'wer':previous[-1]/len(a)}
