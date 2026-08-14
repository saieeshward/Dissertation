"""Parent-side independent check of A1's headline claim.

A1 asserts: naive Y-sort vs the EMBEDDED Transkribus readingOrder, over the 16
two-column pages of the reported corpus, is ~9.597 -- i.e. WORSE than the 8.46
published heuristic figure, which inverts the argument at evaluation.tex:51.

Recomputed here from scratch using the repo's own loader + metric.
"""
import sys, json, statistics as st, collections
from pathlib import Path

root = Path('.').resolve()
sys.path.insert(0, str(root))

from src.layout_engine import load_transcription, find_image
from src.metrics import reading_order_ard

corpus = root / 'REAM_EESH' / 'test-documents'
vc = json.load(open('tests/gold/verified_columns.json'))
pages = [k for k in vc if not k.startswith('_')]

by_doc = collections.defaultdict(list)
by_cat = collections.defaultdict(list)

for k in sorted(pages):
    xml = corpus / k
    img = find_image(xml)
    lines, _ = load_transcription(str(xml), str(img) if img else None)
    for i, l in enumerate(lines):
        l['_id'] = i
    ro = sorted([(l['_ro_index'], l['_id'])
                 for l in lines if l.get('_ro_index') is not None])
    gt = [i for _, i in ro]
    if not gt:
        print('  no embedded readingOrder:', k)
        continue
    naive = [l['_id'] for l in sorted(lines, key=lambda l: l['sort_y'])]
    ard = reading_order_ard(gt, naive)
    cat = k.split('/')[0]
    doc = k.split('/')[1]
    by_doc[doc].append(ard)
    by_cat[cat].append(ard)

print('NAIVE Y-SORT scored against the EMBEDDED Transkribus readingOrder')
print('=' * 62)
for cat in sorted(by_cat):
    v = by_cat[cat]
    print(f'  {cat:14s} n={len(v):3d}  mean={st.mean(v):8.3f}')
print()
for doc in sorted(by_doc):
    v = by_doc[doc]
    print(f'  {doc[:36]:38s} n={len(v):3d}  mean={st.mean(v):8.3f}')

two = by_cat.get('two-column', [])
if two:
    m = st.mean(two)
    print()
    print(f'TWO-COLUMN mean = {m:.3f}  (n={len(two)})')
    print(f'manuscript evaluation.tex:51 claims "approximately 1.0"')
    print(f'published heuristic figure (Wang et al. 2021) = 8.46')
    print(f'VERDICT: computed {m:.3f} is '
          f'{"WORSE (higher) than" if m > 8.46 else "better than"} 8.46 '
          f'-> argument as written is {"INVERTED" if m > 8.46 else "intact"}')
