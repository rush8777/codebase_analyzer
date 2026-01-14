"""
Semantic embedding module for enhanced code understanding
"""

import os
import json
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
import hashlib
import pickle

try:
    import google.generativeai as genai
    from google.generativeai import GenerativeModel
    EMBEDDING_AVAILABLE = True
except ImportError:
    EMBEDDING_AVAILABLE = False
    print("Warning: Google Generative AI not available. Install with: pip install google-generativeai")

from core.models import Chunk, ProjectIndex, Symbol


@dataclass
class EmbeddedChunk:
    """Chunk with embedding vector"""
    chunk_id: str
    content: str
    file_path: str
    symbol_names: List[str]
    chunk_type: str
    importance_score: float
    answerability_class: str
    embedding: Optional[np.ndarray] = None
    metadata: Dict[str, Any] = None


class LightweightVectorStore:
    """In-memory vector store with persistence"""
    
    def __init__(self, store_path: Path):
        self.store_path = store_path
        self.vectors: Dict[str, np.ndarray] = {}
        self.metadata: Dict[str, Dict] = {}
        self._load_store()
    
    def _load_store(self):
        """Load existing store from disk"""
        if self.store_path.exists():
            try:
                with open(self.store_path, 'rb') as f:
                    data = pickle.load(f)
                    self.vectors = data.get('vectors', {})
                    self.metadata = data.get('metadata', {})
            except Exception as e:
                print(f"Error loading vector store: {e}")
    
    def _save_store(self):
        """Save store to disk"""
        try:
            self.store_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.store_path, 'wb') as f:
                pickle.dump({
                    'vectors': self.vectors,
                    'metadata': self.metadata
                }, f)
        except Exception as e:
            print(f"Error saving vector store: {e}")
    
    def add_vector(self, chunk_id: str, vector: np.ndarray, metadata: Dict):
        """Add a vector to the store"""
        self.vectors[chunk_id] = vector
        self.metadata[chunk_id] = metadata
        self._save_store()
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> List[Tuple[str, float]]:
        """Search for similar vectors"""
        if not self.vectors:
            return []
        
        similarities = []
        for chunk_id, vector in self.vectors.items():
            # Cosine similarity
            similarity = np.dot(query_vector, vector) / (
                np.linalg.norm(query_vector) * np.linalg.norm(vector)
            )
            similarities.append((chunk_id, float(similarity)))
        
        # Sort by similarity and return top_k
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:top_k]
    
    def get_metadata(self, chunk_id: str) -> Optional[Dict]:
        """Get metadata for a chunk"""
        return self.metadata.get(chunk_id)


