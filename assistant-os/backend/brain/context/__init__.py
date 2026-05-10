# brain/context/
# Manages the context window: assembles the final prompt from
# - system instructions
# - retrieved RAG chunks
# - conversation history
# - user message
# Keeps total token count within model limits.
