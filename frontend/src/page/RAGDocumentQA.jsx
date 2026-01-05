import React, { useState, useRef, useEffect } from 'react';
import { Upload, Send, FileText, Loader2, Trash2, MessageSquare, Sparkles } from 'lucide-react';

const API_URL = 'http://localhost:8000';

const RAGDocumentQA = () => {
  const [file, setFile] = useState(null);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [ragType, setRagType] = useState('basic');
  const [stats, setStats] = useState(null);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleFileUpload = async (e) => {
    const uploadedFile = e.target.files[0];
    if (!uploadedFile) return;

    setUploading(true);
    
    try {
      const formData = new FormData();
      formData.append('file', uploadedFile);

      const response = await fetch(`${API_URL}/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Upload failed');
      }

      const data = await response.json();
      setFile(uploadedFile);
      setStats(data);
      
      setMessages([{
        type: 'system',
        content: `✅ Đã tải lên: ${data.filename}\n📊 ${data.chunks} chunks, ${data.word_count} từ`
      }]);
    } catch (error) {
      setMessages([{
        type: 'error',
        content: '❌ Không thể tải file lên. Vui lòng thử lại.'
      }]);
    } finally {
      setUploading(false);
    }
  };

  const handleAskQuestion = async () => {
    if (!question.trim() || loading) return;

    const userQuestion = question.trim();
    setQuestion('');
    
    setMessages(prev => [...prev, {
      type: 'user',
      content: userQuestion
    }]);

    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/ask`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          question: userQuestion,
          rag_type: ragType
        })
      });

      if (!response.ok) {
        throw new Error('Query failed');
      }

      const data = await response.json();
      
      setMessages(prev => [...prev, {
        type: 'assistant',
        content: data.answer,
        sources: data.sources
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        type: 'error',
        content: '❌ Có lỗi xảy ra. Vui lòng thử lại.'
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleClearChat = async () => {
    try {
      await fetch(`${API_URL}/clear`, { method: 'DELETE' });
      setFile(null);
      setMessages([]);
      setStats(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    } catch (error) {
      console.error('Clear failed:', error);
    }
  };

  const ragMethods = [
    { value: 'basic', label: 'Basic RAG', desc: 'Tìm kiếm cơ bản' },
    { value: 'multi_query', label: 'Multi-Query', desc: 'Nhiều truy vấn' },
    { value: 'hyde', label: 'HyDE', desc: 'Giả thuyết văn bản' }
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-20 h-20 bg-gradient-to-br from-blue-600 to-purple-600 rounded-3xl mb-4 shadow-2xl">
            <Sparkles className="w-10 h-10 text-white" />
          </div>
          <h1 className="text-5xl font-bold bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent mb-3">
            RAG Document Q&A
          </h1>
          <p className="text-gray-600 text-lg">AI-Powered Document Intelligence System</p>
        </div>

        {/* Upload Section */}
        {!file ? (
          <div className="bg-white rounded-3xl shadow-2xl p-16 mb-8 border-2 border-dashed border-gray-200 hover:border-blue-400 transition-all">
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,.md,.pdf"
              onChange={handleFileUpload}
              className="hidden"
              id="file-upload"
              disabled={uploading}
            />
            <label htmlFor="file-upload" className="flex flex-col items-center cursor-pointer">
              <div className="w-24 h-24 bg-gradient-to-br from-blue-100 to-purple-100 rounded-full flex items-center justify-center mb-6 shadow-lg">
                {uploading ? (
                  <Loader2 className="w-12 h-12 text-blue-600 animate-spin" />
                ) : (
                  <Upload className="w-12 h-12 text-blue-600" />
                )}
              </div>
              <h3 className="text-2xl font-semibold text-gray-800 mb-3">
                {uploading ? 'Đang xử lý...' : 'Tải lên tài liệu'}
              </h3>
              <p className="text-gray-500 text-center text-lg">
                Hỗ trợ: TXT, PDF, Markdown<br />
                <span className="text-sm text-gray-400">Click hoặc kéo thả file vào đây</span>
              </p>
            </label>
          </div>
        ) : (
          <div className="grid lg:grid-cols-3 gap-6">
            {/* Main Chat */}
            <div className="lg:col-span-2">
              <div className="bg-white rounded-3xl shadow-2xl overflow-hidden">
                {/* File Info */}
                <div className="bg-gradient-to-r from-blue-600 to-purple-600 p-6 text-white">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4">
                      <div className="w-14 h-14 bg-white/20 rounded-2xl flex items-center justify-center">
                        <FileText className="w-7 h-7" />
                      </div>
                      <div>
                        <h3 className="font-semibold text-xl">{file.name}</h3>
                        <p className="text-white/90 text-sm">
                          {stats?.chunks} chunks • {stats?.word_count} từ
                        </p>
                      </div>
                    </div>
                    <button
                      onClick={handleClearChat}
                      className="p-3 hover:bg-white/20 rounded-xl transition-colors"
                    >
                      <Trash2 className="w-6 h-6" />
                    </button>
                  </div>
                </div>

                {/* Messages */}
                <div className="h-[500px] overflow-y-auto p-6 bg-gradient-to-b from-gray-50 to-white">
                  {messages.length === 0 && (
                    <div className="h-full flex flex-col items-center justify-center text-gray-400">
                      <MessageSquare className="w-20 h-20 mb-4 opacity-50" />
                      <p className="text-xl">Bắt đầu đặt câu hỏi về tài liệu</p>
                    </div>
                  )}
                  
                  {messages.map((msg, idx) => (
                    <div key={idx} className={`mb-4 ${msg.type === 'user' ? 'flex justify-end' : ''}`}>
                      {msg.type === 'system' && (
                        <div className="bg-blue-50 border-l-4 border-blue-500 rounded-xl p-4 text-blue-700">
                          <pre className="text-sm whitespace-pre-wrap font-sans">{msg.content}</pre>
                        </div>
                      )}
                      
                      {msg.type === 'error' && (
                        <div className="bg-red-50 border-l-4 border-red-500 rounded-xl p-4 text-red-700">
                          {msg.content}
                        </div>
                      )}
                      
                      {msg.type === 'user' && (
                        <div className="bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-2xl px-5 py-3 max-w-lg shadow-xl">
                          {msg.content}
                        </div>
                      )}
                      
                      {msg.type === 'assistant' && (
                        <div className="max-w-2xl">
                          <div className="bg-white border border-gray-200 rounded-2xl p-5 shadow-lg">
                            <div className="prose prose-sm max-w-none text-gray-700">
                              {msg.content}
                            </div>
                          </div>
                          {msg.sources && msg.sources.length > 0 && (
                            <div className="mt-2 text-xs text-gray-500 px-2">
                              📚 Nguồn: {msg.sources.length} đoạn văn liên quan
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                  
                  {loading && (
                    <div className="flex items-center gap-3 text-gray-500 bg-white rounded-2xl p-4 shadow-lg">
                      <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
                      <span>AI đang phân tích và trả lời...</span>
                    </div>
                  )}
                  
                  <div ref={messagesEndRef} />
                </div>

                {/* Input */}
                <div className="p-6 bg-white border-t-2 border-gray-100">
                  <div className="flex gap-3">
                    <input
                      type="text"
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      onKeyPress={(e) => e.key === 'Enter' && handleAskQuestion()}
                      placeholder="Đặt câu hỏi về tài liệu..."
                      className="flex-1 px-5 py-4 border-2 border-gray-200 rounded-2xl focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent text-lg"
                      disabled={loading}
                    />
                    <button
                      onClick={handleAskQuestion}
                      disabled={!question.trim() || loading}
                      className="px-8 py-4 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-2xl hover:from-blue-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-xl hover:shadow-2xl flex items-center gap-3 font-semibold"
                    >
                      {loading ? (
                        <Loader2 className="w-6 h-6 animate-spin" />
                      ) : (
                        <Send className="w-6 h-6" />
                      )}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Sidebar */}
            <div className="space-y-6">
              {/* RAG Type Selector */}
              <div className="bg-white rounded-3xl p-6 shadow-xl">
                <h3 className="font-bold text-lg mb-4 text-gray-800">🎯 RAG Method</h3>
                <div className="space-y-3">
                  {ragMethods.map(method => (
                    <button
                      key={method.value}
                      onClick={() => setRagType(method.value)}
                      className={`w-full text-left p-4 rounded-xl transition-all ${
                        ragType === method.value
                          ? 'bg-gradient-to-r from-blue-600 to-purple-600 text-white shadow-lg'
                          : 'bg-gray-50 hover:bg-gray-100 text-gray-700'
                      }`}
                    >
                      <div className="font-semibold">{method.label}</div>
                      <div className={`text-sm ${ragType === method.value ? 'text-white/80' : 'text-gray-500'}`}>
                        {method.desc}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              {/* Info Cards */}
              <div className="bg-gradient-to-br from-blue-50 to-purple-50 rounded-3xl p-6 shadow-xl">
                <h3 className="font-bold text-lg mb-4 text-gray-800">💡 Tips</h3>
                <ul className="space-y-3 text-sm text-gray-700">
                  <li className="flex items-start gap-2">
                    <span className="text-blue-600 font-bold">•</span>
                    <span>Đặt câu hỏi cụ thể để có kết quả tốt nhất</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-purple-600 font-bold">•</span>
                    <span>Thử các RAG method khác nhau</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-pink-600 font-bold">•</span>
                    <span>AI sẽ trích dẫn nguồn từ tài liệu</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default RAGDocumentQA;