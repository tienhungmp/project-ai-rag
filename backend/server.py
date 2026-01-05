"""
RAG Document Q&A Backend Server
FastAPI + LangChain + OpenAI
"""

import os
import sys
import logging
from typing import Optional, List
from datetime import datetime
from io import BytesIO

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

# LangChain imports
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.schema import Document

# ============================================================================
# CONFIGURATION
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

app = FastAPI(
    title="RAG Document Q&A API",
    description="AI-powered document question answering system",
    version="1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# GLOBAL STATE
# ============================================================================

class RAGSystem:
    """Global RAG system state"""
    def __init__(self):
        self.vectorstore = None
        self.retriever = None
        self.llm = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0)
        self.documents = []
        self.filename = None
        
    def clear(self):
        """Clear current vectorstore"""
        self.vectorstore = None
        self.retriever = None
        self.documents = []
        self.filename = None
        logger.info("System cleared")

rag_system = RAGSystem()

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class QuestionRequest(BaseModel):
    question: str
    rag_type: str = "basic"  # basic, multi_query, hyde

class AnswerResponse(BaseModel):
    answer: str
    sources: Optional[List[str]] = None

class StatusResponse(BaseModel):
    status: str
    message: str
    document_count: int = 0
    chunk_count: int = 0
    filename: Optional[str] = None

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def format_docs(docs):
    """Format documents for context"""
    return "\n\n".join(doc.page_content for doc in docs)

def extract_text_from_file(file_content: bytes, filename: str) -> str:
    """Extract text from uploaded file"""
    try:
        # Try UTF-8 first
        return file_content.decode('utf-8')
    except UnicodeDecodeError:
        try:
            # Try latin-1 as fallback
            return file_content.decode('latin-1')
        except Exception as e:
            logger.error(f"Failed to decode file: {e}")
            raise HTTPException(
                status_code=400, 
                detail="Cannot decode file. Please upload a text file (TXT, MD, or plain text)."
            )

# ============================================================================
# RAG IMPLEMENTATIONS
# ============================================================================

class BasicRAG:
    """Basic RAG implementation"""
    
    @staticmethod
    def build_chain(retriever, llm):
        template = """Bạn là trợ lý AI thông minh. Hãy trả lời câu hỏi dựa trên ngữ cảnh sau:

NGỮ CẢNH:
{context}

CÂU HỎI: {question}

Hãy trả lời chính xác, chi tiết bằng tiếng Việt. Nếu không tìm thấy thông tin trong ngữ cảnh, hãy nói rõ."""
        
        prompt = ChatPromptTemplate.from_template(template)
        
        chain = (
            {"context": retriever | format_docs, "question": RunnablePassthrough()}
            | prompt
            | llm
            | StrOutputParser()
        )
        return chain

class MultiQueryRAG:
    """Multi-Query RAG - Generate multiple query perspectives"""
    
    @staticmethod
    def build_chain(retriever, llm):
        # Generate multiple queries
        multi_query_template = """Bạn là AI assistant. Hãy tạo 3 câu hỏi khác nhau 
từ câu hỏi gốc để tìm kiếm tài liệu tốt hơn. Mỗi câu hỏi trên một dòng.

Câu hỏi gốc: {question}"""
        
        multi_query_prompt = ChatPromptTemplate.from_template(multi_query_template)
        
        generate_queries = (
            multi_query_prompt 
            | llm
            | StrOutputParser() 
            | (lambda x: [q.strip() for q in x.split("\n") if q.strip()])
        )
        
        # Get unique documents from all queries
        def get_unique_docs(doc_lists):
            unique = {}
            for docs in doc_lists:
                for doc in docs:
                    unique[doc.page_content] = doc
            return list(unique.values())
        
        def retrieve_all(queries):
            all_docs = []
            for q in queries:
                try:
                    docs = retriever.get_relevant_documents(q)
                    all_docs.append(docs)
                except Exception as e:
                    logger.warning(f"Query failed: {e}")
            return all_docs
        
        # Final answer
        template = """Trả lời câu hỏi dựa trên ngữ cảnh:

{context}

Câu hỏi: {question}
Trả lời:"""
        
        prompt = ChatPromptTemplate.from_template(template)
        
        def full_chain(question):
            # Generate queries
            queries = generate_queries.invoke({"question": question})
            logger.info(f"Generated queries: {queries}")
            
            # Retrieve docs
            doc_lists = retrieve_all(queries)
            unique_docs = get_unique_docs(doc_lists)
            
            # Format context
            context = format_docs(unique_docs)
            
            # Generate answer
            answer = (prompt | llm | StrOutputParser()).invoke({
                "context": context,
                "question": question
            })
            
            return answer
        
        return full_chain

