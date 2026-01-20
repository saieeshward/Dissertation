# Literature Review Summary

This document summarizes the key references used in the dissertation research plan.

## Academic Citations

### 1. Transkribus Platform (Muehlberger et al., 2019)
**Why Check It:** This is the baseline platform currently used by the Virtual Treasury.
**Relevance:** It documents the standard "black box" HTR engine. We cite this to explain exactly what "broken" layout analysis looks like and to define the problem we are solving. It represents the "Old Guard" of HTR.

### 2. Kraken (Kiessling, 2019)
**Why Check It:** The leading open-source alternative to Transkribus.
**Relevance:** Unlike Transkribus, Kraken allows for "trainable" layout analysis. We check this to see if an off-the-shelf open-source model could solve our problem (Spoiler: it usually can't handle complex Irish history layouts without massive retraining).

### 3. PyLaia (Puigcerver, 2017)
**Why Check It:** The deep learning backbone (CNN/LSTM) for many modern HTR tools.
**Relevance:** This paper proves that you don't need complex 2D image processing for text recognition—1D sequences work well. It frames our "baseline" technical understanding of how HTR models actually "read" text lines.

### 4. Document Layout Analysis Survey (Binmakhashen & Mahmoud, 2019)
**Why Check It:** The "Bible" of layout analysis techniques.
**Relevance:** It lists every major geometric algorithm (XY-Cut, Voronoi Diagrams, Smearing). We use this to select the specific geometric heuristics (Projection Profiles) we implement in our Python engine.

### 5. VARD 2 (Baron & Rayson, 2008)
**Why Check It:** The original tool for historical spelling variation.
**Relevance:** Established the precedent that "post-processing" is a valid research field. Even though it's old, it validates our approach of "fix it after OCR" rather than "retrain the OCR engine."

### 6. CalamariOCR (Wick et al., 2018)
**Why Check It:** A modern TensorFlow-based OCR engine.
**Relevance:** Useful for understanding how modern engines handle line segmentation during the training phase. It helps us speak the language of "Deep Learning" in the report.

### 7. Tesseract (Smith, 2007)
**Why Check It:** The standard for *printed* text OCR.
**Relevance:** Our dataset has some printed multi-column documents. Tesseract is the baseline for those. If our commercial pipeline beats Tesseract on printed columns, that's a huge win.

---

## AI & Transformer Citations

### 8. TrOCR (Li et al., 2023)
**Why Check It:** Microsoft's Transformer-based OCR.
**Relevance:** It treats image-to-text as a translation problem. This is critical justification for why we are using LLMs (Transformers) to "translate" bad OCR into good text.

### 9. LayoutLM (Xu et al., 2020)
**Why Check It:** The first model to understand text AND layout position simultaneously.
**Relevance:** We cite this to show we know the "cutting edge." Ideally, we would fine-tune a model like this to "verify" our reading order automatically in the future.

### 10. Qwen-VL (Bai et al., 2023)
**Why Check It:** A state-of-the-art Vision-Language Model.
**Relevance:** Demonstrates the ability of modern AI to "see" a page and describe its layout. This is the competitor to our geometric approach—can a massive AI just "guess" the layout?

### 11. Llama 3 (Dubey et al., 2024)
**Why Check It:** The leading open-weights LLM.
**Relevance:** This is our workhorse for "Context-Aware Correction." We cite it to validate using a general-purpose LLM to fix domain-specific spelling errors by using sentence context.

### 12. Attention is All You Need (Vaswani et al., 2017)
**Why Check It:** The birth of the Transformer.
**Relevance:** Mandatory citation when discussing any modern AI. It explains the "mechanism" (Self-Attention) that allows our LLM to look at the whole sentence to fix one word.

### 13. Deep Learning for Historical Docs (Davis et al., 2019)
**Why Check It:** A survey specifically for *history* + *AI*.
**Relevance:** Proves that historical documents are "special" (degraded, weird fonts) and require special handling, not just generic OCR.

### 14. Lambert (Garncarek et al., 2020)
**Why Check It:** A lightweight alternative to LayoutLM.
**Relevance:** Shows we considered multiple architectures, not just the most famous one. Good for academic rigor.

---

## Commercial Industry References

### 15. OCREX (Brendan Woods)
**Context:** Founded by Brendan Woods in Dublin.
**Relevance:** A prime example of a successful commercial OCR product in the Fintech space. Validates that specialized OCR pipelines have real market value.

### 16. Aglatech14 (Valeria Premoli, Olga Blasco)
**Context:** Specialized in patent documents and multi-language recognition.
**Relevance:** Similar to our problem (complex patent layouts are like historical layouts), they built a proprietary niche solution.

### 17. Iconic Translation Machines (Páraic Sheridan)
**Context:** Machine Translation for complex data.
**Relevance:** Shows the commercial viability of "Translation" tech (like our LLM correction) applied to complex enterprise data.
