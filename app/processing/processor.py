"""
Main document processor that combines parsing and chunking.
"""
from typing import List, Optional
import logging

from .parser import DocumentParser
from .chunker import DocumentChunker
from .models import DocumentContent, DocumentChunk, ChunkingConfig
from .exceptions import DocumentProcessingError

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """
    Main document processor that orchestrates parsing and chunking.
    """
    
    def __init__(self, chunking_config: Optional[ChunkingConfig] = None):
        """
        Initialize the document processor.
        
        Args:
            chunking_config: Configuration for chunking, uses defaults if None
        """
        self.parser = DocumentParser()
        self.chunker = DocumentChunker(chunking_config)
    
    def process_document(self, file_path: str, 
                        file_type: Optional[str] = None,
                        chunk_size: Optional[int] = None,
                        overlap: Optional[int] = None) -> tuple[DocumentContent, List[DocumentChunk]]:
        """
        Process a document: parse and chunk it.
        
        Args:
            file_path: Path to the document file
            file_type: Optional file type hint
            chunk_size: Override default chunk size
            overlap: Override default overlap
            
        Returns:
            Tuple of (DocumentContent, List[DocumentChunk])
            
        Raises:
            DocumentProcessingError: If processing fails
        """
        try:
            # Parse the document
            logger.info(f"Parsing document: {file_path}")
            content = self.parser.parse_document(file_path, file_type)
            
            if not content.text:
                logger.warning(f"No text content extracted from {file_path}")
                return content, []
            
            # Chunk the document
            logger.info(f"Chunking document: {file_path}")
            chunks = self.chunker.chunk_document(content, chunk_size, overlap)
            
            logger.info(f"Successfully processed document: {len(chunks)} chunks created")
            return content, chunks
            
        except Exception as e:
            if isinstance(e, DocumentProcessingError):
                raise
            raise DocumentProcessingError(f"Failed to process document {file_path}: {str(e)}")
    
    def parse_document(self, file_path: str, file_type: Optional[str] = None) -> DocumentContent:
        """
        Parse a document and extract its content.
        
        Args:
            file_path: Path to the document file
            file_type: Optional file type hint
            
        Returns:
            DocumentContent object
        """
        return self.parser.parse_document(file_path, file_type)
    
    def chunk_document(self, content: DocumentContent,
                      chunk_size: Optional[int] = None,
                      overlap: Optional[int] = None) -> List[DocumentChunk]:
        """
        Chunk a document content.
        
        Args:
            content: DocumentContent to chunk
            chunk_size: Override default chunk size
            overlap: Override default overlap
            
        Returns:
            List of DocumentChunk objects
        """
        return self.chunker.chunk_document(content, chunk_size, overlap)
    
    def extract_metadata(self, file_path: str):
        """Extract metadata from a document."""
        return self.parser.extract_metadata(file_path)