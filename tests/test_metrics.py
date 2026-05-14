import pytest
from src.metrics import cer, wer, batch_cer, batch_wer


class TestCER:
    def test_perfect_match(self):
        assert cer("hello", "hello") == 0.0

    def test_complete_mismatch(self):
        assert cer("hello", "world") > 0.9

    def test_single_character_error(self):
        assert cer("hello", "hallo") == pytest.approx(1 / 5)

    def test_empty_reference(self):
        assert cer("", "") == 0.0
        assert cer("", "hello") == 1.0

    def test_insertion(self):
        assert cer("cat", "cart") == pytest.approx(1 / 3)

    def test_deletion(self):
        assert cer("cart", "cat") == pytest.approx(1 / 4)

    def test_substitution(self):
        assert cer("cat", "bat") == pytest.approx(1 / 3)


class TestWER:
    def test_perfect_match(self):
        assert wer("hello world", "hello world") == 0.0

    def test_single_word_error(self):
        assert wer("hello world", "hello there") == pytest.approx(1 / 2)

    def test_empty_reference(self):
        assert wer("", "") == 0.0
        assert wer("", "hello world") == 1.0

    def test_word_insertion(self):
        assert wer("hello world", "hello beautiful world") == pytest.approx(1 / 2)

    def test_word_deletion(self):
        assert wer("hello beautiful world", "hello world") == pytest.approx(1 / 3)

    def test_word_substitution(self):
        assert wer("hello world", "goodbye world") == pytest.approx(1 / 2)

    def test_multiword(self):
        ref = "the quick brown fox"
        hyp = "the fast brown fox"
        assert wer(ref, hyp) == pytest.approx(1 / 4)


class TestBatchMetrics:
    def test_batch_cer(self):
        refs = ["hello", "world", "test"]
        hyps = ["hello", "world", "best"]
        avg = batch_cer(refs, hyps)
        expected = (0.0 + 0.0 + 1/4) / 3
        assert avg == pytest.approx(expected)

    def test_batch_wer(self):
        refs = ["hello world", "good morning", "test case"]
        hyps = ["hello world", "good morning", "test case"]
        assert batch_wer(refs, hyps) == 0.0

    def test_batch_empty(self):
        assert batch_cer([], []) == 0.0
        assert batch_wer([], []) == 0.0


class TestRealWorldExamples:
    def test_ocr_correction_1(self):
        ocr = "tne quick brown fox"
        corrected = "the quick brown fox"
        # 1 character error out of 19
        assert cer(ocr, corrected) == pytest.approx(1 / 19)

    def test_ocr_correction_2(self):
        ocr = "the quicl brown fox"
        corrected = "the quick brown fox"
        assert cer(ocr, corrected) == pytest.approx(1 / 19)

    def test_degraded_handwriting(self):
        ocr = "handwritt en text"
        corrected = "handwritten text"
        # 1 extra space + 1 missing letter = 2 edits out of 17
        assert cer(ocr, corrected) == pytest.approx(2 / 17)
