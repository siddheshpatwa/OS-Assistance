"""
rag/chunking/text_chunker.py
=============================
Splits large documents into smaller overlapping chunks for embedding.

WHY CHUNKING IS NECESSARY:
  1. LLMs have a context window limit (e.g., 2048 tokens for TinyLlama).
     We can't feed a 100-page PDF into the prompt.

  2. Embedding models also have limits (~512 tokens for all-MiniLM-L6-v2).
     Embedding a full document as one vector loses fine-grained meaning.

  3. Smaller chunks = more precise retrieval.
     If you ask "what is the refund policy?", you want the 2 paragraphs
     about refunds, not the entire 50-page document.

WHY OVERLAP:
  Without overlap:
    Chunk 1: "...the refund policy states that customers must..."
    Chunk 2: "...submit a request within 30 days of purchase..."

  The sentence is split across chunks. Neither chunk alone makes sense.

  With 200-char overlap:
    Chunk 1: "...the refund policy states that customers must submit a request..."
    Chunk 2: "...customers must submit a request within 30 days of purchase..."

  Both chunks contain the complete thought.

CHUNKING STRATEGY:
  We use a simple but effective approach:
  1. Try to split on paragraph boundaries (\n\n) first
  2. If a paragraph is too long, split on sentence boundaries (. ! ?)
  3. If still too long, split on word boundaries
  4. Hard split as last resort

  This preserves semantic coherence better than naive character splitting.
"""

import re
from typing import List, Dict, Any

from config.settings import settings
from debug.logger import console_log


class TextChunker:
    """
    Splits text into overlapping chunks suitable for embedding.

    CHUNK STRUCTURE:
      Each chunk is a dict:
      {
        "text": "the chunk text...",
        "chunk_id": "doc_abc123_chunk_0",
        "chunk_index": 0,
        "start_char": 0,
        "end_char": 1000,
        "metadata": { ...from original document... }
      }
    """

    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None,
    ):
        self.chunk_size = chunk_size or settings.rag.chunk_size
        self.chunk_overlap = chunk_overlap or settings.rag.chunk_overlap

    def chunk_document(
        self,
        document: Dict[str, Any],
        doc_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Split a loaded document into chunks.

        Args:
            document: Output from DocumentLoader.load() — has "text" and "metadata"
            doc_id: Unique ID for this document (used in chunk IDs)

        Returns:
            List of chunk dicts, each with text + metadata + position info
        """
        text = document["text"]
        metadata = document["metadata"]

        if not text.strip():
            console_log.warning(f"Document {doc_id} has no text content")
            return []

        # Split text into raw chunks
        raw_chunks = self._split_text(text)

        # Build chunk objects with metadata
        chunks = []
        char_pos = 0

        for i, chunk_text in enumerate(raw_chunks):
            # Find where this chunk starts in the original text
            # (approximate — overlap makes exact tracking complex)
            start_char = text.find(chunk_text[:50], max(0, char_pos - 50))
            if start_char == -1:
                start_char = char_pos
            end_char = start_char + len(chunk_text)
            char_pos = end_char - self.chunk_overlap

            chunks.append({
                "text": chunk_text.strip(),
                "chunk_id": f"{doc_id}_chunk_{i}",
                "chunk_index": i,
                "doc_id": doc_id,
                "start_char": start_char,
                "end_char": end_char,
                "metadata": {
                    **metadata,
                    "chunk_index": i,
                    "total_chunks": len(raw_chunks),
                },
            })

        console_log.info(
            f"Chunked '{metadata.get('filename', doc_id)}': "
            f"{len(text)} chars → {len(chunks)} chunks "
            f"(size={self.chunk_size}, overlap={self.chunk_overlap})"
        )

        return chunks

    def _split_text(self, text: str) -> List[str]:
        """
        Core splitting algorithm.

        ALGORITHM:
          1. Split on double newlines (paragraph boundaries)
          2. Merge small paragraphs together until chunk_size is reached
          3. When a paragraph is too big, split it further on sentences
          4. Apply overlap between consecutive chunks

        This is a greedy approach: fill each chunk as much as possible
        before starting a new one.
        """
        # Step 1: Split into paragraphs
        paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]

        # Step 2: Further split long paragraphs into sentences
        segments = []
        for para in paragraphs:
            if len(para) <= self.chunk_size:
                segments.append(para)
            else:
                # Split on sentence boundaries
                sentences = self._split_sentences(para)
                segments.extend(sentences)

        # Step 3: Merge segments into chunks with overlap
        chunks = self._merge_into_chunks(segments)

        return chunks

    def _split_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences.
        Uses regex to find sentence boundaries: . ! ? followed by space + capital.
        """
        # Split on sentence-ending punctuation followed by whitespace
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
        return [s.strip() for s in sentences if s.strip()]

    def _merge_into_chunks(self, segments: List[str]) -> List[str]:
        """
        Merge segments into chunks of approximately chunk_size characters,
        with chunk_overlap characters of overlap between consecutive chunks.

        OVERLAP IMPLEMENTATION:
          When we start a new chunk, we include the last `overlap` characters
          from the previous chunk. This is done by tracking an "overlap buffer".
        """
        if not segments:
            return []

        chunks = []
        current_chunk = ""
        overlap_buffer = ""

        for segment in segments:
            # Would adding this segment exceed chunk_size?
            test_chunk = (overlap_buffer + " " + current_chunk + " " + segment).strip()

            if len(test_chunk) <= self.chunk_size:
                # Fits — add to current chunk
                if current_chunk:
                    current_chunk = current_chunk + " " + segment
                else:
                    current_chunk = overlap_buffer + " " + segment if overlap_buffer else segment
                current_chunk = current_chunk.strip()
            else:
                # Doesn't fit — save current chunk and start new one
                if current_chunk:
                    chunks.append(current_chunk)
                    # Create overlap: take last chunk_overlap chars as start of next chunk
                    overlap_buffer = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else current_chunk
                    # Start new chunk with overlap + new segment
                    current_chunk = (overlap_buffer + " " + segment).strip()
                else:
                    # Single segment is larger than chunk_size — hard split it
                    hard_chunks = self._hard_split(segment)
                    chunks.extend(hard_chunks[:-1])
                    current_chunk = hard_chunks[-1] if hard_chunks else ""
                    overlap_buffer = current_chunk[-self.chunk_overlap:] if current_chunk else ""

        # Don't forget the last chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        return [c for c in chunks if c.strip()]

    def _hard_split(self, text: str) -> List[str]:
        """
        Last resort: split text at word boundaries every chunk_size characters.
        Used when a single segment is larger than chunk_size.
        """
        chunks = []
        words = text.split()
        current = []
        current_len = 0

        for word in words:
            if current_len + len(word) + 1 > self.chunk_size and current:
                chunks.append(" ".join(current))
                # Keep overlap words for next chunk
                overlap_words = []
                overlap_len = 0
                for w in reversed(current):
                    if overlap_len + len(w) < self.chunk_overlap:
                        overlap_words.insert(0, w)
                        overlap_len += len(w) + 1
                    else:
                        break
                current = overlap_words + [word]
                current_len = sum(len(w) + 1 for w in current)
            else:
                current.append(word)
                current_len += len(word) + 1

        if current:
            chunks.append(" ".join(current))

        return chunks


# Singleton
text_chunker = TextChunker()