class HyDERAG:
    """HyDE - Hypothetical Document Embeddings"""
    
    @staticmethod
    def build_chain(retriever, llm):
        # Generate hypothetical answer
        hyde_template = """Hãy viết một đoạn văn giả định trả lời câu hỏi sau:

Câu hỏi: {question}
Đoạn văn:"""
        
        hyde_prompt = ChatPromptTemplate.from_template(hyde_template)
        
        # Final answer
        template = """Dựa trên ngữ cảnh sau, trả lời câu hỏi:

{context}

Câu hỏi: {question}
Trả lời:"""
        
        prompt = ChatPromptTemplate.from_template(template)
        
        def full_chain(question):
            # Generate hypothetical document
            hypothetical = (hyde_prompt | llm | StrOutputParser()).invoke({
                "question": question
            })
            logger.info(f"Hypothetical doc: {hypothetical[:100]}...")
            
            # Use hypothetical to retrieve
            docs = retriever.get_relevant_documents(hypothetical)
            context = format_docs(docs)
            
            # Generate final answer
            answer = (prompt | llm | StrOutputParser()).invoke({
                "context": context,
                "question": question
            })
            
            return answer
        
        return full_chain

# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/")
async def root():
    """Health check"""
    return {
        "message": "RAG Document Q&A API",
        "version": "1.0",
        "status": "running"
    }

@app.get("/status", response_model=StatusResponse)
async def get_status():
    """Get system status"""
    if rag_system.vectorstore is None:
        return StatusResponse(
            status="no_document",
            message="No document uploaded. Please upload a document first.",
            document_count=0,
            chunk_count=0
        )
    
    chunk_count = rag_system.vectorstore._collection.count() if rag_system.vectorstore else 0
    
    return StatusResponse(
        status="ready",
        message="System ready to answer questions",
        document_count=len(rag_system.documents),
        chunk_count=chunk_count,
        filename=rag_system.filename
    )

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """Upload and process document"""
    try:
        logger.info(f"Uploading file: {file.filename}")
        
        # Read file
        content = await file.read()
        
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="Empty file")
        
        # Extract text
        text = extract_text_from_file(content, file.filename)
        
        if not text or len(text) < 100:
            raise HTTPException(
                status_code=400, 
                detail="File too short (less than 100 characters). Please upload a longer document."
            )
        
        logger.info(f"Extracted {len(text)} characters from {file.filename}")
        
        # Create document
        doc = Document(
            page_content=text, 
            metadata={"source": file.filename}
        )
        rag_system.documents = [doc]
        rag_system.filename = file.filename
        
        # Split documents
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
        splits = text_splitter.split_documents([doc])
        
        logger.info(f"Created {len(splits)} chunks")
        
        # Create vectorstore
        rag_system.vectorstore = Chroma.from_documents(
            documents=splits,
            embedding=OpenAIEmbeddings()
        )
        
        rag_system.retriever = rag_system.vectorstore.as_retriever(
            search_kwargs={"k": 4}
        )
        
        logger.info("Vectorstore created successfully")
        
        return {
            "status": "success",
            "message": f"Successfully processed {file.filename}",
            "filename": file.filename,
            "file_size": len(content),
            "chunks": len(splits),
            "word_count": len(text.split())
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.post("/ask", response_model=AnswerResponse)
async def ask_question(request: QuestionRequest):
    """Ask question about document"""
    
    if rag_system.retriever is None:
        raise HTTPException(
            status_code=400, 
            detail="No document uploaded. Please upload a document first."
        )
    
    try:
        question = request.question.strip()
        rag_type = request.rag_type
        
        logger.info(f"Question: {question} | RAG Type: {rag_type}")
        
        # Select RAG implementation
        if rag_type == "multi_query":
            chain = MultiQueryRAG.build_chain(rag_system.retriever, rag_system.llm)
            answer = chain(question)
        elif rag_type == "hyde":
            chain = HyDERAG.build_chain(rag_system.retriever, rag_system.llm)
            answer = chain(question)
        else:  # basic
            chain = BasicRAG.build_chain(rag_system.retriever, rag_system.llm)
            answer = chain.invoke(question)
        
        # Get relevant sources
        relevant_docs = rag_system.retriever.get_relevant_documents(question)
        sources = [doc.page_content[:200] + "..." for doc in relevant_docs[:3]]
        
        logger.info(f"Answer generated: {answer[:100]}...")
        
        return AnswerResponse(
            answer=answer,
            sources=sources
        )
        
    except Exception as e:
        logger.error(f"Question failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Question failed: {str(e)}")

@app.delete("/clear")
async def clear_system():
    """Clear current document and vectorstore"""
    rag_system.clear()
    return {
        "status": "success", 
        "message": "System cleared. Ready to upload new document."
    }

# ============================================================================
# STARTUP & SHUTDOWN
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Startup event"""
    logger.info("="*60)
    logger.info("RAG Document Q&A Backend Server Starting...")
    logger.info("="*60)
    
    # Check OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("❌ OPENAI_API_KEY not found in environment!")
        logger.error("Please create a .env file with: OPENAI_API_KEY=your_key_here")
    else:
        logger.info("✅ OpenAI API key found")
    
    logger.info("✅ Server started successfully")
    logger.info("📍 API docs: http://localhost:8000/docs")
    logger.info("="*60)

@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event"""
    logger.info("Shutting down server...")
    rag_system.clear()

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info"
    )