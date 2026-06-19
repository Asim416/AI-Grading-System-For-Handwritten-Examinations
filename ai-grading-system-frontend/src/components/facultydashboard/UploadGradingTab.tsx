import React, { useState, useRef } from 'react';
import type { DragEvent, ChangeEvent } from 'react';
import type { SavedAssessment } from '../../pages/FacultyDashboard';

interface UploadGradingProps {
  savedAssessments: SavedAssessment[];
  modelAnswerAssessments: {paper_id: string; course: string; semester: string; assessmentName: string}[];
  isLoadingModelAnswers: boolean;
  isProcessing: boolean;
  
  // Action passed to parent to handle the actual API calls
  onStartGrading: (rubricId: string, modelAnswerId: string, files: File[]) => void;
  
  // Modal triggers passed to parent
  onViewModelAnswer: (id: string) => void;
  onEditModelAnswer: (id: string) => void;
  onDeleteModelAnswer: (id: string) => void;
  onViewRubric: (id: string) => void;
  onEditRubric: (id: string) => void;
  onDeleteRubric: (id: string) => void;
}

export const UploadGradingTab: React.FC<UploadGradingProps> = ({
  savedAssessments,
  modelAnswerAssessments,
  isLoadingModelAnswers,
  isProcessing,
  onStartGrading,
  onViewModelAnswer,
  onEditModelAnswer,
  onDeleteModelAnswer,
  onViewRubric,
  onEditRubric,
  onDeleteRubric
}) => {
  // --- LOCAL STATES ---
  const [selectedSavedAssessmentId, setSelectedSavedAssessmentId] = useState<string>('');
  const [maSelectedAssessmentId, setMaSelectedAssessmentId] = useState<string>('');
  const [answerSheets, setAnswerSheets] = useState<File[]>([]);
  const [activeDragZone, setActiveDragZone] = useState<'sheets' | null>(null);
  const sheetsInputRef = useRef<HTMLInputElement>(null);

  // Derived state to show total marks on the UI
  const activeAssessmentDetails = savedAssessments.find(a => a.id === selectedSavedAssessmentId);

  // --- LOCAL HANDLERS FOR FILE UPLOAD ---
  const handleDragOver = (e: DragEvent<HTMLDivElement>) => { 
    e.preventDefault(); 
    setActiveDragZone('sheets'); 
  };
  
  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => { 
    e.preventDefault(); 
    setActiveDragZone(null); 
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault(); 
    setActiveDragZone(null);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const validFiles = Array.from(e.dataTransfer.files).filter(file => file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf'));
      setAnswerSheets((prev) => [...prev, ...validFiles]);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      const validFiles = Array.from(e.target.files).filter(file => file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf'));
      setAnswerSheets((prev) => [...prev, ...validFiles]);
    }
  };

  const handleRemoveFile = (e: React.MouseEvent) => {
    e.stopPropagation(); 
    setAnswerSheets([]); 
    if (sheetsInputRef.current) sheetsInputRef.current.value = ''; 
  };

  const handleClearUploadForm = (): void => {
    setAnswerSheets([]);
    setSelectedSavedAssessmentId(''); 
    setMaSelectedAssessmentId('');
  };

  const handleLocalStartGrading = () => {
    if (!selectedSavedAssessmentId) {
      alert("Please select a Question Paper & Rubric.");
      return;
    }
    if (answerSheets.length === 0) {
      alert("Please provide the Student Answer Sheets before starting.");
      return;
    }
    // Pass the collected data back to the parent dashboard to execute the batch job
    onStartGrading(selectedSavedAssessmentId, maSelectedAssessmentId, answerSheets);
  };

  // --- RENDER COMPONENT ---
  return (
    <div className="space-y-8 animate-fadeIn max-w-5xl mx-auto">
      <section className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
        {/* Top row: dropdowns + total marks */}
        <div className="flex items-start gap-4">
          
          {/* Model Answer column */}
          <div className="flex-1">
            <label className="block text-sm font-semibold text-gray-700 mb-2">
              Select Model Answer
            </label>
            <select
              value={maSelectedAssessmentId}
              onChange={(e) => setMaSelectedAssessmentId(e.target.value)}
              className="w-full border-2 border-emerald-100 rounded-lg p-3 outline-none focus:ring-2 focus:ring-emerald-500 bg-gray-50 focus:bg-white transition"
              disabled={isLoadingModelAnswers}
            >
              <option value="" disabled>-- Select Model Answer --</option>
              {modelAnswerAssessments.map((ma) => (
                <option key={ma.paper_id} value={ma.paper_id}>
                  {ma.semester} - {ma.course} - {ma.assessmentName}
                </option>
              ))}
            </select>
            {maSelectedAssessmentId && (
              <div className="flex items-center gap-2 mt-2">
                <span className="text-xs font-bold text-gray-400 uppercase tracking-wider">Model Answer Actions:</span>
                <button
                  onClick={() => onViewModelAnswer(maSelectedAssessmentId)}
                  className="px-3 py-1.5 text-sm font-bold text-emerald-600 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 rounded-lg transition"
                >View</button>
                <button
                  onClick={() => onEditModelAnswer(maSelectedAssessmentId)}
                  className="px-3 py-1.5 text-sm font-bold text-amber-600 bg-amber-50 hover:bg-amber-100 border border-amber-200 rounded-lg transition"
                >Edit</button>
                <button
                  onClick={() => onDeleteModelAnswer(maSelectedAssessmentId)}
                  className="px-3 py-1.5 text-sm font-bold text-red-600 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg transition"
                >Delete</button>
              </div>
            )}
          </div>

          {/* Rubric column */}
          <div className="flex-1">
            <label className="block text-sm font-semibold text-gray-700 mb-2">Select Saved Question Paper & Rubric</label>
            <select
              value={selectedSavedAssessmentId}
              onChange={(e) => setSelectedSavedAssessmentId(e.target.value)}
              className="w-full border-2 border-blue-100 rounded-lg p-3 outline-none focus:ring-2 focus:ring-blue-500 bg-gray-50 focus:bg-white transition"
            >
              <option value="" disabled>-- Choose Question Paper & Rubric from Database --</option>
              {savedAssessments.map((assessment) => (
                <option key={assessment.id} value={assessment.id}>
                  {assessment.semester} - {assessment.course} - {assessment.assessmentName}
                </option>
              ))}
            </select>
            {selectedSavedAssessmentId && (
              <div className="flex items-center gap-2 mt-2">
                <span className="text-xs font-bold text-gray-400 uppercase tracking-wider">Rubric Actions:</span>
                <button onClick={() => onViewRubric(selectedSavedAssessmentId)} className="px-3 py-1.5 text-sm font-bold text-blue-600 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-lg transition">View</button>
                <button onClick={() => onEditRubric(selectedSavedAssessmentId)} className="px-3 py-1.5 text-sm font-bold text-amber-600 bg-amber-50 hover:bg-amber-100 border border-amber-200 rounded-lg transition">Edit</button>
                <button onClick={() => onDeleteRubric(selectedSavedAssessmentId)} className="px-3 py-1.5 text-sm font-bold text-red-600 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg transition">Delete</button>
              </div>
            )}
          </div>

          {/* Total Marks — compact */}
          <div className="shrink-0 w-24 bg-gray-50 px-3 py-2 rounded-lg border border-gray-200 text-center mt-7">
            <p className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">Total Marks</p>
            <p className="text-lg font-bold text-gray-800">{activeAssessmentDetails?.totalMarks || '-'}</p>
          </div>

        </div>
      </section>

      {/* Student Answer Sheets */}
      <section className="bg-white p-8 rounded-xl shadow-sm border border-purple-200 flex flex-col h-80">
        <h3 className="font-extrabold text-xl text-gray-800 mb-4">Upload Student Answer Sheets</h3>
        <div 
          onDragOver={handleDragOver} 
          onDragLeave={handleDragLeave} 
          onDrop={handleDrop} 
          onClick={() => sheetsInputRef.current?.click()} 
          className={`flex-1 border-2 border-dashed rounded-xl transition flex flex-col items-center justify-center text-center cursor-pointer ${activeDragZone === 'sheets' ? 'border-purple-500 bg-purple-50 scale-[1.02]' : 'border-purple-200 hover:border-purple-400 bg-gray-50'}`}
        >
          {answerSheets.length > 0 ? (
            <div className="text-purple-600 flex flex-col items-center w-full">
              <div className="text-5xl mb-3">✅</div>
              <p className="font-extrabold text-2xl">{answerSheets.length} Files Attached</p>
              <div className="flex items-center gap-3 mt-4">
                <p className="text-sm font-bold text-purple-500 bg-purple-100 px-3 py-1.5 rounded-lg">Click to add more</p>
                <span className="text-purple-300">or</span>
                <button onClick={handleRemoveFile} className="text-sm font-bold text-red-500 hover:text-red-700 bg-red-50 hover:bg-red-100 px-3 py-1.5 rounded-lg transition">Clear All Files</button>
              </div>
            </div>
          ) : (
            <>
              <svg className="w-16 h-16 mb-4 text-purple-300" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path></svg>
              <p className="text-lg text-gray-700 font-bold px-4">Drag & drop PDF submissions here</p>
              <p className="text-sm text-gray-400 mt-2 font-medium">Supports .PDF files only</p>
            </>
          )}
          <input type="file" ref={sheetsInputRef} onChange={handleFileChange} multiple className="hidden" accept=".pdf" />
        </div>
      </section>

      <section className="flex items-center justify-end bg-white p-5 rounded-xl shadow-sm border border-gray-100">
        <button onClick={handleClearUploadForm} className="px-6 py-3 text-gray-600 font-bold hover:bg-gray-100 rounded-lg mr-4 transition">Clear Setup</button>
        <button 
          onClick={handleLocalStartGrading} 
          disabled={isProcessing} 
          className={`px-10 py-3.5 rounded-xl font-extrabold text-white transition shadow-lg ${isProcessing ? 'bg-blue-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-700 hover:-translate-y-0.5'}`}
        >
          {isProcessing ? '⚙️ Initializing LLM Engine...' : ' Start AI Grading'}
        </button>
      </section>
    </div>
  );
};