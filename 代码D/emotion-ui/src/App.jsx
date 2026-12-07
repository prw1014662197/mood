import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Send, Bot, User, Camera, ShieldAlert, Cpu, FileText } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

const API_BASE = 'http://127.0.0.1:8000';

export default function App() {
  // ---- 左侧状态：日报看板 ----
  const [reportList, setReportList] = useState([]);
  const [selectedReport, setSelectedReport] = useState("");
  const [reportContent, setReportContent] = useState("");

  // ---- 右侧状态：AI 对话 ----
  const [chatHistory, setChatHistory] = useState([]);
  const [inputMsg, setInputMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  
  const chatEndRef = useRef(null);

  // 初始化获取日报列表
  useEffect(() => {
    axios.get(`${API_BASE}/api/report_list`).then(res => {
      if (res.data.status === 'success' && res.data.list.length > 0) {
        setReportList(res.data.list);
        setSelectedReport(res.data.list[0]); // 默认选中最新的一份
      }
    }).catch(err => console.error("获取日报列表失败:", err));
  }, []);

  // 监听下拉框变化，获取具体的 Markdown 内容
  useEffect(() => {
    if (selectedReport) {
      axios.get(`${API_BASE}/api/report_content?filename=${selectedReport}`).then(res => {
        if (res.data.status === 'success') {
          setReportContent(res.data.content);
        } else {
          setReportContent("获取内容失败");
        }
      }).catch(err => {
        console.error(err);
        setReportContent("无法加载日报内容，请检查后端服务。");
      });
    }
  }, [selectedReport]);

  // 滚动到底部
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory, isLoading]);

  const handleSend = async () => {
    if (!inputMsg.trim()) return;
    
    const userMsg = { role: 'user', text: inputMsg };
    setChatHistory(prev => [...prev, userMsg]);
    setInputMsg('');
    setIsLoading(true);

    try {
      // 组装历史记录格式供后端使用
      const historyPayload = chatHistory.map(m => ({
        role: m.role === 'assistant' ? 'assistant' : 'user',
        content: m.text
      }));

      const res = await axios.post(`${API_BASE}/api/chat`, {
        query: userMsg.text,
        history: historyPayload
      });

      const botMsg = {
        role: 'assistant',
        text: res.data.text,
        tool_traces: res.data.tool_traces,
        media: res.data.media
      };
      
      setChatHistory(prev => [...prev, botMsg]);
    } catch (err) {
      console.error(err);
      setChatHistory(prev => [...prev, { role: 'assistant', text: '抱歉，大脑连接超时了。请检查后端是否运行。' }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-gray-50 font-sans">
      
      {/* ================= 左侧：高管日报阅读器 ================= */}
      <div className="w-1/2 p-6 flex flex-col border-r border-gray-200 bg-white shadow-[2px_0_15px_-3px_rgba(0,0,0,0.05)] z-10">
        <div className="flex items-center gap-2 mb-6">
          <ShieldAlert className="text-blue-900 w-8 h-8" />
          <h1 className="text-2xl font-bold text-blue-900 tracking-tight">门店情绪洞察中心</h1>
        </div>
        
        {/* 下拉框选择区域 */}
        <div className="mb-4 bg-blue-50/50 p-4 rounded-xl border border-blue-100">
          <label className="text-sm font-semibold text-blue-900 mb-2 block">选择要查看的历史日报</label>
          <select 
            value={selectedReport}
            onChange={(e) => setSelectedReport(e.target.value)}
            className="w-full border border-blue-200 rounded-lg p-2.5 text-sm text-gray-700 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 shadow-sm cursor-pointer"
          >
            {reportList.length === 0 && <option value="">暂无历史日报</option>}
            {reportList.map(file => (
              <option key={file} value={file}>{file}</option>
            ))}
          </select>
        </div>

        {/* Markdown 内容渲染区 */}
        <div className="flex-1 overflow-y-auto pr-2 bg-white rounded-xl p-5 border border-gray-100 shadow-sm">
          {reportContent ? (
            // 关键点：加上 markdown-body 类，去掉原本臃肿的 prose 类
            <div className="markdown-body"> 
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {reportContent}
              </ReactMarkdown>
            </div>
          ) : (
             <div className="flex flex-col items-center justify-center h-full text-gray-400">
               <FileText size={48} className="mb-4 opacity-20" />
               <p>请先运行 daily_agent.py 生成高管日报</p>
             </div>
          )}
        </div>
      </div>

      {/* ================= 右侧：AI 对话区 ================= */}
      <div className="w-1/2 flex flex-col bg-[#f8fafc]">
        <div className="p-5 border-b border-gray-200 bg-white/80 backdrop-blur-md flex items-center shadow-sm">
          <Bot className="text-blue-600 mr-2" />
          <h2 className="text-lg font-semibold text-gray-800">AI 巡检助手</h2>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {chatHistory.length === 0 && (
            <div className="text-center text-gray-400 mt-20">
              <Cpu size={48} className="mx-auto mb-4 opacity-20" />
              <p>我是您的巡检助手，随时为您调取监控画面。</p>
              <p className="text-sm mt-2">试着问我：“柜台3 ID3 当时到底怎么了？”</p>
            </div>
          )}

          {chatHistory.map((msg, idx) => (
            <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center mr-3 flex-shrink-0">
                  <Bot size={16} className="text-blue-600" />
                </div>
              )}
              
              <div className={`max-w-[80%] ${msg.role === 'user' ? 'order-1' : ''}`}>
                {/* 只有当 msg.text 有内容时，才渲染气泡 */}
                {msg.text && msg.text.trim() !== "" && (
                  <div className={`p-4 rounded-2xl shadow-sm text-sm leading-relaxed ${
                    msg.role === 'user' 
                      ? 'bg-blue-600 text-white rounded-br-none' 
                      : 'bg-white border border-gray-100 text-gray-700 rounded-bl-none'
                  }`}>
                    {msg.role === 'assistant' ? (
                      <div className="markdown-body prose prose-sm max-w-none text-sm">
                        <ReactMarkdown>{msg.text}</ReactMarkdown>
                      </div>
                    ) : (
                      msg.text
                    )}
                  </div>
                )}

                {/* Agent 思考路径 */}
                {msg.tool_traces && msg.tool_traces.length > 0 && (
                  <div className="mt-2 bg-slate-800 text-slate-300 p-3 rounded-lg text-xs font-mono">
                    <div className="flex items-center gap-2 mb-2 text-slate-400 border-b border-slate-700 pb-1">
                      <Cpu size={12} /> Agent 思考路径
                    </div>
                    {msg.tool_traces.map((trace, i) => (
                      <div key={i} className="flex gap-2">
                        <span className="text-blue-400">»</span> {trace}
                      </div>
                    ))}
                  </div>
                )}

                {/* 附带截图与视觉分析 */}
                {/* 附带截图与视觉分析 */}
                {msg.media && msg.media.length > 0 && (
                  <div className="mt-3 space-y-3">
                    {/* 附带截图与视觉分析 */}
                    {msg.media && msg.media.length > 0 && (
                      <div className="mt-3 space-y-3">
                        {msg.media.map((m, i) => (
                          <div key={i} className="border border-gray-200 rounded-xl overflow-hidden bg-white shadow-sm">
                            {m.type === 'video' ? (
                              // 如果是视频，渲染播放器
                              <video 
                                src={m.url} 
                                controls 
                                className="w-full max-h-96 bg-black object-contain" 
                              />
                            ) : (
                              // 如果是图片，渲染图片
                              <img src={m.url} alt="监控画面" className="w-full object-contain max-h-64 bg-gray-50" />
                            )}
                            <div className="p-3 bg-blue-50 text-sm text-blue-900 border-t border-blue-100 flex gap-2 items-start">
                              <Camera size={16} className="mt-0.5 flex-shrink-0" />
                              <span><strong>AI 视觉复核：</strong>{m.description}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center ml-3 flex-shrink-0">
                  <User size={16} className="text-gray-600" />
                </div>
              )}
            </div>
          ))}
          {isLoading && (
            <div className="flex justify-start items-center gap-3">
               <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center">
                  <Bot size={16} className="text-blue-600 animate-pulse" />
                </div>
               <div className="text-gray-400 text-sm">AI 正在查阅数据与监控画面...</div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* 输入框 */}
        <div className="p-4 bg-white border-t border-gray-200">
          <div className="flex gap-2 relative">
            <input
              type="text"
              value={inputMsg}
              onChange={(e) => setInputMsg(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSend()}
              placeholder="向 AI 提问，例如：把柜台1的 ID3 截图给我看看..."
              className="flex-1 border border-gray-300 rounded-xl pl-4 pr-12 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all shadow-sm"
            />
            <button 
              onClick={handleSend}
              disabled={isLoading}
              className="absolute right-2 top-2 bottom-2 bg-blue-600 hover:bg-blue-700 text-white px-4 rounded-lg flex items-center transition-colors disabled:bg-gray-300 shadow-sm"
            >
              <Send size={16} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}