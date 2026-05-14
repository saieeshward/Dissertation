import base64
from tenacity import retry, stop_after_attempt, wait_exponential
import ollama
from .protocol import EngineProtocol, AnalysisResult


class LLMAdapter(EngineProtocol):
    """Local multimodal LLM adapter for line-level transcription correction.

    Uses Ollama to run Llama 3.2 Vision locally.
    No API keys needed — all inference runs on your machine.
    """

    def __init__(self, model: str = "llama2:13b-vision", ollama_host: str = "http://localhost:11434"):
        self.model = model
        self.ollama_host = ollama_host
        self.client = ollama.Client(host=ollama_host)
        self._validate_connection()

    def _validate_connection(self):
        try:
            self.client.show(self.model)
        except Exception as e:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.ollama_host} with model {self.model}. "
                f"Run: ollama pull {self.model} && ollama serve"
            ) from e

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def analyze(self, input_data: bytes | str, ocr_text: str = "", context: str = "") -> AnalysisResult:
        """Send line image + OCR text to local LLM for correction.

        Args:
            input_data: Line image path (str) or bytes
            ocr_text: Original OCR output to correct
            context: Neighboring lines for context (optional)

        Returns:
            AnalysisResult with corrected text + confidence
        """
        try:
            image_b64 = self._encode_image(input_data)

            prompt = self._build_prompt(ocr_text, context)

            response = self.client.generate(
                model=self.model,
                prompt=prompt,
                images=[image_b64],
                stream=False,
            )

            corrected_text = response.get("response", "").strip()
            confidence = self._estimate_confidence(ocr_text, corrected_text)

            return AnalysisResult(
                success=True,
                regions=[],
                raw_output={
                    "corrected_text": corrected_text,
                    "confidence": confidence,
                    "model": self.model,
                }
            )
        except Exception as e:
            return AnalysisResult(success=False, regions=[], error=str(e))

    def _encode_image(self, input_data: bytes | str) -> str:
        """Encode image as base64 for Ollama."""
        if isinstance(input_data, str):
            with open(input_data, "rb") as f:
                image_bytes = f.read()
        else:
            image_bytes = input_data
        return base64.b64encode(image_bytes).decode("utf-8")

    def _build_prompt(self, ocr_text: str, context: str = "") -> str:
        """Build transcription correction prompt."""
        prompt = f"""You are an expert historical document transcriber.
Examine the handwritten/printed text in the image and provide the correct transcription.

Current OCR output: {ocr_text}

Task: Compare the image to the OCR text and output ONLY the corrected text, nothing else.
If OCR is correct, output it unchanged.
If degraded or incorrect, provide the accurate reading.

Output format: CORRECTED_TEXT: [your transcription]
"""
        if context:
            prompt += f"\nContext (neighboring lines):\n{context}\n"
        return prompt

    def _estimate_confidence(self, original: str, corrected: str) -> float:
        """Rough confidence estimate based on similarity."""
        if original == corrected:
            return 0.95
        if len(corrected) == 0:
            return 0.0
        # Simple heuristic: more changes = lower confidence
        changes = sum(1 for a, b in zip(original, corrected) if a != b)
        confidence = max(0.5, 1.0 - (changes / max(len(original), len(corrected))))
        return round(confidence, 3)

    def validate(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            self.client.show(self.model)
            return True
        except Exception:
            return False

    @property
    def name(self) -> str:
        return f"llm-ollama-{self.model.replace(':', '-')}"

    @property
    def version(self) -> str:
        return "0.1.0"
