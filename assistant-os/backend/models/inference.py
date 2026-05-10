"""
models/inference.py
===================
Runs text generation using the loaded LLM.

WHY SEPARATE FROM LOADER:
  llm_loader.py = "get the engine running" (done once)
  inference.py  = "drive the car" (done per request)

  This separation means:
    - You can test inference logic without touching the loader
    - You can swap inference strategies (greedy, beam search, sampling)
      without changing how the model loads
    - Clear responsibility: loader owns the model object,
      inference owns the generation logic

HOW TEXT GENERATION WORKS (simplified):
  1. Tokenize: "Hello" → [15043]
  2. Feed tokens into transformer → get logits (probability distribution over vocab)
  3. Sample next token from distribution → e.g., 306 ("I")
  4. Append to sequence, repeat from step 2
  5. Stop when: EOS token generated OR max_new_tokens reached
  6. Decode: [15043, 306, 626, ...] → "Hello I am..."

CHAT TEMPLATE:
  Modern chat models expect a specific format, not raw text.
  TinyLlama uses the ChatML format:
    <|system|>You are a helpful assistant.</s>
    <|user|>Hello!</s>
    <|assistant|>

  apply_chat_template() handles this automatically.
  Different models use different templates — transformers handles all of them.

GENERATION PARAMETERS EXPLAINED:
  max_new_tokens: Hard limit on response length. Prevents infinite generation.
  temperature:    Controls randomness. Lower = more focused. Higher = more creative.
  top_p:          Nucleus sampling. Only sample from top-p probability mass.
  do_sample:      True = use temperature/top_p. False = greedy (always pick highest prob).
  repetition_penalty: Penalizes repeating the same tokens. Helps avoid loops.
"""

import time
from typing import Dict, Generator, List, Optional

import torch

from config.settings import settings
from debug.logger import debug_logger, console_log
from models.llm_loader import model_loader


