"""
Document chunking implementation with configurable strategies.
"""
import re
import tiktoken
from typing import List, Optional
import logging

from .models import DocumentContent, DocumentChunk, ChunkingConfig
from .exceptions import ChunkingError
from app.core.config import settings

logger = logging.getLogger(__name__)


class DocumentChunker:
    """Document chunker with recursive text splitting and overlap."""
    
    def __init__(self, config: Optional[ChunkingConfig] = None):
        """
        Initialize the document chunker.
        
        Args:
            config: Chunking configuration, uses defaults if None
        """
        self.config = config or ChunkingConfig()
        
        # Initialize tokenizer for token counting using configured settings
        try:
            # Try to use the configured tokenizer model first
            self.tokenizer = tiktoken.encoding_for_model(settings.tokenizer_model)
        except KeyError:
            # Fall back to configured encoding
            try:
                self.tokenizer = tiktoken.get_encoding(settings.fallback_tokenizer_encoding)
            except Exception as e:
                logger.warning(f"Failed to load tiktoken encoder: {e}")
                self.tokenizer = None
    
    def chunk_document(self, content: DocumentContent, 
                      chunk_size: Optional[int] = None,
                      overlap: Optional[int] = None) -> List[DocumentChunk]:
        """
        Chunk a document into smaller pieces with overlap.
        
        Args:
            content: DocumentContent object to chunk
            chunk_size: Override default chunk size in tokens
            overlap: Override default overlap in tokens
            
        Returns:
            List of DocumentChunk objects
            
        Raises:
            ChunkingError: If chunking fails
        """
        if not content.text:
            return []
        
        chunk_size = chunk_size or self.config.chunk_size
        overlap = overlap or self.config.overlap
        
        try:
            # Use recursive chunking strategy
            chunks = self._recursive_chunk(
                content.text, 
                chunk_size, 
                overlap,
                respect_boundaries=self.config.respect_sentence_boundaries
            )
            
            # Create DocumentChunk objects with metadata
            document_chunks = []
            for i, chunk_text in enumerate(chunks):
                token_count = self._count_tokens(chunk_text)
                
                # Validate chunk size
                if token_count < self.config.min_chunk_size:
                    logger.warning(f"Chunk {i} is smaller than minimum size: {token_count} tokens")
                elif token_count > self.config.max_chunk_size:
                    logger.warning(f"Chunk {i} exceeds maximum size: {token_count} tokens")
                
                chunk_metadata = {
                    'source_title': content.title,
                    'source_file_type': content.file_type,
                    'chunk_method': 'recursive',
                    'overlap_tokens': overlap if i > 0 else 0,
                    'character_count': len(chunk_text),
                    'word_count': len(chunk_text.split())
                }
                
                # Add source metadata
                if content.metadata:
                    chunk_metadata['source_metadata'] = content.metadata
                
                document_chunks.append(DocumentChunk(
                    content=chunk_text,
                    chunk_index=i,
                    token_count=token_count,
                    metadata=chunk_metadata
                ))
            
            # Validate chunking results
            self._validate_chunks(document_chunks, content.text)
            
            return document_chunks
            
        except Exception as e:
            raise ChunkingError(f"Failed to chunk document: {str(e)}")
    
    def _recursive_chunk(self, text: str, chunk_size: int, overlap: int, 
                        respect_boundaries: bool = True) -> List[str]:
        """
        Recursively chunk text with overlap and boundary respect.
        
        Args:
            text: Text to chunk
            chunk_size: Target chunk size in tokens
            overlap: Overlap size in tokens
            respect_boundaries: Whether to respect sentence boundaries
            
        Returns:
            List of text chunks
        """
        if not text.strip():
            return []
        
        # If text is small enough, return as single chunk
        if self._count_tokens(text) <= chunk_size:
            return [text.strip()]
        
        chunks = []
        separators = self._get_separators(respect_boundaries)
        
        # Try each separator in order of preference
        for separator in separators:
            if separator in text:
                splits = text.split(separator)
                if len(splits) > 1:
                    chunks = self._merge_splits(splits, separator, chunk_size, overlap)
                    break
        
        # If no separator worked, fall back to character-based splitting
        if not chunks:
            chunks = self._character_split(text, chunk_size, overlap)
        
        # Recursively process chunks that are still too large
        final_chunks = []
        for chunk in chunks:
            if self._count_tokens(chunk) > chunk_size:
                sub_chunks = self._recursive_chunk(chunk, chunk_size, overlap, respect_boundaries)
                final_chunks.extend(sub_chunks)
            else:
                final_chunks.append(chunk)
        
        return final_chunks
    
    def _get_separators(self, respect_boundaries: bool) -> List[str]:
        """Get list of separators in order of preference."""
        if respect_boundaries:
            return [
                '\n\n\n',  # Multiple paragraph breaks
                '\n\n',    # Paragraph breaks
                '\n',      # Line breaks
                '. ',      # Sentence endings
                '! ',      # Exclamation sentences
                '? ',      # Question sentences
                '; ',      # Semicolons
                ', ',      # Commas
                ' ',       # Spaces
                ''         # Character level (fallback)
            ]
        else:
            return [
                '\n\n',    # Paragraph breaks
                '\n',      # Line breaks
                ' ',       # Spaces
                ''         # Character level (fallback)
            ]
    
    def _merge_splits(self, splits: List[str], separator: str, 
                     chunk_size: int, overlap: int) -> List[str]:
        """
        Merge text splits into chunks with overlap.
        
        Args:
            splits: List of text splits
            separator: Separator used for splitting
            chunk_size: Target chunk size in tokens
            overlap: Overlap size in tokens
            
        Returns:
            List of merged chunks
        """
        chunks = []
        current_chunk = ""
        
        for i, split in enumerate(splits):
            # Add separator back (except for first split)
            if i > 0 and separator:
                split = separator + split
            
            # Check if adding this split would exceed chunk size
            potential_chunk = current_chunk + split
            
            if current_chunk and self._count_tokens(potential_chunk) > chunk_size:
                # Current chunk is ready, start new chunk with overlap
                chunks.append(current_chunk.strip())
                
                # Create overlap from end of current chunk
                overlap_text = self._get_overlap_text(current_chunk, overlap)
                current_chunk = overlap_text + split
            else:
                current_chunk = potential_chunk
        
        # Add final chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def _character_split(self, text: str, chunk_size: int, overlap: int) -> List[str]:
        """
        Split text at character level as fallback.
        
        Args:
            text: Text to split
            chunk_size: Target chunk size in tokens
            overlap: Overlap size in tokens
            
        Returns:
            List of character-split chunks
        """
        chunks = []
        
        # Estimate characters per token (rough approximation)
        chars_per_token = len(text) / max(self._count_tokens(text), 1)
        target_chars = int(chunk_size * chars_per_token)
        overlap_chars = int(overlap * chars_per_token)
        
        start = 0
        while start < len(text):
            end = min(start + target_chars, len(text))
            chunk = text[start:end]
            
            if chunk.strip():
                chunks.append(chunk.strip())
            
            # Move start position with overlap
            start = max(start + target_chars - overlap_chars, start + 1)
            
            if start >= len(text):
                break
        
        return chunks
    
    def _get_overlap_text(self, text: str, overlap_tokens: int) -> str:
        """
        Get overlap text from the end of a chunk.
        
        Args:
            text: Source text
            overlap_tokens: Number of tokens for overlap
            
        Returns:
            Overlap text
        """
        if overlap_tokens <= 0:
            return ""
        
        words = text.split()
        if not words:
            return ""
        
        # Estimate words per token (rough approximation)
        total_tokens = self._count_tokens(text)
        if total_tokens <= 0:
            return ""
        
        words_per_token = len(words) / total_tokens
        overlap_words = max(1, int(overlap_tokens * words_per_token))
        
        # Take last N words for overlap
        overlap_words = min(overlap_words, len(words))
        return " ".join(words[-overlap_words:]) + " "
    
    def _count_tokens(self, text: str) -> int:
        """
        Count tokens in text.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Number of tokens
        """
        if not text:
            return 0
        
        if self.tokenizer:
            try:
                return len(self.tokenizer.encode(text))
            except Exception as e:
                logger.warning(f"Token counting failed: {e}")
        
        # Fallback: rough estimation (1 token ≈ 4 characters)
        return max(1, len(text) // 4)
    
    def _validate_chunks(self, chunks: List[DocumentChunk], original_text: str):
        """
        Validate chunking results.
        
        Args:
            chunks: List of document chunks
            original_text: Original document text
            
        Raises:
            ChunkingError: If validation fails
        """
        if not chunks:
            if original_text.strip():
                raise ChunkingError("No chunks created from non-empty text")
            return
        
        # Check chunk sizes
        for chunk in chunks:
            if chunk.token_count < 1:
                raise ChunkingError(f"Chunk {chunk.chunk_index} has no tokens")
            
            if chunk.token_count > self.config.max_chunk_size * 1.5:  # Allow some tolerance
                logger.warning(f"Chunk {chunk.chunk_index} significantly exceeds max size: {chunk.token_count}")
        
        # Check content preservation (basic validation)
        total_chars = sum(len(chunk.content) for chunk in chunks)
        original_chars = len(original_text)
        
        # Allow for some variation due to overlap and whitespace normalization
        if total_chars < original_chars * 0.8:
            logger.warning("Significant content loss detected during chunking")
        
        logger.info(f"Successfully created {len(chunks)} chunks from {original_chars} characters")