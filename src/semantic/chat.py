"""
Chat tool interface for LLM-driven code understanding
"""

import os
import json
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from pathlib import Path

try:
    import google.generativeai as genai
    from google.generativeai import GenerativeModel
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("Warning: Google Generative AI not available")

from core.models import ProjectIndex
from api import CodebaseAPI
from .orchestrator import RetrievalOrchestrator, QueryIntent


@dataclass
class ChatMessage:
    """Chat message structure"""
    role: str  # user, assistant, system
    content: str
    tool_calls: Optional[List[Dict]] = None
    tool_results: Optional[Dict[str, Any]] = None


@dataclass
class ChatResponse:
    """Chat response structure"""
    content: str
    tool_calls: Optional[List[Dict]] = None
    confidence: float = 0.0
    sources: List[Dict] = None


class GeminiChatInterface:
    """Gemini 2.5 Flash integration for chat-based code understanding"""
    
    def __init__(self, project_index: ProjectIndex, api_key: Optional[str] = None):
        self.project_index = project_index
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self.orchestrator = RetrievalOrchestrator(project_index)
        
        # Initialize Gemini
        if GEMINI_AVAILABLE and self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
            print("✅ Gemini 2.0 Flash initialized for chat")
        else:
            print("⚠️  Gemini not available - using tool-only mode")
    
    def _create_system_prompt(self) -> str:
        """Create system prompt for code understanding"""
        return """You are an expert code understanding assistant. Your role is to help users understand codebases through accurate, context-aware answers.

RULES:
1. Always use tools to retrieve information before answering
2. Base answers only on retrieved data - do not hallucinate
3. Prioritize high-importance symbols and core logic chunks
4. Include symbol IDs and file locations in answers
5. Be confident but acknowledge uncertainty
6. Keep answers concise and focused

AVAILABLE TOOLS:
- search_symbols(query): Find symbols by name
- search_files(query): Find files by name  
- get_callers(symbol_id): Get what calls this symbol
- get_callees(symbol_id): Get what this symbol calls
- retrieve_chunks(query): Get semantically similar code chunks
- get_symbol_summary(symbol_id): Get detailed symbol information

ANSWER STRUCTURE:
1. Direct answer to the question
2. Supporting evidence from retrieved data
3. Relevant symbol IDs and locations
4. Confidence level

Remember: Silence is better than guessing. If you cannot find relevant information, say so clearly."""
    
    def _create_tool_schema(self) -> Dict:
        """Create tool schema for Gemini"""
        return {
            "tools": [
                {
                    "function_declarations": [
                        {
                            "name": "search_symbols",
                            "description": "Search for symbols by name",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "query": {
                                        "type": "string",
                                        "description": "Search query for symbol names"
                                    }
                                },
                                "required": ["query"]
                            }
                        },
                        {
                            "name": "search_files", 
                            "description": "Search for files by name",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "query": {
                                        "type": "string", 
                                        "description": "Search query for file names"
                                    }
                                },
                                "required": ["query"]
                            }
                        },
                        {
                            "name": "get_callers",
                            "description": "Get what calls a symbol",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "symbol_id": {
                                        "type": "string",
                                        "description": "Symbol ID (name or name:file_path)"
                                    }
                                },
                                "required": ["symbol_id"]
                            }
                        },
                        {
                            "name": "get_callees",
                            "description": "Get what a symbol calls", 
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "symbol_id": {
                                        "type": "string",
                                        "description": "Symbol ID (name or name:file_path)"
                                    }
                                },
                                "required": ["symbol_id"]
                            }
                        },
                        {
                            "name": "retrieve_chunks",
                            "description": "Get semantically similar code chunks",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "query": {
                                        "type": "string",
                                        "description": "Query for semantic search"
                                    },
                                    "k": {
                                        "type": "integer",
                                        "description": "Number of chunks to retrieve",
                                        "default": 5
                                    }
                                },
                                "required": ["query"]
                            }
                        },
                        {
                            "name": "get_symbol_summary",
                            "description": "Get detailed symbol information",
                            "parameters": {
                                "type": "object", 
                                "properties": {
                                    "symbol_id": {
                                        "type": "string",
                                        "description": "Symbol ID (name or name:file_path)"
                                    }
                                },
                                "required": ["symbol_id"]
                            }
                        }
                    ]
                }
            ]
        }
    
    def _execute_tool(self, tool_name: str, parameters: Dict) -> Any:
        """Execute a tool and return results"""
        try:
            if tool_name == "search_symbols":
                query = parameters["query"]
                results = self.orchestrator.api.search_symbols(query, limit=10)
                return {
                    "symbols": [
                        {
                            "id": s.id,
                            "name": s.name,
                            "type": s.type,
                            "file": s.file_path,
                            "position": s.position,
                            "importance": s.metadata.get('importance_score', 0)
                        }
                        for s in results
                    ]
                }
            
            elif tool_name == "search_files":
                query = parameters["query"]
                results = self.orchestrator.api.search_files(query, limit=5)
                return {
                    "files": [
                        {
                            "id": f.id,
                            "name": f.name,
                            "path": f.file_path,
                            "language": f.metadata.get('language', 'unknown'),
                            "symbol_count": f.metadata.get('symbol_count', 0)
                        }
                        for f in results
                    ]
                }
            
            elif tool_name == "get_callers":
                symbol_id = parameters["symbol_id"]
                callers = self.orchestrator.api.get_callers(symbol_id)
                return {
                    "callers": [
                        {
                            "caller": c.caller_symbol_id,
                            "file": c.file_path,
                            "position": c.position,
                            "type": c.call_type
                        }
                        for c in callers
                    ]
                }
            
            elif tool_name == "get_callees":
                symbol_id = parameters["symbol_id"]
                callees = self.orchestrator.api.get_callees(symbol_id)
                return {
                    "callees": [
                        {
                            "callee": c.callee_symbol_id,
                            "file": c.file_path,
                            "position": c.position,
                            "type": c.call_type
                        }
                        for c in callees
                    ]
                }
            
            elif tool_name == "retrieve_chunks":
                query = parameters["query"]
                k = parameters.get("k", 5)
                results = self.orchestrator.embedder.search_similar(query, top_k=k)
                return {
                    "chunks": [
                        {
                            "chunk_id": chunk_id,
                            "similarity": similarity,
                            "file": metadata.get('file_path', ''),
                            "symbols": metadata.get('symbol_names', []),
                            "type": metadata.get('chunk_type', ''),
                            "importance": metadata.get('importance_score', 0),
                            "answerability": metadata.get('answerability_class', 'unknown')
                        }
                        for chunk_id, similarity, metadata in results
                    ]
                }
            
            elif tool_name == "get_symbol_summary":
                symbol_id = parameters["symbol_id"]
                summary = self.orchestrator._get_symbol_summary(symbol_id)
                return summary
            
            else:
                return {"error": f"Unknown tool: {tool_name}"}
                
        except Exception as e:
            return {"error": str(e)}
    
    def chat(self, message: str, history: Optional[List[ChatMessage]] = None) -> ChatResponse:
        """Process a chat message with tool usage"""
        history = history or []
        
        # Create conversation
        conversation = [self._create_system_prompt()]
        
        # Add history
        for msg in history[-5:]:  # Keep last 5 messages for context
            if msg.role == "user":
                conversation.append(f"User: {msg.content}")
            elif msg.role == "assistant":
                conversation.append(f"Assistant: {msg.content}")
        
        # Add current message
        conversation.append(f"User: {message}")
        
        if not self.model:
            # Tool-only mode - retrieve and respond without LLM
            return self._tool_only_response(message)
        
        # Use Gemini with tools
        try:
            # Get tool results first
            tool_results = self.orchestrator.get_tool_results(message)
            
            # Create prompt with tool results
            tool_context = self._format_tool_results(tool_results)
            full_prompt = f"""{conversation[-1]}

TOOL RESULTS:
{tool_context}

Based on the tool results above, provide a helpful answer. Be specific and cite symbol IDs and file locations."""
            
            # Generate response
            response = self.model.generate_content(full_prompt)
            
            return ChatResponse(
                content=response.text,
                confidence=self._calculate_response_confidence(tool_results),
                sources=self._extract_sources(tool_results)
            )
            
        except Exception as e:
            print(f"Error in Gemini chat: {e}")
            return self._tool_only_response(message)
    
    def _tool_only_response(self, message: str) -> ChatResponse:
        """Generate response without LLM (tool-only mode)"""
        tool_results = self.orchestrator.get_tool_results(message)
        
        # Create simple response based on tool results
        response_parts = []
        
        if "symbols" in tool_results and tool_results["symbols"]:
            symbols = tool_results["symbols"][:3]
            response_parts.append(f"Found {len(tool_results['symbols'])} symbols:")
            for symbol in symbols:
                response_parts.append(f"- {symbol['name']} ({symbol['type']}) in {symbol['file']}:{symbol['position']['line']}")
        
        if "chunks" in tool_results and tool_results["chunks"]:
            chunks = tool_results["chunks"][:3]
            response_parts.append(f"Found {len(tool_results['chunks'])} relevant code chunks:")
            for chunk in chunks:
                response_parts.append(f"- {chunk['symbols'][0] if chunk['symbols'] else 'unknown'} in {chunk['file']} (similarity: {chunk['similarity']:.2f})")
        
        if "files" in tool_results and tool_results["files"]:
            files = tool_results["files"][:3]
            response_parts.append(f"Found {len(tool_results['files'])} files:")
            for file in files:
                response_parts.append(f"- {file['name']} ({file['symbol_count']} symbols)")
        
        content = "\\n\\n".join(response_parts) if response_parts else "No relevant information found."
        
        return ChatResponse(
            content=content,
            confidence=0.5,
            sources=self._extract_sources(tool_results)
        )
    
    def _format_tool_results(self, results: Dict) -> str:
        """Format tool results for prompt"""
        formatted = []
        
        if "symbols" in results:
            symbols = results["symbols"]
            formatted.append(f"SYMBOLS ({len(symbols)}):")
            for symbol in symbols[:5]:
                formatted.append(f"- {symbol['name']} ({symbol['type']}) in {symbol['file']}:{symbol['position']['line']} [importance: {symbol['importance']:.2f}]")
        
        if "chunks" in results:
            chunks = results["chunks"]
            formatted.append(f"CHUNKS ({len(chunks)}):")
            for chunk in chunks[:5]:
                symbols_str = ", ".join(chunk['symbols'][:3])
                formatted.append(f"- {symbols_str} in {chunk['file']} [similarity: {chunk['similarity']:.2f}, type: {chunk['type']}]")
        
        if "callers" in results:
            callers = results["callers"]
            formatted.append(f"CALLERS ({len(callers)}):")
            for caller in callers[:3]:
                formatted.append(f"- {caller['caller']} calls from {caller['file']}:{caller['position']['line']}")
        
        if "callees" in results:
            callees = results["callees"]
            formatted.append(f"CALLEES ({len(callees)}):")
            for callee in callees[:3]:
                formatted.append(f"- Calls {callee['callee']} in {callee['file']}:{callee['position']['line']}")
        
        return "\\n".join(formatted)
    
    def _calculate_response_confidence(self, tool_results: Dict) -> float:
        """Calculate confidence based on tool results"""
        confidence = 0.0
        
        # High confidence if we found good symbols
        if "symbols" in tool_results and tool_results["symbols"]:
            avg_importance = sum(s.get('importance', 0) for s in tool_results["symbols"]) / len(tool_results["symbols"])
            confidence += min(avg_importance / 5.0, 0.4)
        
        # Medium confidence for semantic chunks
        if "chunks" in tool_results and tool_results["chunks"]:
            avg_similarity = sum(c.get('similarity', 0) for c in tool_results["chunks"]) / len(tool_results["chunks"])
            confidence += min(avg_similarity, 0.3)
        
        # Low confidence for just files
        if "files" in tool_results and tool_results["files"]:
            confidence += 0.2
        
        return min(confidence, 1.0)
    
    def _extract_sources(self, tool_results: Dict) -> List[Dict]:
        """Extract source information from tool results"""
        sources = []
        
        if "symbols" in tool_results:
            for symbol in tool_results["symbols"]:
                sources.append({
                    "type": "symbol",
                    "id": symbol["id"],
                    "name": symbol["name"],
                    "file": symbol["file"],
                    "position": symbol["position"]
                })
        
        if "chunks" in tool_results:
            for chunk in tool_results["chunks"]:
                sources.append({
                    "type": "chunk",
                    "id": chunk["chunk_id"],
                    "file": chunk["file"],
                    "symbols": chunk["symbols"],
                    "similarity": chunk["similarity"]
                })
        
        return sources


class ChatToolInterface:
    """Main interface for chat-based code understanding"""
    
    def __init__(self, project_index: ProjectIndex, api_key: Optional[str] = None):
        self.project_index = project_index
        self.chat_interface = GeminiChatInterface(project_index, api_key)
        self.conversation_history: List[ChatMessage] = []
    
    def ask(self, question: str) -> ChatResponse:
        """Ask a question about the codebase"""
        response = self.chat_interface.chat(question, self.conversation_history)
        
        # Add to history
        self.conversation_history.append(ChatMessage(role="user", content=question))
        self.conversation_history.append(ChatMessage(role="assistant", content=response.content))
        
        # Keep history manageable
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]
        
        return response
    
    def clear_history(self):
        """Clear conversation history"""
        self.conversation_history.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get conversation statistics"""
        return {
            "total_messages": len(self.conversation_history),
            "user_messages": len([m for m in self.conversation_history if m.role == "user"]),
            "assistant_messages": len([m for m in self.conversation_history if m.role == "assistant"]),
            "project_stats": self.chat_interface.orchestrator.api.get_project_stats()
        }
