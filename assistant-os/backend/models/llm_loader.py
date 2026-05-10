"""
models/llm_loader.py
====================
Loads the local LLM into memory at startup.

WHY SEPARATE FROM INFERENCE:
  Loading a model is expensive — it reads gigabytes from disk into RAM.
  We do it ONCE when the server starts, then keep the model in memory.
  Inference (generating text) uses the already-loaded model.

  If we loaded the model on every request:
    - First request: 10-30 seconds (loading)
    - Every request: 10-30 seconds (loading again)

  With this approach:
    - Server startup: 10-30 seconds (loading once)
    - Every request: 1-5 seconds (just inference)

HOW HUGGINGFACE TRANSFORMERS WORKS:
  1. AutoTokenizer: converts text → token IDs (numbers the model understands)
  2. AutoModelForCausalLM: the actual neural network that predicts next tokens
  3. pipeline(): wraps both into a simple text-generation interface

  Text flow:
    "Hello" → tokenizer → [15043] → model → [306, 626, ...] → tokenizer → "I am..."

MODEL STORAGE:
  HuggingFace downloads models to ~/.cache/huggingface/hub/ on first run.
  Subsequent runs load from cache — no internet needed after first download.
  TinyLlama is ~2GB download.

DEBUGGING COMMON ISSUES:
  - "CUDA out of memory": Switch device to "cpu" in settings.py
  - "Model not found": Check model_name spelling, needs internet for first download
  - Slow loading: Normal for first run. Check ~/.cache/huggingface/ for cached files.
  - "trust_remote_code" error: Some models need trust_remote_code=True (Qwen, etc.)
"""

import time
from typing import Optional, Tuple

import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    PreTrainedModel,
    PreTrainedTokenizer,
)

from config.settings import settings
from debug.logger import console_log


class ModelLoader:
    """
    Manages loading and accessing the local LLM.

    USAGE:
        loader = ModelLoader()
        loader.load()  # Call once at startup
        model, tokenizer = loader.get_model_and_tokenizer()

    STATE:
        _model: the loaded neural network (None until load() is called)
        _tokenizer: the loaded tokenizer (None until load() is called)
        _is_loaded: flag to prevent double-loading
    """

    def __init__(self):
        self._model: Optional[PreTrainedModel] = None
        self._tokenizer: Optional[PreTrainedTokenizer] = None
        self._is_loaded: bool = False
        self._model_name: str = settings.llm.model_name

    def load(self) -> None:
        """
        Load the model and tokenizer into memory.

        WHAT HAPPENS STEP BY STEP:
          1. Check if already loaded (skip if yes)
          2. Determine device (cpu/cuda/mps)
          3. Build quantization config if 8-bit mode enabled
          4. Load tokenizer from HuggingFace
          5. Load model weights
          6. Move model to target device
          7. Set model to eval mode (disables dropout, etc.)
          8. Log success with memory usage
        """
        if self._is_loaded:
            console_log.info(f"Model already loaded: {self._model_name}")
            return

        console_log.info(f"Loading model: {self._model_name}")
        console_log.info(f"Device: {settings.llm.device}")
        start_time = time.time()

        # ── Step 1: Determine torch dtype ──────────────────────────────
        # float16 is faster on GPU but can cause NaN issues on CPU
        # float32 is safe on CPU
        if settings.llm.use_fp16 and settings.llm.device != "cpu":
            torch_dtype = torch.float16
            console_log.info("Using float16 (half precision)")
        else:
            torch_dtype = torch.float32
            console_log.info("Using float32 (full precision)")

        # ── Step 2: Quantization config (optional) ─────────────────────
        # 8-bit quantization reduces model size by ~50% with small quality loss
        # Requires: pip install bitsandbytes
        # Only works on CUDA (GPU)
        quantization_config = None
        if settings.llm.load_in_8bit:
            if settings.llm.device == "cpu":
                console_log.warning(
                    "8-bit quantization requires CUDA GPU. Ignoring load_in_8bit=True."
                )
            else:
                quantization_config = BitsAndBytesConfig(load_in_8bit=True)
                console_log.info("8-bit quantization enabled")

        # ── Step 3: Load tokenizer ──────────────────────────────────────
        # The tokenizer converts text ↔ token IDs
        # use_fast=True uses the Rust-based fast tokenizer (much faster)
        console_log.info("Loading tokenizer...")
        self._tokenizer = AutoTokenizer.from_pretrained(
            self._model_name,
            use_fast=True,
        )

        # Some models don't have a pad token — use eos_token as fallback
        # This prevents warnings during batch generation
        if self._tokenizer.pad_token is None:
            self._tokenizer.pad_token = self._tokenizer.eos_token
            console_log.debug("Set pad_token = eos_token")

        # ── Step 4: Load model weights ──────────────────────────────────
        console_log.info("Loading model weights (this may take 30-60 seconds)...")

        load_kwargs = {
            "torch_dtype": torch_dtype,
            "low_cpu_mem_usage": True,  # Load weights incrementally, saves peak RAM
        }

        if quantization_config:
            load_kwargs["quantization_config"] = quantization_config
        else:
            # Only set device_map when not using quantization
            # "auto" lets transformers decide how to split across devices
            load_kwargs["device_map"] = settings.llm.device

        self._model = AutoModelForCausalLM.from_pretrained(
            self._model_name,
            **load_kwargs
        )

        # ── Step 5: Set eval mode ───────────────────────────────────────
        # eval() disables:
        #   - Dropout (random neuron deactivation used during training)
        #   - BatchNorm running stats updates
        # This makes inference deterministic and slightly faster
        self._model.eval()

        # ── Step 6: Log success ─────────────────────────────────────────
        elapsed = time.time() - start_time
        self._is_loaded = True

        # Report memory usage if on CUDA
        if settings.llm.device == "cuda" and torch.cuda.is_available():
            mem_gb = torch.cuda.memory_allocated() / 1e9
            console_log.info(f"GPU memory used: {mem_gb:.2f} GB")

        console_log.info(
            f"Model loaded successfully in {elapsed:.1f}s: {self._model_name}"
        )

    def get_model_and_tokenizer(
        self,
    ) -> Tuple[PreTrainedModel, PreTrainedTokenizer]:
        """
        Returns the loaded model and tokenizer.
        Raises RuntimeError if load() hasn't been called yet.
        """
        if not self._is_loaded:
            raise RuntimeError(
                "Model not loaded. Call ModelLoader.load() first. "
                "This should happen automatically at server startup."
            )
        return self._model, self._tokenizer

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    @property
    def model_name(self) -> str:
        return self._model_name


# ─────────────────────────────────────────────
# Singleton instance
# Import this everywhere you need the model:
#   from models.llm_loader import model_loader
# ─────────────────────────────────────────────
model_loader = ModelLoader()