class SemanticEmbedder:
    """Handles embedding generation for code chunks"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self.vector_store = None
        
        if EMBEDDING_AVAILABLE and self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
            print("✅ Gemini 2.0 Flash initialized for embeddings")
        else:
            print("⚠️  Gemini not available - using fallback embeddings")
    
    def initialize_vector_store(self, store_path: Path):
        """Initialize the vector store"""
        self.vector_store = LightweightVectorStore(store_path)
    
    def _create_embedding_content(self, chunk: Chunk) -> str:
        """Create rich content for embedding generation"""
        content_parts = []
        
        # Symbol name and context
        qualified_name = chunk.symbol_names[0] if chunk.symbol_names else "unknown"
        content_parts.append(f"Symbol: {qualified_name}")
        
        # Parent context
        if chunk.parent_symbol:
            content_parts.append(f"Parent: {chunk.parent_symbol}")
        
        # Type information
        content_parts.append(f"Type: {chunk.chunk_type}")
        
        # Code content
        if chunk.content:
            content_parts.append(f"Code:\n{chunk.content}")
        
        # Docstrings
        if chunk.attached_docstrings:
            content_parts.append("Documentation:")
            content_parts.extend(chunk.attached_docstrings)
        
        # Comments
        if chunk.attached_comments:
            content_parts.append("Comments:")
            content_parts.extend(chunk.attached_comments)
        
        # Related imports
        if chunk.related_imports:
            content_parts.append(f"Imports: {', '.join(chunk.related_imports)}")
        
        # Direct callees
        if chunk.direct_callees:
            content_parts.append(f"Calls: {', '.join(chunk.direct_callees)}")
        
        return "\n\n".join(content_parts)
    
    def _generate_embedding_gemini(self, content: str) -> Optional[np.ndarray]:
        """Generate embedding using Gemini"""
        if not self.model:
            return None
        
        try:
            # Use Gemini for embedding generation
            response = genai.embed_content(content)
            if hasattr(response, 'embedding'):
                return np.array(response.embedding, dtype=np.float32)
        except Exception as e:
            print(f"Error generating Gemini embedding: {e}")
        
        return None
    
    def _generate_embedding_fallback(self, content: str) -> np.ndarray:
        """Fallback embedding using simple hashing"""
        # Simple hash-based embedding as fallback
        content_hash = hashlib.md5(content.encode()).hexdigest()
        
        # Convert hash to numeric vector
        vector = []
        for i in range(0, len(content_hash), 2):
            hex_pair = content_hash[i:i+2]
            value = int(hex_pair, 16) / 255.0  # Normalize to [0, 1]
            vector.append(value)
        
        # Pad or truncate to fixed size (256 dimensions)
        target_size = 256
        if len(vector) < target_size:
            vector.extend([0.0] * (target_size - len(vector)))
        else:
            vector = vector[:target_size]
        
        return np.array(vector, dtype=np.float32)
    
    def generate_embedding(self, chunk: Chunk) -> Optional[np.ndarray]:
        """Generate embedding for a chunk"""
        content = self._create_embedding_content(chunk)
        
        # Try Gemini first, fallback to hash-based
        embedding = self._generate_embedding_gemini(content)
        if embedding is None:
            embedding = self._generate_embedding_fallback(content)
        
        return embedding
    
    def embed_chunks(self, chunks: List[Chunk], force_refresh: bool = False) -> List[EmbeddedChunk]:
        """Generate embeddings for a list of chunks"""
        embedded_chunks = []
        
        for chunk in chunks:
            chunk_id = chunk.id
            
            # Check if already embedded
            if not force_refresh and self.vector_store:
                existing_vector = self.vector_store.vectors.get(chunk_id)
                if existing_vector is not None and existing_vector.size > 0:
                    metadata = self.vector_store.get_metadata(chunk_id)
                    embedded_chunk = EmbeddedChunk(
                        chunk_id=chunk_id,
                        content=chunk.content,
                        file_path=str(chunk.file_path),
                        symbol_names=chunk.symbol_names,
                        chunk_type=chunk.chunk_type,
                        importance_score=chunk.importance_score,
                        answerability_class=metadata.get('answerability_class', 'unknown') if metadata else 'unknown',
                        embedding=existing_vector,
                        metadata=metadata or {}
                    )
                    embedded_chunks.append(embedded_chunk)
                    continue
            
            # Generate new embedding
            embedding = self.generate_embedding(chunk)
            if embedding is not None:
                embedded_chunk = EmbeddedChunk(
                    chunk_id=chunk_id,
                    content=chunk.content,
                    file_path=str(chunk.file_path),
                    symbol_names=chunk.symbol_names,
                    chunk_type=chunk.chunk_type,
                    importance_score=chunk.importance_score,
                    answerability_class='unknown',  # Will be classified later
                    embedding=embedding,
                    metadata={}
                )
                embedded_chunks.append(embedded_chunk)
        
        return embedded_chunks
    
    def store_embeddings(self, embedded_chunks: List[EmbeddedChunk]):
        """Store embeddings in vector store"""
        if not self.vector_store:
            return
        
        for chunk in embedded_chunks:
            if chunk.embedding is not None:
                self.vector_store.add_vector(
                    chunk.chunk_id,
                    chunk.embedding,
                    {
                        'file_path': chunk.file_path,
                        'symbol_names': chunk.symbol_names,
                        'chunk_type': chunk.chunk_type,
                        'importance_score': chunk.importance_score,
                        'answerability_class': chunk.answerability_class,
                        'metadata': chunk.metadata or {}
                    }
                )
    
    def search_similar(self, query: str, top_k: int = 10) -> List[Tuple[str, float, Dict]]:
        """Search for similar chunks"""
        if not self.vector_store:
            return []
        
        # Generate embedding for query
        query_embedding = self._generate_embedding_gemini(query)
        if query_embedding is None:
            query_embedding = self._generate_embedding_fallback(query)
        
        # Search vector store
        results = self.vector_store.search(query_embedding, top_k)
        
        # Return with metadata
        enriched_results = []
        for chunk_id, similarity in results:
            metadata = self.vector_store.get_metadata(chunk_id)
            enriched_results.append((chunk_id, similarity, metadata or {}))
        
        return enriched_results
