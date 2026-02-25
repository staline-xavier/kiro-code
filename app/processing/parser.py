"""
Document parser for multiple file formats.
"""
import os
import re
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
import logging

try:
    import magic
except ImportError:
    magic = None

import chardet
from PyPDF2 import PdfReader
from docx import Document as DocxDocument

from .models import DocumentContent, DocumentMetadata
from .exceptions import DocumentProcessingError, UnsupportedFormatError

logger = logging.getLogger(__name__)


class DocumentParser:
    """Parser for multiple document formats with metadata extraction."""
    
    SUPPORTED_FORMATS = {
        'pdf': ['.pdf'],
        'docx': ['.docx'],
        'txt': ['.txt'],
        'md': ['.md', '.markdown']
    }
    
    def __init__(self):
        """Initialize the document parser."""
        self._validate_dependencies()
    
    def _validate_dependencies(self):
        """Validate that required libraries are available."""
        try:
            import PyPDF2
            import docx
        except ImportError as e:
            raise DocumentProcessingError(f"Missing required dependency: {e}")
    
    def parse_document(self, file_path: str, file_type: Optional[str] = None) -> DocumentContent:
        """
        Parse a document and extract its content.
        
        Args:
            file_path: Path to the document file
            file_type: Optional file type hint (pdf, docx, txt, md)
            
        Returns:
            DocumentContent object with parsed content and metadata
            
        Raises:
            DocumentProcessingError: If parsing fails
            UnsupportedFormatError: If file format is not supported
        """
        if not os.path.exists(file_path):
            raise DocumentProcessingError(f"File not found: {file_path}")
        
        # Determine file type if not provided
        if not file_type:
            file_type = self._detect_file_type(file_path)
        
        # Validate file type is supported
        if not self._is_supported_format(file_type):
            raise UnsupportedFormatError(f"Unsupported file format: {file_type}")
        
        try:
            # Parse based on file type
            if file_type == 'pdf':
                return self._parse_pdf(file_path)
            elif file_type == 'docx':
                return self._parse_docx(file_path)
            elif file_type in ['txt', 'md']:
                return self._parse_text(file_path, file_type)
            else:
                raise UnsupportedFormatError(f"No parser available for format: {file_type}")
                
        except Exception as e:
            if isinstance(e, (DocumentProcessingError, UnsupportedFormatError)):
                raise
            raise DocumentProcessingError(f"Failed to parse document: {str(e)}")
    
    def _detect_file_type(self, file_path: str) -> str:
        """Detect file type from extension and content."""
        # First try file extension
        file_ext = Path(file_path).suffix.lower()
        
        for format_type, extensions in self.SUPPORTED_FORMATS.items():
            if file_ext in extensions:
                return format_type
        
        # If magic is available, try content detection
        if magic:
            try:
                mime_type = magic.from_file(file_path, mime=True)
                if mime_type == 'application/pdf':
                    return 'pdf'
                elif mime_type in ['application/vnd.openxmlformats-officedocument.wordprocessingml.document']:
                    return 'docx'
                elif mime_type.startswith('text/'):
                    return 'txt'
            except Exception as e:
                logger.warning(f"Magic detection failed: {e}")
        
        # Default to text if unknown
        return 'txt'
    
    def _is_supported_format(self, file_type: str) -> bool:
        """Check if file type is supported."""
        return file_type in self.SUPPORTED_FORMATS
    
    def _parse_pdf(self, file_path: str) -> DocumentContent:
        """Parse PDF document."""
        try:
            with open(file_path, 'rb') as file:
                reader = PdfReader(file)
                
                # Extract text from all pages
                text_content = []
                for page in reader.pages:
                    text_content.append(page.extract_text())
                
                text = '\n'.join(text_content)
                
                # Extract metadata
                metadata = {}
                if reader.metadata:
                    metadata.update({
                        'title': reader.metadata.get('/Title'),
                        'author': reader.metadata.get('/Author'),
                        'subject': reader.metadata.get('/Subject'),
                        'creator': reader.metadata.get('/Creator'),
                        'producer': reader.metadata.get('/Producer'),
                        'creation_date': reader.metadata.get('/CreationDate'),
                        'modification_date': reader.metadata.get('/ModDate'),
                        'page_count': len(reader.pages)
                    })
                
                # Clean up text
                text = self._clean_text(text)
                
                return DocumentContent(
                    text=text,
                    title=metadata.get('title'),
                    metadata=metadata,
                    file_type='pdf'
                )
                
        except Exception as e:
            raise DocumentProcessingError(f"Failed to parse PDF: {str(e)}")
    
    def _parse_docx(self, file_path: str) -> DocumentContent:
        """Parse DOCX document."""
        try:
            doc = DocxDocument(file_path)
            
            # Extract text from paragraphs
            paragraphs = []
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    paragraphs.append(paragraph.text)
            
            text = '\n'.join(paragraphs)
            
            # Extract metadata from document properties
            metadata = {}
            core_props = doc.core_properties
            
            if core_props:
                metadata.update({
                    'title': core_props.title,
                    'author': core_props.author,
                    'subject': core_props.subject,
                    'keywords': core_props.keywords,
                    'comments': core_props.comments,
                    'category': core_props.category,
                    'created': core_props.created.isoformat() if core_props.created else None,
                    'modified': core_props.modified.isoformat() if core_props.modified else None,
                    'last_modified_by': core_props.last_modified_by,
                    'revision': core_props.revision,
                    'version': core_props.version
                })
            
            # Add paragraph count
            metadata['paragraph_count'] = len([p for p in doc.paragraphs if p.text.strip()])
            
            # Clean up text
            text = self._clean_text(text)
            
            return DocumentContent(
                text=text,
                title=metadata.get('title'),
                metadata=metadata,
                file_type='docx'
            )
            
        except Exception as e:
            raise DocumentProcessingError(f"Failed to parse DOCX: {str(e)}")
    
    def _parse_text(self, file_path: str, file_type: str) -> DocumentContent:
        """Parse plain text or markdown files."""
        try:
            # Detect encoding
            encoding = self._detect_encoding(file_path)
            
            with open(file_path, 'r', encoding=encoding) as file:
                text = file.read()
            
            # Extract basic metadata
            file_stat = os.stat(file_path)
            metadata = {
                'encoding': encoding,
                'file_size': file_stat.st_size,
                'created': datetime.fromtimestamp(file_stat.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
                'line_count': len(text.splitlines()),
                'character_count': len(text)
            }
            
            # For markdown, try to extract title from first heading
            title = None
            if file_type == 'md':
                title = self._extract_markdown_title(text)
                metadata['format'] = 'markdown'
            else:
                metadata['format'] = 'plain_text'
            
            return DocumentContent(
                text=text,
                title=title,
                metadata=metadata,
                file_type=file_type
            )
            
        except Exception as e:
            raise DocumentProcessingError(f"Failed to parse text file: {str(e)}")
    
    def _detect_encoding(self, file_path: str) -> str:
        """Detect file encoding using chardet."""
        try:
            with open(file_path, 'rb') as file:
                raw_data = file.read(10000)  # Read first 10KB for detection
                result = chardet.detect(raw_data)
                encoding = result.get('encoding', 'utf-8')
                
                # Fallback to utf-8 if detection is uncertain
                if result.get('confidence', 0) < 0.7:
                    encoding = 'utf-8'
                
                return encoding
        except Exception:
            return 'utf-8'  # Default fallback
    
    def _extract_markdown_title(self, text: str) -> Optional[str]:
        """Extract title from markdown content."""
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                return line[2:].strip()
        return None
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text content."""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove control characters except newlines and tabs
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        
        return text.strip()
    
    def extract_metadata(self, file_path: str) -> DocumentMetadata:
        """Extract comprehensive metadata from a document."""
        try:
            file_stat = os.stat(file_path)
            file_type = self._detect_file_type(file_path)
            
            metadata = DocumentMetadata(
                file_size=file_stat.st_size,
                creation_date=datetime.fromtimestamp(file_stat.st_ctime),
                modification_date=datetime.fromtimestamp(file_stat.st_mtime)
            )
            
            # Parse document to get additional metadata
            try:
                content = self.parse_document(file_path, file_type)
                metadata.title = content.title
                metadata.word_count = len(content.text.split()) if content.text else 0
                
                # Add format-specific metadata
                if content.metadata:
                    metadata.additional_metadata.update(content.metadata)
                    
                    # Extract common fields
                    if 'author' in content.metadata:
                        metadata.author = content.metadata['author']
                    if 'page_count' in content.metadata:
                        metadata.page_count = content.metadata['page_count']
                        
            except Exception as e:
                logger.warning(f"Could not extract content metadata: {e}")
            
            return metadata
            
        except Exception as e:
            raise DocumentProcessingError(f"Failed to extract metadata: {str(e)}")