class LLMInference:
    """
    Handles text generation for the assistant.

    MAIN METHODS:
      generate(messages) → full response string
      generate_stream(messages) → generator yielding response tokens one by one

    MESSAGES FORMAT:
      List of dicts with "role" and "content":
        [
          {"role": "system", "content": "You are a helpful assistant."},
          {"role": "user", "content": "What is Python?"},
          {"role": "assistant", "content": "Python is a programming language..."},
          {"role": "user", "content": "Give me an example."},
        ]
      This is the standard OpenAI-compatible chat format.
      Most HuggingFace chat models accept this format.
    """

    def generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
    ) -> str:
        """
        Generate a complete response for the given conversation.

        Args:
            messages: List of {"role": ..., "content": ...} dicts
            max_new_tokens: Override settings default
            temperature: Override settings default
            top_p: Override settings default

        Returns:
            The assistant's response as a plain string.

        WHAT HAPPENS INTERNALLY:
          1. Get model + tokenizer from loader
          2. Apply chat template → formatted prompt string
          3. Tokenize prompt → input_ids tensor
          4. Run model.generate() → output_ids tensor
          5. Slice off the input tokens (we only want new tokens)
          6. Decode output_ids → response string
          7. Clean up whitespace
        """
        start_time = time.time()

        # Use settings defaults if not overridden
        max_new_tokens = max_new_tokens or settings.llm.max_new_tokens
        temperature = temperature or settings.llm.temperature
        top_p = top_p or settings.llm.top_p

        try:
            model, tokenizer = model_loader.get_model_and_tokenizer()

            # ── Step 1: Apply chat template ─────────────────────────────
            # This converts the messages list into the model's expected format.
            # tokenize=False means we get a string back, not token IDs yet.
            # add_generation_prompt=True appends the "<|assistant|>" prefix
            # so the model knows it should generate the assistant's turn.
            prompt_text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )

            debug_logger.log_final_prompt(prompt_text)
            console_log.debug(f"Prompt length: {len(prompt_text)} chars")

            # ── Step 2: Tokenize ────────────────────────────────────────
            # return_tensors="pt" → PyTorch tensors (needed for model input)
            # padding=True → pad to same length if batching (not needed here but good practice)
            # truncation=True → truncate if prompt exceeds model's max context length
            inputs = tokenizer(
                prompt_text,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=2048,  # TinyLlama's context window
            )

            # Move input tensors to the same device as the model
            device = next(model.parameters()).device
            input_ids = inputs["input_ids"].to(device)
            attention_mask = inputs["attention_mask"].to(device)

            input_token_count = input_ids.shape[1]
            console_log.debug(f"Input tokens: {input_token_count}")

            # ── Step 3: Generate ────────────────────────────────────────
            # torch.no_grad() disables gradient computation.
            # We don't need gradients for inference (only for training).
            # This saves memory and speeds up generation.
            with torch.no_grad():
                output_ids = model.generate(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    do_sample=True,          # Use temperature/top_p sampling
                    repetition_penalty=1.1,  # Slightly penalize repetition
                    pad_token_id=tokenizer.pad_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )

            # ── Step 4: Extract only new tokens ────────────────────────
            # output_ids contains: [input_tokens] + [new_tokens]
            # We slice off the input tokens to get only the response.
            new_token_ids = output_ids[0][input_token_count:]
            output_token_count = len(new_token_ids)
            console_log.debug(f"Output tokens: {output_token_count}")

            # ── Step 5: Decode to text ──────────────────────────────────
            # skip_special_tokens=True removes <|endoftext|>, <s>, </s>, etc.
            response = tokenizer.decode(
                new_token_ids,
                skip_special_tokens=True,
            ).strip()

            # ── Step 6: Log and return ──────────────────────────────────
            duration_ms = (time.time() - start_time) * 1000
            debug_logger.log_response(response, duration_ms)

            tokens_per_sec = output_token_count / (duration_ms / 1000)
            console_log.info(f"Generation speed: {tokens_per_sec:.1f} tokens/sec")

            return response

        except Exception as e:
            error_msg = f"Inference error: {str(e)}"
            debug_logger.log_error(error_msg)
            console_log.error(error_msg, exc_info=True)
            raise

    def build_messages(
        self,
        user_message: str,
        conversation_history: Optional[List[Dict]] = None,
        system_prompt: Optional[str] = None,
        rag_context: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """
        Assembles the messages list for the LLM.

        This is where all context comes together:
          - System prompt (who the assistant is)
          - RAG context (retrieved document chunks)
          - Conversation history (prior turns)
          - Current user message

        WHY THIS ORDER MATTERS:
          The LLM reads messages top to bottom.
          System prompt first = sets the tone for everything.
          RAG context in system = always available as background knowledge.
          History = gives conversational context.
          User message last = what to respond to right now.

        Args:
            user_message: The current user input
            conversation_history: List of prior {"role", "content"} turns
            system_prompt: Override the default system prompt
            rag_context: Retrieved document text to inject as context

        Returns:
            Complete messages list ready for generate()
        """
        messages = []

        # ── System prompt ───────────────────────────────────────────────
        base_system = system_prompt or settings.assistant.system_prompt

        # If we have RAG context, append it to the system prompt
        # This tells the LLM: "use this information to answer"
        if rag_context:
            full_system = (
                f"{base_system}\n\n"
                f"Use the following context from the knowledge base to help answer:\n\n"
                f"---\n{rag_context}\n---\n\n"
                f"If the context doesn't contain relevant information, "
                f"answer from your general knowledge and say so."
            )
        else:
            full_system = base_system

        messages.append({"role": "system", "content": full_system})
        debug_logger.log_system_prompt(full_system)

        # ── Conversation history ────────────────────────────────────────
        if conversation_history:
            # Limit to last N turns to stay within context window
            max_turns = settings.assistant.max_context_turns
            recent_history = conversation_history[-(max_turns * 2):]  # *2 for user+assistant pairs
            messages.extend(recent_history)
            debug_logger.log_conversation_history(recent_history)

        # ── Current user message ────────────────────────────────────────
        messages.append({"role": "user", "content": user_message})

        return messages


# ─────────────────────────────────────────────
# Singleton instance
# ─────────────────────────────────────────────
llm_inference = LLMInference()
