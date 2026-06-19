import React, { useState } from 'react';
import axios from 'axios';

// Ensure SavedAssessment is exported from your FacultyDashboard.tsx
import type { SavedAssessment } from '../../pages/FacultyDashboard'; 

interface ModelAnswerTabProps {
  savedAssessments: SavedAssessment[];
  // Callback to let the parent know saving is done, so it can switch tabs & refresh data
  onSaveSuccess: () => void; 
}

export const ModelAnswerTab: React.FC<ModelAnswerTabProps> = ({ 
  savedAssessments, 
  onSaveSuccess 
}) => {
  // --- LOCAL STATES ---
  const [maSelectedAssessmentId, setMaSelectedAssessmentId] = useState<string>('');
  const [maQuestions, setMaQuestions] = useState<{id: string; qNum: string; text: string; answer: string}[]>([]);
  
  // Current Form Input States
  const [maCurrentQNum, setMaCurrentQNum] = useState<string>('');
  const [maCurrentAnswer, setMaCurrentAnswer] = useState<string>('');
  const [maEditingId, setMaEditingId] = useState<string | null>(null);
  
  // UI Status State
  const [maSaveStatus, setMaSaveStatus] = useState<string>('');

  // --- HANDLERS ---
  const handleAddOrUpdateMaQuestion = () => {
    if (!maCurrentQNum || !maCurrentAnswer.trim()) {
      alert("Please fill in the Question Number and Model Answer.");
      return;
    }
    
    const entry = {
      id: maEditingId || Date.now().toString(),
      qNum: maCurrentQNum,
      text: maCurrentQNum, // Text and qNum share the same value in your original logic
      answer: maCurrentAnswer
    };
    
    if (maEditingId) {
      setMaQuestions(maQuestions.map(q => q.id === maEditingId ? entry : q));
      setMaEditingId(null);
    } else {
      setMaQuestions([...maQuestions, entry]);
    }
    
    setMaCurrentQNum('');
    setMaCurrentAnswer('');
  };

  const handleSaveModelAnswerToDB = async () => {
    if (!maSelectedAssessmentId) {
      alert("Please select an assessment first.");
      return;
    }
    if (maQuestions.length === 0) {
      alert("Please add at least one model answer.");
      return;
    }

    const assessment = savedAssessments.find(a => a.id === maSelectedAssessmentId);
    if (!assessment) {
      alert("Selected assessment not found. Please re-select.");
      return;
    }

    const token = localStorage.getItem('token');
    if (!token) {
      alert("You are not logged in.");
      return;
    }

    let savedCount = 0;
    let failedCount = 0;
    const errors: string[] = [];

    setMaSaveStatus('Saving...');

    for (const q of maQuestions) {
      // Strip any "Q" prefix the faculty may have typed so it matches DB question_no
      const cleanQNum = q.qNum.replace(/^[Qq]/, '').trim();

      const formData = new FormData();
      formData.append("assessment_name", assessment.assessmentName);
      formData.append("course", assessment.course);
      formData.append("semester", assessment.semester);
      formData.append("question_no", cleanQNum);
      formData.append("answer_text", q.answer);

      try {
        await axios.post(
          "http://localhost:8000/api/model-answer/save",
          formData,
          {
            headers: { Authorization: `Bearer ${token}` }
          }
        );
        savedCount++;
      } catch (err: any) {
        failedCount++;
        const detail = err.response?.data?.detail || `Unknown error for Q${cleanQNum}`;
        errors.push(`Q${cleanQNum}: ${detail}`);
        console.error(`Failed to save model answer for Q${cleanQNum}:`, detail);
      }
    }

    if (savedCount > 0 && failedCount === 0) {
      setMaSaveStatus(`✅ Saved successfully!`);
      alert(
        `✅ Model answers saved successfully!\n\n` +
        `Assessment: ${assessment.assessmentName}\n` +
        `Course: ${assessment.course}\n` +
        `Questions saved: ${savedCount}`
      );
      
      // Tell the parent component to refresh its data and switch to the Upload tab
      onSaveSuccess();
      
    } else if (savedCount > 0 && failedCount > 0) {
      setMaSaveStatus(`⚠️ ${savedCount} saved, ${failedCount} failed.`);
      alert(`Some model answers failed to save:\n${errors.join('\n')}`);
    } else {
      setMaSaveStatus('❌ Failed to save.');
      alert(`All saves failed:\n${errors.join('\n')}`);
    }

    setTimeout(() => setMaSaveStatus(''), 5000);
  };

  // --- RENDER COMPONENT ---
  return (
    <div className="flex flex-col gap-8 animate-fadeIn max-w-7xl mx-auto">
      {/* Assessment Selector */}
      <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
        <h2 className="text-xl font-bold text-gray-800 mb-4 border-b pb-4">1. Select Assessment</h2>
        <select
          value={maSelectedAssessmentId}
          onChange={(e) => {
            setMaSelectedAssessmentId(e.target.value);
            setMaQuestions([]);           // ← clear preview when switching assessment
            setMaCurrentQNum('');
            setMaCurrentAnswer('');
            setMaEditingId(null);
          }}
          className="w-full border-2 border-blue-100 rounded-lg p-3 outline-none focus:ring-2 focus:ring-blue-500 bg-gray-50 focus:bg-white transition"
        >
          <option value="" disabled>-- Choose an Assessment --</option>
          {savedAssessments.map((assessment) => (
            <option key={assessment.id} value={assessment.id}>
              {assessment.semester} - {assessment.course} - {assessment.assessmentName}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
        {/* Left: Add Model Answer Form */}
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
          <h2 className="text-xl font-bold text-gray-800 mb-6 border-b pb-4">
            {maEditingId ? 'Edit Model Answer' : '2. Add Model Answers'}
          </h2>
          <div className="space-y-5">
            <div>
              <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Question Number</label>
              <input
                type="text"
                placeholder="e.g. Q1, Q2a, Q2b"
                value={maCurrentQNum}
                onChange={e => setMaCurrentQNum(e.target.value)}
                className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-emerald-500"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Model Answer Text</label>
              <textarea
                value={maCurrentAnswer}
                onChange={e => setMaCurrentAnswer(e.target.value)}
                className="w-full border border-gray-300 rounded-lg p-3 outline-none focus:ring-2 focus:ring-emerald-500 resize-none h-48"
              />
            </div>
            <button
              onClick={handleAddOrUpdateMaQuestion}
              className="w-full bg-slate-900 hover:bg-slate-800 text-white font-bold py-3 rounded-xl transition shadow-md"
            >
              {maEditingId ? 'Update Answer' : '+ Add Model Answer'}
            </button>
            {maEditingId && (
              <button
                onClick={() => { setMaEditingId(null); setMaCurrentQNum(''); setMaCurrentAnswer(''); }}
                className="w-full bg-gray-100 hover:bg-gray-200 text-gray-600 font-bold py-2 rounded-xl transition"
              >
                Cancel Edit
              </button>
            )}
          </div>
        </div>

        {/* Right: Preview */}
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200 flex flex-col max-h-[700px]">
          <h2 className="text-xl font-bold text-gray-800 mb-2 border-b pb-4">Model Answer Preview</h2>
          <div className="flex-1 overflow-y-auto pr-2 space-y-4 py-4">
            {maQuestions.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-gray-400">
                <span className="text-4xl mb-2">📝</span>
                <p className="font-medium">No model answers added yet.</p>
              </div>
            ) : (
              maQuestions.map((q) => (
                <div key={q.id} className="bg-emerald-50/50 border border-emerald-100 rounded-xl p-4">
                  <div className="flex justify-between items-start mb-2">
                    <h4 className="font-extrabold text-emerald-900 text-lg">{q.qNum}</h4>
                    <div className="flex gap-2">
                      <button
                        onClick={() => { setMaEditingId(q.id); setMaCurrentQNum(q.qNum); setMaCurrentAnswer(q.answer); }}
                        className="text-blue-500 hover:text-blue-700 text-sm font-bold bg-white px-2 py-1 rounded shadow-sm border border-blue-100 transition"
                      >
                        ✏️ Edit
                      </button>
                      <button
                        onClick={() => setMaQuestions(maQuestions.filter(mq => mq.id !== q.id))}
                        className="text-red-500 hover:text-red-700 text-sm font-bold bg-white px-2 py-1 rounded shadow-sm border border-red-100 transition"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                  <p className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">{q.answer}</p>
                </div>
              ))
            )}
          </div>
          <div className="pt-4 border-t mt-auto space-y-2">
            {maSaveStatus && (
              <p className="text-sm font-bold text-emerald-600 text-center">{maSaveStatus}</p>
            )}
            <button
              onClick={handleSaveModelAnswerToDB}
              className={`w-full py-3 rounded-xl font-bold transition shadow-md ${
                maQuestions.length === 0 || !maSelectedAssessmentId
                  ? 'bg-gray-200 text-gray-400 cursor-not-allowed'
                  : 'bg-emerald-600 hover:bg-emerald-700 text-white'
              }`}
            >
              💾 Save Model Answers to Database
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};