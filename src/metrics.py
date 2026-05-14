from editdistance import eval as editdistance


def cer(reference: str, hypothesis: str) -> float:
    """Character Error Rate (0.0 to 1.0).

    Lower is better. 0.0 = perfect, 1.0 = completely wrong.
    """
    if not reference:
        return 0.0 if not hypothesis else 1.0

    distance = editdistance(reference, hypothesis)
    return distance / len(reference)


def wer(reference: str, hypothesis: str) -> float:
    """Word Error Rate (0.0 to 1.0).

    Lower is better. Splits on whitespace, compares word sequences.
    """
    ref_words = reference.split()
    hyp_words = hypothesis.split()

    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    distance = editdistance(ref_words, hyp_words)
    return distance / len(ref_words)


def batch_cer(references: list[str], hypotheses: list[str]) -> float:
    """Average CER across multiple samples."""
    if not references:
        return 0.0
    return sum(cer(r, h) for r, h in zip(references, hypotheses)) / len(references)


def batch_wer(references: list[str], hypotheses: list[str]) -> float:
    """Average WER across multiple samples."""
    if not references:
        return 0.0
    return sum(wer(r, h) for r, h in zip(references, hypotheses)) / len(references)
