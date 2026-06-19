import React, { useState } from 'react';
import axios from 'axios';
import type { StudentResult, QuestionScore } from '../../pages/FacultyDashboard'; // Ensure these are exported in FacultyDashboard.tsx

interface ResultsTabProps {
  resultsData: StudentResult[];
  onUpdateResults: (newData: StudentResult[]) => void;
  getAuthHeaders: () => any;
}

// Sub-component for the View Answer Sheet Button
const AnswerSheetButton: React.FC<{ url: string | null }> = ({ url }) => {
  if (url) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-bold text-sm rounded-lg border border-indigo-200 transition"
      >
        View Original Answer Sheet
      </a>
    );
  }
  return (
    <span className="inline-flex items-center gap-2 px-4 py-2 bg-gray-50 text-gray-400 font-bold text-sm rounded-lg border border-gray-200 cursor-not-allowed">
      Answer Sheet Unavailable
    </span>
  );
};

export const ResultsTab: React.FC<ResultsTabProps> = ({ resultsData, onUpdateResults, getAuthHeaders }) => {
  // --- LOCAL STATES ---
  const [searchQuery, setSearchQuery] = useState('');
  const [resultSemesterFilter, setResultSemesterFilter] = useState('All');
  const [resultCourseFilter, setResultCourseFilter] = useState('All');
  
  // Modal & Review States
  const [viewingStudent, setViewingStudent] = useState<StudentResult | null>(null);
  const [selectedQuestion, setSelectedQuestion] = useState<QuestionScore | null>(null);
  
  // Answer Text States
  const [showAnswerText, setShowAnswerText] = useState<boolean>(false);
  const [answerText, setAnswerText] = useState<string>('');
  const [isLoadingAnswer, setIsLoadingAnswer] = useState<boolean>(false);
  
  const [showAnswerTextModal, setShowAnswerTextModal] = useState<boolean>(false);
  const [allAnswerTexts, setAllAnswerTexts] = useState<{question_no: string, answer_text: string}[]>([]);
  const [isLoadingAnswers, setIsLoadingAnswers] = useState<boolean>(false);

  // --- DERIVED DATA (Filters) ---
  const evaluatedSemesters = Array.from(new Set(resultsData.map(s => s.semester || 'Unknown'))).sort().reverse();
  const evaluatedCourses = Array.from(new Set(resultsData.map(s => s.course || 'Unknown'))).sort();

  const filteredResults = resultsData.filter(student => {
    const sem = student.semester || '';
    const crs = student.course || '';
    const name = student.name || '';
    const sId = student.studentId || (student as any).roll || '';
    const matchesSemester = resultSemesterFilter === 'All' || sem === resultSemesterFilter;
    const matchesCourse = resultCourseFilter === 'All' || crs === resultCourseFilter;
    const searchLower = searchQuery.toLowerCase();
    const matchesSearch = name.toLowerCase().includes(searchLower) || sId.toLowerCase().includes(searchLower);
    return matchesSemester && matchesCourse && matchesSearch;
  });

  // --- HANDLERS ---
  const closeDetailedView = () => {
    setViewingStudent(null);
    setSelectedQuestion(null);
  };

  const handleDownloadCSV = () => {
    if (filteredResults.length === 0) {
      alert("No data available to download.");
      return;
    }
    const headers = ["Student ID", "Name", "Course", "Semester", "AI Score", "Max Score", "Final Score"];
    const csvRows = filteredResults.map(student => {
      const id = student.studentId || (student as any).roll || "N/A";
      return [
        id, `"${student.name}"`, `"${student.course}"`, `"${student.semester}"`,
        student.aiScore, student.maxScore, student.finalScore
      ].join(',');
    });
    const csvContent = [headers.join(','), ...csvRows].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `Grades_Export_${new Date().toISOString().split('T')[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const handlePublishResults = async () => {
    try {
      await axios.post("http://localhost:8000/api/results/publish", { results: resultsData }, getAuthHeaders());
      alert("Results published successfully to the student portal!");
    } catch (error: any) {
      alert(error.response?.data?.detail || "Failed to publish results.");
    }
  };

  const handleViewStudentAnswers = async () => {
    if (!viewingStudent) return;
    setIsLoadingAnswers(true);
    setShowAnswerTextModal(true);
    try {
      const response = await axios.get(
        `http://localhost:8000/students/${viewingStudent.studentId}/answers`,
        getAuthHeaders()
      );
      setAllAnswerTexts(response.data.answers || []);
    } catch (error) {
      setAllAnswerTexts([]);
    } finally {
      setIsLoadingAnswers(false);
    }
  };

  const handleQuestionFeedbackChange = (qNum: string, newFeedback: string) => {
    if (!viewingStudent) return;
    const updatedStudent = {
      ...viewingStudent,
      questionBreakdown: viewingStudent.questionBreakdown.map(q => q.qNum === qNum ? { ...q, teacherFeedback: newFeedback } : q)
    };
    setViewingStudent(updatedStudent);
    if (selectedQuestion && selectedQuestion.qNum === qNum) {
      setSelectedQuestion({ ...selectedQuestion, teacherFeedback: newFeedback });
    }
    // Update parent state
    onUpdateResults(resultsData.map(s => s.studentId === updatedStudent.studentId ? updatedStudent : s));
  };

  const handleQuestionScoreChange = (qNum: string, newScore: string) => {
    if (!viewingStudent) return;
    let numericScore: number | string = newScore === '' ? '' : Number(newScore);
    const question = viewingStudent.questionBreakdown.find(q => q.qNum === qNum);
    
    if (question && typeof numericScore === 'number') {
      if (numericScore > question.max) numericScore = question.max;
      if (numericScore < 0) numericScore = 0;
    }

    let updatedBreakdown = viewingStudent.questionBreakdown.map(q =>
      q.qNum === qNum ? { ...q, earned: numericScore } : q
    );

    const parentQNum = qNum.replace(/[a-zA-Z]+$/, '').trim();
    const isSubpart = parentQNum !== qNum && parentQNum !== '';

    if (isSubpart) {
      const siblings = updatedBreakdown.filter(q => {
        const qParent = q.qNum.replace(/[a-zA-Z]+$/, '').trim();
        return qParent === parentQNum && q.qNum !== parentQNum;
      });

      if (siblings.length > 0) {
        const newParentEarned = siblings.reduce((sum, q) => sum + (Number(q.earned) || 0), 0);
        const newParentMax = siblings.reduce((sum, q) => sum + (Number(q.max) || 0), 0);
        const parentExists = updatedBreakdown.some(q => q.qNum === parentQNum);
        
        if (parentExists) {
          updatedBreakdown = updatedBreakdown.map(q =>
            q.qNum === parentQNum ? { ...q, earned: newParentEarned, max: newParentMax } : q
          );
        }
      }
    }

    const qNumsWithSubparts = new Set(
      updatedBreakdown
        .filter(q => {
          const parent = q.qNum.replace(/[a-zA-Z]+$/, '').trim();
          return parent !== q.qNum && parent !== '';
        })
        .map(q => q.qNum.replace(/[a-zA-Z]+$/, '').trim())
    );

    const newFinalScore = updatedBreakdown
      .filter(q => !qNumsWithSubparts.has(q.qNum))
      .reduce((sum, q) => sum + (Number(q.earned) || 0), 0);

    const updatedStudent = {
      ...viewingStudent,
      questionBreakdown: updatedBreakdown,
      finalScore: newFinalScore
    };

    setViewingStudent(updatedStudent);
    if (selectedQuestion && selectedQuestion.qNum === qNum) {
      setSelectedQuestion({ ...selectedQuestion, earned: numericScore });
    }
    // Update parent state
    onUpdateResults(resultsData.map(s => s.studentId === updatedStudent.studentId ? updatedStudent : s));
  };

  // --- RENDER COMPONENT ---
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden animate-fadeIn max-w-7xl mx-auto relative">
      
      {/* ========================================= */}
      {/* DETAILED STUDENT FEEDBACK MODAL           */}
      {/* ========================================= */}
      {viewingStudent && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-5xl flex flex-col max-h-[90vh] animate-fadeIn overflow-hidden">
            <div className="p-6 border-b border-gray-100 flex justify-between items-start bg-white z-10 shadow-sm relative">
              <div>
                <div className="flex items-center gap-3 mb-1">
                  <span className="text-xs font-bold text-slate-600 uppercase tracking-wider bg-slate-100 px-2 py-1 rounded">{viewingStudent.studentId}</span>
                  <span className="text-xs font-bold text-blue-600 uppercase tracking-wider bg-blue-50 px-2 py-1 rounded">{viewingStudent.courseCode}</span>
                </div>
                <h2 className="text-3xl font-extrabold text-gray-800">{viewingStudent.name}</h2>
                <p className="text-sm text-gray-500 mt-1">AI Evaluated Results</p>
                <div className="mt-3 flex items-center gap-3">
                  <AnswerSheetButton url={(viewingStudent as any).answer_sheet_url} />
                  <button
                    onClick={handleViewStudentAnswers}
                    className="inline-flex items-center gap-2 px-4 py-2 bg-violet-50 hover:bg-violet-100 text-violet-700 font-bold text-sm rounded-lg border border-violet-200 transition"
                  >
                    View Student Answers Text
                  </button>
                </div>
              </div>
              <div className="text-right">
                <p className="text-sm text-gray-500 font-bold uppercase tracking-wider mb-1">AI Suggested Score</p>
                <div className="flex items-baseline justify-end gap-1">
                  <p className="text-4xl font-extrabold text-blue-600">{viewingStudent.aiScore}</p>
                  <p className="text-xl text-gray-400 font-bold">/ {viewingStudent.maxScore}</p>
                </div>
              </div>
            </div>
            
            <div className="flex-1 overflow-y-auto p-6 bg-slate-50">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 h-full">
                
                {/* LEFT COLUMN: Score Breakdown */}
                <div className="space-y-4 flex flex-col">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xl">📊</span>
                      <h3 className="text-lg font-bold text-gray-800">Score Breakdown</h3>
                    </div>
                    <span className="text-xs font-semibold text-blue-500 animate-pulse">Click a row for details 👇</span>
                  </div>
                  
                  <div className="bg-white border border-gray-200 rounded-xl overflow-hidden shadow-sm flex-1">
                    <table className="w-full text-left">
                      <thead className="bg-gray-50 border-b border-gray-200">
                        <tr>
                          <th className="p-3 text-xs font-bold text-gray-500 uppercase">Q#</th>
                          <th className="p-3 text-xs font-bold text-gray-500 uppercase">Topic</th>
                          <th className="p-3 text-xs font-bold text-gray-500 uppercase text-right">Marks</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {(viewingStudent.questionBreakdown || viewingStudent.question_breakdown || []).map((q: any, idx: number) => {
                          const isSelected = selectedQuestion?.qNum === q.qNum;
                          const lostMarks = q.earned < q.max;
                          return (
                            <tr key={idx} onClick={() =>{
                              setSelectedQuestion(q);
                              setShowAnswerText(false); 
                              setAnswerText('');
                            }} className={`transition cursor-pointer border-l-4 ${isSelected ? 'bg-blue-50 border-l-blue-500' : 'hover:bg-gray-50 border-l-transparent'}`}>
                              <td className={`p-3 font-bold ${isSelected ? 'text-blue-700' : 'text-gray-700'}`}>{q.qNum}</td>
                              <td className={`p-3 text-sm font-medium ${isSelected ? 'text-blue-700' : 'text-gray-600'}`}>{q.topic}</td>
                              <td className="p-3 text-right font-bold flex items-center justify-end gap-2">
                                {lostMarks && !isSelected && <span className="text-[10px] bg-amber-100 text-amber-700 px-1.5 py-0.5 rounded" title="Marks Deducted">⚠️</span>}
                                <div className="flex items-center justify-end gap-1" onClick={(e) => e.stopPropagation()}>
                                  <input
                                    type="number" min="0" max={q.max} step="any"
                                    value={q.earned}
                                    onChange={(e) => handleQuestionScoreChange(q.qNum, e.target.value)}
                                    className={`w-16 p-1 text-center border rounded-md outline-none focus:ring-2 focus:ring-blue-500 transition ${q.earned === q.max ? 'bg-emerald-50 border-emerald-200 text-emerald-700' : 'bg-amber-50 border-amber-200 text-amber-700'}`}
                                  />
                                  <span className="text-gray-400 text-xs ml-1 font-bold">/ {q.max}</span>
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                      <tfoot className="bg-gray-50 border-t border-gray-200">
                        <tr>
                          <td colSpan={2} className="p-3 text-right font-bold text-gray-600 uppercase text-xs">Total</td>
                          <td className="p-3 text-right font-extrabold text-gray-900">{viewingStudent.aiScore} / {viewingStudent.maxScore}</td>
                        </tr>
                      </tfoot>
                    </table>
                  </div>
                </div>

                {/* RIGHT COLUMN: Question Details */}
                <div className="relative h-full">
                  {selectedQuestion ? (
                    <div className="animate-fadeIn h-full flex flex-col">
                      <div className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden flex-1 flex flex-col">
                        <div className={`p-5 border-b flex justify-between items-center ${selectedQuestion.earned === selectedQuestion.max ? 'bg-emerald-50 border-emerald-100' : 'bg-amber-50 border-amber-100'}`}>
                          <div>
                            <p className="text-xs font-bold text-gray-500 uppercase tracking-wider">{selectedQuestion.qNum}</p>
                            <h3 className="text-xl font-extrabold text-gray-800">{selectedQuestion.topic}</h3>
                          </div>
                          <div className="text-right bg-white px-3 py-1.5 rounded-lg shadow-sm border border-gray-100">
                            <span className={`text-2xl font-extrabold ${selectedQuestion.earned === selectedQuestion.max ? 'text-emerald-600' : 'text-amber-600'}`}>{selectedQuestion.earned}</span>
                            <span className="text-gray-400 font-bold"> / {selectedQuestion.max}</span>
                          </div>
                        </div>
                        
                        <div className="p-6 flex-1 bg-gray-50 flex flex-col gap-6">
                          <div>
                            <p className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">AI Reasoning & Feedback</p>
                            <div className="bg-white p-5 rounded-lg border border-gray-200 text-gray-700 text-sm leading-relaxed shadow-sm">
                              {selectedQuestion.feedback}
                            </div>
                          </div>
                          
                          <div className="flex-1 flex flex-col">
                            <div className="flex items-center justify-between mb-2">
                              <p className="text-sm font-bold text-gray-500 uppercase tracking-wider">Your Feedback to Student</p>
                              <span className="text-xs text-gray-400 font-bold">Optional</span>
                            </div>
                            <textarea 
                              value={viewingStudent.questionBreakdown.find(q => q.qNum === selectedQuestion.qNum)?.teacherFeedback || ''}
                              onChange={(e) => handleQuestionFeedbackChange(selectedQuestion.qNum, e.target.value)}
                              className="flex-1 w-full bg-white p-4 rounded-lg border border-gray-200 text-gray-800 text-sm leading-relaxed shadow-sm outline-none focus:ring-2 focus:ring-blue-500 resize-none min-h-[120px]"
                              placeholder="Add specific feedback for this question..."
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="animate-fadeIn h-full flex flex-col items-center justify-center text-gray-400 bg-white rounded-xl border border-gray-200 border-dashed">
                      <span className="text-5xl mb-4">📄</span>
                      <h3 className="text-xl font-bold text-gray-600">No Feedback Available</h3>
                      <p className="font-medium mt-2 text-sm">This student does not have any detailed question evaluations.</p>
                    </div>
                  )}
                </div>
              </div>
            </div>
            
            <div className="p-5 border-t border-gray-100 flex justify-end bg-white z-10">
              <button onClick={closeDetailedView} className="px-8 py-2.5 bg-gray-900 hover:bg-gray-800 text-white font-bold rounded-xl shadow-md transition">
                Done Reviewing
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================= */}
      {/* STUDENT ANSWERS MODAL                       */}
      {/* ========================================= */}
      {showAnswerTextModal && viewingStudent && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-[60] p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl flex flex-col max-h-[85vh] overflow-hidden">
            
            {/* Header */}
            <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-white shadow-sm">
              <div>
                <h2 className="text-2xl font-extrabold text-gray-800">Student's Written Answers</h2>
                <p className="text-sm text-gray-500 mt-0.5">
                  {viewingStudent.name} — {viewingStudent.studentId}
                </p>
              </div>
              <button
                onClick={() => { setShowAnswerTextModal(false); setAllAnswerTexts([]); }}
                className="text-gray-400 hover:text-gray-600 text-3xl font-bold leading-none"
              >
                &times;
              </button>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto p-6 space-y-4 bg-slate-50">
              {isLoadingAnswers ? (
                <div className="flex flex-col items-center justify-center py-16 text-violet-500 gap-3">
                  <svg className="animate-spin w-8 h-8" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
                  </svg>
                  <p className="font-semibold text-gray-500">Loading student answers...</p>
                </div>
              ) : allAnswerTexts.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16 text-gray-400">
                  <span className="text-5xl mb-3">📭</span>
                  <p className="font-bold text-gray-500 text-lg">No answers found</p>
                  <p className="text-sm mt-1">No answer text was recorded for this student.</p>
                </div>
              ) : (
                allAnswerTexts.map((ans, idx) => (
                  <div key={idx} className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                    <div className="px-5 py-3 bg-violet-50 border-b border-violet-100 flex items-center gap-2">
                      <span className="font-extrabold text-violet-800 text-base">
                        Question {ans.question_no}
                      </span>
                    </div>
                    <div className="p-5 text-gray-700 text-sm leading-relaxed whitespace-pre-wrap">
                      {ans.answer_text}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Footer */}
            <div className="p-5 border-t border-gray-100 flex justify-end bg-white">
              <button
                onClick={() => { setShowAnswerTextModal(false); setAllAnswerTexts([]); }}
                className="px-8 py-2.5 bg-gray-900 hover:bg-gray-800 text-white font-bold rounded-xl shadow-md transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================= */}
      {/* MAIN RESULTS TABLE VIEW                   */}
      {/* ========================================= */}
      <div className="bg-white p-4 border-b border-gray-100 flex items-center gap-4 overflow-x-auto">
        <span className="text-xs font-bold text-gray-400 uppercase tracking-wider whitespace-nowrap">Filter By:</span>
        <div className="flex gap-2">
          <select 
            value={resultSemesterFilter} 
            onChange={(e) => setResultSemesterFilter(e.target.value)}
            className="bg-gray-50 border border-gray-200 text-sm font-bold text-gray-700 rounded-lg px-4 py-2 outline-none focus:bg-white focus:ring-2 focus:ring-blue-500 transition cursor-pointer"
          >
            <option value="All">All Semesters</option>
            {evaluatedSemesters.map(sem => <option key={sem} value={sem}>{sem}</option>)}
          </select>

          <select 
            value={resultCourseFilter} 
            onChange={(e) => setResultCourseFilter(e.target.value)}
            className="bg-gray-50 border border-gray-200 text-sm font-bold text-gray-700 rounded-lg px-4 py-2 outline-none focus:bg-white focus:ring-2 focus:ring-blue-500 transition cursor-pointer"
          >
            <option value="All">All Courses</option>
            {evaluatedCourses.map(course => <option key={course} value={course}>{course}</option>)}
          </select>
        </div>
      </div>

      <div className="bg-gray-50 p-4 border-b border-gray-200 flex justify-between items-center">
        <input 
          type="text" 
          placeholder="Search by Student ID or Name..." 
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="px-4 py-2.5 border border-gray-200 rounded-lg w-full sm:w-72 focus:ring-2 focus:ring-blue-500 outline-none bg-white transition" 
        />
        <button onClick={handleDownloadCSV} className="px-5 py-2.5 text-sm font-bold text-gray-600 border border-gray-300 rounded-lg hover:bg-white transition whitespace-nowrap flex items-center justify-center gap-2">
          📥 Download CSV
        </button>
      </div>
      
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-gray-50 text-gray-600 text-sm border-b border-gray-200">
              <th className="p-4 font-semibold">Student ID</th>
              <th className="p-4 font-semibold">Name</th>
              <th className="p-4 font-semibold">Course</th>
              <th className="p-4 font-semibold">Semester</th>
              <th className="p-4 font-semibold text-center">AI Score</th>
              <th className="p-4 font-semibold text-center">AI Feedback</th>
              <th className="p-4 font-semibold text-center w-32">Final Score</th>
            </tr>
          </thead>
          <tbody>
            {filteredResults.map((student, idx) => {
              const isEdited = student.aiScore !== student.finalScore;
              return (
                <tr key={`${student.id}-${idx}`} className="border-b border-gray-100 hover:bg-gray-50 transition">
                  <td className="p-4 font-medium text-gray-800">{student.studentId || (student as any).roll || "N/A"}</td>
                  <td className="p-4 text-gray-600 font-medium">{student.name || "Unknown"}</td>
                  <td className="p-4"><span className="text-xs font-bold text-gray-500 bg-gray-100 px-2 py-1 rounded">{student.course || "N/A"}</span></td>
                  <td className="p-4"><span className="text-xs font-bold text-gray-500 bg-gray-100 px-2 py-1 rounded">{student.semester || "N/A"}</span></td>
                  <td className="p-4 text-center font-bold text-blue-600">{student.aiScore} / {student.maxScore}</td>
                  <td className="p-4 text-center">
                      <button onClick={() => {
                        setViewingStudent(student);
                        const breakdown = student.questionBreakdown || student.question_breakdown;
                        if (breakdown && breakdown.length > 0) {
                          setSelectedQuestion(breakdown[0]);
                        }
                      }} className="text-xs font-bold text-blue-600 bg-blue-50 hover:bg-blue-100 px-4 py-2 rounded-lg transition border border-blue-100">
                        🔍 View AI Feedback
                      </button>
                  </td>
                  <td className="p-4 text-center align-middle">
                    <div className={`w-20 mx-auto py-2 text-center border rounded-md font-extrabold text-lg shadow-inner ${isEdited ? 'bg-amber-50 border-amber-200 text-amber-700' : 'bg-gray-50 border-gray-200 text-gray-800'}`}>
                      {student.finalScore}
                    </div>
                    {isEdited && <p className="text-[10px] text-amber-600 mt-1 font-medium">Edited</p>}
                  </td>
                </tr>
              );
            })}
            {filteredResults.length === 0 && (
                <tr><td colSpan={7} className="p-8 text-center text-gray-500 font-medium">No students match your search criteria.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="p-4 bg-gray-50 border-t border-gray-200 flex justify-between items-center">
        <p className="text-sm text-gray-500">Showing {filteredResults.length} students</p>
        <button onClick={handlePublishResults} className="px-6 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-lg shadow transition">✅ Publish Final Grades</button>
      </div>
    </div>
  );
};