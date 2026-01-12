import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Search, 
  Upload, 
  MessageSquare, 
  Database, 
  ShieldCheck, 
  FileText, 
  Users, 
  Scale, 
  Loader2,
  RefreshCw,
  Activity,
  Terminal,
  Zap,
  Eye,
  X,
  CheckSquare,
  Square,
  Filter,
  Trash2
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { Document, Page, pdfjs } from 'react-pdf';

// Set up PDF.js worker
pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;

// Use environment variable for API base URL, fallback to localhost for development
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  steps?: any[];
  id: string;
}

interface Stats {
  contracts: number;
  parties: number;
  clauses: number;
  vector_store?: any;
}

interface Contract {
  id: string;
  title: string;
  effective_date?: string;
  expiration_date?: string;
  jurisdiction?: string;
  party_count: number;
  clause_count: number;
  pdf_filename?: string;
}

function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState<Stats | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [selectedContracts, setSelectedContracts] = useState<Set<string>>(new Set());
  const [viewingPdf, setViewingPdf] = useState<string | null>(null);
  const [numPages, setNumPages] = useState<number>(0);
  const [pageNumber, setPageNumber] = useState(1);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchStats();
    fetchContracts();
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const fetchStats = async () => {
    try {
      const res = await axios.get(`${API_BASE}/stats`);
      setStats(res.data);
    } catch (err) {
      console.error('Failed to fetch stats', err);
    }
  };

  const fetchContracts = async () => {
    try {
      const res = await axios.get(`${API_BASE}/contracts`);
      setContracts(res.data.contracts || []);
    } catch (err) {
      console.error('Failed to fetch contracts', err);
    }
  };

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg: Message = { role: 'user', content: input, id: Date.now().toString() };
    setMessages(prev => [...prev, userMsg]);
    const currentInput = input;
    setInput('');
    setLoading(true);

    try {
      const contractIds = selectedContracts.size > 0 ? Array.from(selectedContracts) : null;
      const res = await axios.post(`${API_BASE}/query`, { 
        question: currentInput,
        contract_ids: contractIds
      });
      const assistantMsg: Message = { 
        role: 'assistant', 
        content: res.data.answer || "I couldn't find a specific answer to that. Could you rephrase?", 
        steps: res.data.steps,
        id: (Date.now() + 1).toString()
      };
      setMessages(prev => [...prev, assistantMsg]);
    } catch (err) {
      console.error(err);
      const errMsg: Message = { role: 'assistant', content: "Error communicating with the legal engine.", id: Date.now().toString() };
      setMessages(prev => [...prev, errMsg]);
    } finally {
      setLoading(false);
      fetchStats();
    }
  };

  const handleFileUpload = async (file: File) => {
    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      await axios.post(`${API_BASE}/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      fetchStats();
      fetchContracts();
      alert(`File "${file.name}" uploaded successfully. Ingestion is happening in the background.`);
    } catch (err: any) {
      console.error('Upload error:', err);
      const errorMessage = err.response?.data?.detail || err.message || 'Failed to upload document. Make sure the backend is running on port 8000.';
      alert(`Upload failed: ${errorMessage}`);
    } finally {
      setUploading(false);
    }
  };

  const toggleContractSelection = (contractId: string) => {
    setSelectedContracts(prev => {
      const newSet = new Set(prev);
      if (newSet.has(contractId)) {
        newSet.delete(contractId);
      } else {
        newSet.add(contractId);
      }
      return newSet;
    });
  };

  const selectAllContracts = () => {
    if (selectedContracts.size === contracts.length) {
      setSelectedContracts(new Set());
    } else {
      setSelectedContracts(new Set(contracts.map(c => c.id)));
    }
  };

  const handleViewPdf = (contractId: string) => {
    setViewingPdf(contractId);
    setPageNumber(1);
  };

  const handleDeleteContract = async (contractId: string) => {
    if (!confirm(`Are you sure you want to delete this contract? This action cannot be undone.`)) {
      return;
    }

    try {
      await axios.delete(`${API_BASE}/contracts/${contractId}`);
      // Remove from selected contracts if it was selected
      setSelectedContracts(prev => {
        const newSet = new Set(prev);
        newSet.delete(contractId);
        return newSet;
      });
      // Refresh contracts list and stats
      fetchContracts();
      fetchStats();
      alert('Contract deleted successfully');
    } catch (err: any) {
      console.error('Delete error:', err);
      const errorMessage = err.response?.data?.detail || err.message || 'Failed to delete contract.';
      alert(`Delete failed: ${errorMessage}`);
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setDragActive(true);
    else if (e.type === 'dragleave') setDragActive(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  function onDocumentLoadSuccess({ numPages }: { numPages: number }) {
    setNumPages(numPages);
  }

  return (
    <div className="flex h-screen w-screen bg-[#020617] text-slate-200 overflow-hidden">
      {/* Sidebar */}
      <motion.aside 
        initial={{ x: -300 }}
        animate={{ x: 0 }}
        className="w-96 bg-[#0f172a] border-r border-slate-800/60 flex flex-col p-6 space-y-6 z-20 overflow-y-auto"
      >
        <div className="flex items-center space-x-3">
          <div className="bg-blue-600 p-2.5 rounded-xl shadow-lg shadow-blue-900/20">
            <ShieldCheck className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white leading-none">Legal Detective</h1>
            <span className="text-[10px] text-blue-400 font-bold uppercase tracking-widest mt-1 block">GraphRAG Intelligence</span>
          </div>
        </div>

        <div className="space-y-4">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-[0.2em] px-1">Analytics</div>
          <div className="grid gap-3">
            <StatItem icon={<FileText size={18}/>} label="Contracts" value={stats?.contracts ?? 0} color="blue" />
            <StatItem icon={<Users size={18}/>} label="Parties" value={stats?.parties ?? 0} color="purple" />
            <StatItem icon={<Scale size={18}/>} label="Clauses" value={stats?.clauses ?? 0} color="emerald" />
          </div>
        </div>

        {/* Contract Selection */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="text-[11px] font-bold text-slate-500 uppercase tracking-[0.2em] px-1">Dataset Selection</div>
            <button
              onClick={selectAllContracts}
              className="text-[10px] text-blue-400 hover:text-blue-300 font-bold uppercase tracking-wider"
            >
              {selectedContracts.size === contracts.length ? 'Deselect All' : 'Select All'}
            </button>
          </div>
          <div className="space-y-2 max-h-64 overflow-y-auto scrollbar-hide">
            {contracts.length === 0 ? (
              <div className="text-xs text-slate-500 text-center py-4">No contracts uploaded yet</div>
            ) : (
              contracts.map(contract => (
                <ContractCard
                  key={contract.id}
                  contract={contract}
                  isSelected={selectedContracts.has(contract.id)}
                  onSelect={() => toggleContractSelection(contract.id)}
                  onView={() => handleViewPdf(contract.id)}
                  onDelete={() => handleDeleteContract(contract.id)}
                />
              ))
            )}
          </div>
          {selectedContracts.size > 0 && (
            <div className="px-3 py-2 bg-blue-500/10 border border-blue-500/20 rounded-lg text-xs text-blue-400">
              {selectedContracts.size} contract{selectedContracts.size > 1 ? 's' : ''} selected for analysis
            </div>
          )}
        </div>

        <div className="flex-1 flex flex-col justify-end">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-[0.2em] mb-4 px-1">Import Portal</div>
          <motion.div 
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className={`relative group border-2 border-dashed rounded-2xl p-6 transition-all cursor-pointer overflow-hidden ${
              dragActive ? 'border-blue-500 bg-blue-500/5' : 'border-slate-800 hover:border-slate-700 bg-slate-900/30'
            }`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            onClick={() => document.getElementById('file-upload')?.click()}
          >
            <input type="file" id="file-upload" className="hidden" accept=".pdf" onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])} />
            <div className="relative z-10 flex flex-col items-center text-center space-y-2">
              {uploading ? (
                <Loader2 className="w-10 h-10 text-blue-500 animate-spin" />
              ) : (
                <div className="p-3 bg-slate-800 rounded-full group-hover:bg-slate-700 transition-colors">
                  <Upload className="w-6 h-6 text-slate-400" />
                </div>
              )}
      <div>
                <div className="text-sm font-semibold text-slate-200">{uploading ? 'Processing...' : 'Upload PDF'}</div>
                <div className="text-[11px] text-slate-500 mt-1">Drag and drop legal documents</div>
              </div>
            </div>
          </motion.div>
          
          <button 
            onClick={() => { fetchStats(); fetchContracts(); }}
            className="flex items-center justify-center space-x-2 w-full mt-4 py-3 text-xs font-bold text-slate-400 hover:text-white transition-colors bg-slate-900/50 rounded-xl border border-slate-800 hover:border-slate-700"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Sync Knowledge Graph</span>
          </button>
        </div>
      </motion.aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col relative">
        {/* Header */}
        <header className="h-20 border-b border-slate-800/60 flex items-center justify-between px-10 bg-[#020617]/80 backdrop-blur-xl z-10">
          <div className="flex items-center space-x-6">
            <div className="flex items-center space-x-2 px-3 py-1.5 bg-emerald-500/10 rounded-lg border border-emerald-500/20">
              <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
              <span className="text-[11px] font-bold text-emerald-500 uppercase tracking-wider">Engine: Healthy</span>
            </div>
            <div className="h-4 w-[1px] bg-slate-800" />
            <div className="flex items-center space-x-4 text-xs font-medium text-slate-400">
              <span className="flex items-center"><Zap size={14} className="mr-1.5 text-yellow-500"/> GPT-4o Agent</span>
              <span className="flex items-center"><Database size={14} className="mr-1.5 text-blue-500"/> Neo4j 5.x</span>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            {selectedContracts.size > 0 && (
              <div className="px-3 py-1.5 bg-blue-500/10 border border-blue-500/20 rounded-lg text-xs font-bold text-blue-400">
                <Filter size={12} className="inline mr-1.5" />
                {selectedContracts.size} Selected
              </div>
            )}
            <button className="p-2 text-slate-400 hover:text-white transition-colors">
              <Activity size={20} />
            </button>
            <div className="w-8 h-8 bg-gradient-to-tr from-blue-600 to-indigo-600 rounded-full flex items-center justify-center font-bold text-xs text-white">
              JD
            </div>
          </div>
        </header>

        {/* Chat Canvas */}
        <div className="flex-1 overflow-hidden flex flex-col relative">
          <div 
            ref={scrollRef}
            className="flex-1 overflow-y-auto px-10 py-10 space-y-8 scrollbar-hide"
          >
            {messages.length === 0 ? (
              <WelcomeScreen setInput={setInput} />
            ) : (
              messages.map((msg) => (
                <ChatMessage key={msg.id} msg={msg} />
              ))
            )}
            
            {loading && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex items-start space-x-4"
              >
                <div className="w-10 h-10 bg-blue-600/20 rounded-xl flex items-center justify-center border border-blue-500/30">
                  <Terminal className="w-5 h-5 text-blue-500 animate-pulse" />
                </div>
                <div className="bg-slate-900/50 border border-slate-800/60 rounded-2xl rounded-tl-none px-6 py-4 shadow-2xl">
                  <div className="flex items-center space-x-3">
                    <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
                    <span className="text-sm font-medium text-slate-400 italic">Analyzing schema and traversing relationships...</span>
                  </div>
                </div>
              </motion.div>
            )}
          </div>

          {/* Prompt Bar */}
          <div className="p-10 pt-0 bg-gradient-to-t from-[#020617] via-[#020617] to-transparent">
            <form onSubmit={handleQuery} className="max-w-5xl mx-auto relative">
              <div className="absolute -inset-1 bg-gradient-to-r from-blue-600/20 to-indigo-600/20 rounded-[2rem] blur-2xl opacity-0 group-focus-within:opacity-100 transition-opacity"></div>
              <div className="relative flex items-center bg-[#0f172a] border border-slate-800 p-2.5 rounded-3xl shadow-2xl group focus-within:border-blue-500/50 transition-all">
                <div className="pl-5 text-slate-500">
                  <MessageSquare size={20} />
                </div>
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Inquire about jurisdictional conflicts or notice periods..."
                  className="flex-1 bg-transparent border-none outline-none text-slate-100 px-4 py-4 text-base placeholder:text-slate-600 font-medium"
                />
                <motion.button 
                  type="submit" 
                  disabled={loading || !input.trim()}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  className={`flex items-center justify-center w-12 h-12 rounded-2xl transition-all ${
                    !input.trim() ? 'bg-slate-800 text-slate-600' : 'bg-blue-600 text-white shadow-lg shadow-blue-600/20 hover:bg-blue-500'
                  }`}
                >
                  <Search size={22} />
                </motion.button>
              </div>
              <div className="mt-4 flex items-center justify-center space-x-6 text-[10px] font-bold text-slate-600 uppercase tracking-[0.25em]">
                <span>Hybrid Intelligence</span>
                <div className="w-1 h-1 bg-slate-800 rounded-full" />
                <span>State-of-the-art reasoning</span>
                <div className="w-1 h-1 bg-slate-800 rounded-full" />
                <span>Zero Hallucination Focus</span>
              </div>
            </form>
          </div>
        </div>
      </main>

      {/* PDF Viewer Modal */}
      <AnimatePresence>
        {viewingPdf && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-8"
            onClick={() => setViewingPdf(null)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="bg-[#0f172a] rounded-2xl border border-slate-800 shadow-2xl max-w-6xl w-full max-h-[90vh] flex flex-col"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between p-6 border-b border-slate-800">
                <h3 className="text-lg font-bold text-white">PDF Viewer</h3>
                <button
                  onClick={() => setViewingPdf(null)}
                  className="p-2 hover:bg-slate-800 rounded-lg transition-colors"
                >
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>
              <div className="flex-1 overflow-auto p-6 flex flex-col items-center">
                <Document
                  file={`${API_BASE}/pdf/${viewingPdf}`}
                  onLoadSuccess={onDocumentLoadSuccess}
                  loading={<Loader2 className="w-8 h-8 text-blue-500 animate-spin" />}
                  error={<div className="text-red-400">Failed to load PDF</div>}
                >
                  <Page
                    pageNumber={pageNumber}
                    renderTextLayer={true}
                    renderAnnotationLayer={true}
                    className="shadow-xl"
                  />
                </Document>
                {numPages > 0 && (
                  <div className="flex items-center space-x-4 mt-4">
                    <button
                      onClick={() => setPageNumber(prev => Math.max(1, prev - 1))}
                      disabled={pageNumber <= 1}
                      className="px-4 py-2 bg-slate-800 rounded-lg text-sm font-medium text-slate-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-700"
                    >
                      Previous
                    </button>
                    <span className="text-sm text-slate-400">
                      Page {pageNumber} of {numPages}
                    </span>
                    <button
                      onClick={() => setPageNumber(prev => Math.min(numPages, prev + 1))}
                      disabled={pageNumber >= numPages}
                      className="px-4 py-2 bg-slate-800 rounded-lg text-sm font-medium text-slate-300 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-700"
                    >
                      Next
                    </button>
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function StatItem({ icon, label, value, color }: { icon: React.ReactNode, label: string, value: number, color: 'blue' | 'purple' | 'emerald' }) {
  const colors = {
    blue: "text-blue-400 bg-blue-400/10 border-blue-400/20 hover:bg-blue-400/20 hover:border-blue-400/30",
    purple: "text-purple-400 bg-purple-400/10 border-purple-400/20 hover:bg-purple-400/20 hover:border-purple-400/30",
    emerald: "text-emerald-400 bg-emerald-400/10 border-emerald-400/20 hover:bg-emerald-400/20 hover:border-emerald-400/30"
  };

  return (
    <div className={`p-4 rounded-2xl border transition-all cursor-default group flex items-center justify-between ${colors[color]}`}>
      <div className="flex items-center space-x-3">
        <div className="opacity-80">{icon}</div>
        <span className="text-xs font-bold uppercase tracking-wider">{label}</span>
      </div>
      <span className="text-xl font-black">{value}</span>
    </div>
  );
}

function ContractCard({ contract, isSelected, onSelect, onView, onDelete }: { 
  contract: Contract, 
  isSelected: boolean, 
  onSelect: () => void,
  onView: () => void,
  onDelete: () => void
}) {
  return (
    <div className={`p-3 rounded-xl border transition-all cursor-pointer group ${
      isSelected 
        ? 'bg-blue-500/10 border-blue-500/30' 
        : 'bg-slate-900/50 border-slate-800 hover:border-slate-700'
    }`}>
      <div className="flex items-start space-x-3">
        <button
          onClick={onSelect}
          className="mt-0.5 text-slate-400 hover:text-blue-400 transition-colors"
        >
          {isSelected ? <CheckSquare size={16} className="text-blue-500" /> : <Square size={16} />}
        </button>
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <div className="text-xs font-bold text-slate-200 truncate">{contract.title}</div>
              <div className="text-[10px] text-slate-500 mt-1">
                {contract.party_count} parties • {contract.clause_count} clauses
              </div>
              {contract.jurisdiction && (
                <div className="text-[10px] text-blue-400 mt-1">📍 {contract.jurisdiction}</div>
              )}
            </div>
            <div className="flex items-center space-x-1">
              {contract.pdf_filename && (
                <button
                  onClick={(e) => { e.stopPropagation(); onView(); }}
                  className="ml-2 p-1.5 hover:bg-slate-800 rounded-lg transition-colors"
                  title="View PDF"
                >
                  <Eye size={14} className="text-slate-400 hover:text-blue-400" />
                </button>
              )}
              <button
                onClick={(e) => { e.stopPropagation(); onDelete(); }}
                className="ml-1 p-1.5 hover:bg-red-500/10 rounded-lg transition-colors"
                title="Delete contract"
              >
                <Trash2 size={14} className="text-slate-400 hover:text-red-400" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function ChatMessage({ msg }: { msg: Message }) {
  const isAssistant = msg.role === 'assistant';
  
  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex ${isAssistant ? 'justify-start' : 'justify-end'}`}
    >
      <div className={`flex items-start max-w-[85%] space-x-4 ${!isAssistant && 'flex-row-reverse space-x-reverse'}`}>
        <div className={`w-10 h-10 shrink-0 rounded-xl flex items-center justify-center border ${
          isAssistant 
            ? 'bg-blue-600/10 border-blue-500/30 text-blue-500' 
            : 'bg-slate-800 border-slate-700 text-slate-400'
        }`}>
          {isAssistant ? <ShieldCheck size={20} /> : <Users size={20} />}
        </div>
        
        <div className={`group relative space-y-3 ${isAssistant ? 'items-start' : 'items-end flex flex-col'}`}>
          {isAssistant && msg.steps && (
            <div className="flex flex-wrap gap-2">
              {msg.steps.map((step, idx) => (
                <div key={idx} className="flex items-center text-[10px] font-bold uppercase tracking-wider bg-slate-900 border border-slate-800 text-slate-500 px-2.5 py-1 rounded-lg">
                  <div className={`w-1.5 h-1.5 rounded-full mr-2 ${step.has_docs ? 'bg-emerald-500' : 'bg-blue-500'}`} />
                  {step.node}: {step.step}
                </div>
              ))}
            </div>
          )}
          
          <div className={`px-6 py-4 rounded-3xl shadow-2xl text-[15px] leading-relaxed font-medium ${
            isAssistant 
              ? 'bg-[#1e293b] text-slate-200 border border-slate-800 rounded-tl-none' 
              : 'bg-blue-600 text-white rounded-tr-none'
          }`}>
            <p className="whitespace-pre-wrap">{msg.content}</p>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

function WelcomeScreen({ setInput }: { setInput: (t: string) => void }) {
  return (
    <div className="h-full flex flex-col items-center justify-center max-w-3xl mx-auto text-center space-y-10">
      <motion.div 
        initial={{ scale: 0.8, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        className="relative"
      >
        <div className="absolute inset-0 bg-blue-600 rounded-full blur-[100px] opacity-20"></div>
        <div className="bg-slate-900 border border-slate-800 p-8 rounded-[2.5rem] relative z-10 shadow-2xl">
          <Database className="w-16 h-16 text-blue-500" />
        </div>
      </motion.div>

      <div className="space-y-4 relative z-10">
        <h2 className="text-4xl font-black text-white tracking-tight">Legal Contract Intelligence</h2>
        <p className="text-lg text-slate-400 font-medium leading-relaxed">
          Traverse your document ecosystem using agentic multi-hop reasoning. Identify risks, extract clauses, and verify compliance automatically.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 w-full">
        <ExampleBtn title="Relationship Analysis" text="Which contracts have notice periods > 30 days?" onClick={setInput} />
        <ExampleBtn title="Jurisdiction Map" text="Find all vendors governed by California law." onClick={setInput} />
        <ExampleBtn title="Clause Extraction" text="List all termination clauses for Tech Solutions Inc." onClick={setInput} />
        <ExampleBtn title="Compliance Audit" text="Are there any conflicting payment terms in the database?" onClick={setInput} />
      </div>
    </div>
  );
}

function ExampleBtn({ title, text, onClick }: { title: string, text: string, onClick: (t: string) => void }) {
  return (
    <motion.button 
      whileHover={{ y: -4, borderColor: 'rgba(59, 130, 246, 0.5)' }}
      onClick={() => onClick(text)}
      className="text-left p-5 bg-[#0f172a]/50 border border-slate-800/60 rounded-3xl transition-all group"
    >
      <div className="text-[10px] font-black text-blue-500 uppercase tracking-[0.2em] mb-2">{title}</div>
      <div className="text-sm font-semibold text-slate-300 group-hover:text-white transition-colors leading-snug">
        "{text}"
      </div>
    </motion.button>
  );
}

export default App;
