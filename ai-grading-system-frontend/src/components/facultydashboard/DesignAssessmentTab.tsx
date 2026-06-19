import React, { useState } from 'react';
import axios from 'axios';
import type { Course, CLOItem, DesignedQuestion, RubricCriterion } from '../../pages/FacultyDashboard';

interface DesignProps {
  courses: Course[];
  getAuthHeaders: () => any;
  onSaveRubric: (payload: any) => Promise<void>;
}

export const DesignAssessmentTab: React.FC<DesignProps> = ({ 
  courses, 
  getAuthHeaders, 
  onSaveRubric 
}) => {
  // --- LOCAL STATES FOR THIS TAB ---
  // Assessment Meta Details
  const [designSemester, setDesignSemester] = useState('');
  const [designCourseId, setDesignCourseId] = useState('');
  const [designCourse, setDesignCourse] = useState('');
  const [designCourseCode, setDesignCourseCode] = useState('');
  const [designCourseCLOs, setDesignCourseCLOs] = useState<CLOItem[]>([]);
  const [designAssessmentName, setDesignAssessmentName] = useState('');
  
  // The Master Array holding the questions being built
  const [designedQuestions, setDesignedQuestions] = useState<DesignedQuestion[]>([]);
  
  // Current Question Form States
  const [currentQNum, setCurrentQNum] = useState('');
  const [currentQText, setCurrentQText] = useState('');
  const [currentQMarks, setCurrentQMarks] = useState<number | ''>('');
  const [isSubpart, setIsSubpart] = useState<boolean>(false);
  const [partLabel, setPartLabel] = useState<string>('');
  const [parentId, setParentId] = useState<string>('');
  const [currentQCloId, setCurrentQCloId] = useState<string>('');
  
  // Criteria & AI Form States
  const [currentCriteria, setCurrentCriteria] = useState<RubricCriterion[]>([{ id: '1', rubricName: '', description: '', marks: '', isRequired: true }]);
  const [editingQuestionId, setEditingQuestionId] = useState<string | null>(null);
  const [isGeneratingRubric, setIsGeneratingRubric] = useState<boolean>(false);

  // --- HANDLERS ---
  const handleGenerateRubricWithAI = async () => {
    if (!currentQText.trim() || !currentQMarks) {
      alert("Please write the Question Text and Total Marks above first.");
      return;
    }
    if (!currentQCloId) {
      alert("Please Assign a CLO from the dropdown first. The AI needs this to determine the correct cognitive level.");
      return;
    }

    setIsGeneratingRubric(true);
    try {
      const response = await axios.post(
        "http://localhost:8000/questions/generate-rubric", 
        { 
          question_text: currentQText,
          max_marks: Number(currentQMarks),
          clo_id: currentQCloId,
          model_answer: ""
        }, 
        getAuthHeaders()
      );
      
      if (response.data && response.data.criteria && response.data.criteria.length > 0) {
        const generatedCriteria = response.data.criteria;
        const formattedCriteria = generatedCriteria.map((c: any) => ({
          rubricName: c.criterion,         
          description: c.details,          
          marks: c.max_marks,
          isRequired: c.required,
          id: Date.now().toString() + Math.random().toString()
        }));
        setCurrentCriteria(formattedCriteria); 
      } else {
        alert("The AI could not generate criteria. Please check your question text.");
      }
    } catch (error: any) {
      console.error(error);
      if (error.response?.status === 401) {
        alert("Your session expired! Please log out and log back in.");
      } else {
        alert(error.response?.data?.detail || "Failed to generate rubric using AI.");
      }
    } finally {
      setIsGeneratingRubric(false);
    }
  };

  const handleAddCriterion = () => setCurrentCriteria([...currentCriteria, { id: Date.now().toString(), rubricName: '', description: '', marks: '', isRequired: true }]);
  const handleUpdateCriterion = (id: string, field: keyof RubricCriterion, value: any) => setCurrentCriteria(currentCriteria.map(c => c.id === id ? { ...c, [field]: value } : c));
  const handleRemoveCriterion = (id: string) => setCurrentCriteria(currentCriteria.filter(c => c.id !== id));

  const handleAddOrUpdateQuestion = () => {
    if (!currentQNum || !currentQText || currentQMarks === '') {
      alert("Please fill out the Question Number, Text, and Total Marks.");
      return;
    }
    const newQuestion: DesignedQuestion = {
      id: editingQuestionId || Date.now().toString(),
      qNum: currentQNum,
      text: currentQText,
      totalMarks: currentQMarks,
      isSubpart: isSubpart, 
      partLabel: isSubpart ? partLabel : '', 
      parentId: isSubpart ? parentId : '',   
      cloId: currentQCloId || '',
      criteria: currentCriteria.filter(c => c.rubricName.trim() !== '' && c.marks !== '')
    };

    if (newQuestion.criteria.length === 0) {
      alert("Please fill in at least one criterion with a Rubric Name and Marks before adding the question.");
      return;
    }

    if (editingQuestionId) {
      setDesignedQuestions(designedQuestions.map(q => q.id === editingQuestionId ? newQuestion : q));
      setEditingQuestionId(null);
    } else {
      setDesignedQuestions([...designedQuestions, newQuestion]);
    }
    
    setCurrentQNum('');
    setCurrentQText('');
    setCurrentQMarks('');
    setIsSubpart(false); 
    setPartLabel('');    
    setParentId('');     
    setCurrentCriteria([{ id: Date.now().toString(), rubricName: '', description: '', marks: '', isRequired: true }]);
    setCurrentQCloId('');
  };

  const handleEditQuestion = (q: DesignedQuestion) => {
    setEditingQuestionId(q.id);
    setCurrentQNum(q.qNum);
    setCurrentQText(q.text);
    setCurrentQMarks(q.totalMarks);
    setIsSubpart(q.isSubpart || false); 
    setPartLabel(q.partLabel || '');    
    setParentId(q.parentId || '');
    setCurrentQCloId(q.cloId || '');      
    setCurrentCriteria(q.criteria.length > 0 ? q.criteria : [{ id: Date.now().toString(), rubricName: '', description: '', marks: '', isRequired: true }]);
  };

  const handleSaveRubricToDB = async () => {
    if (!designSemester || !designCourse || !designCourseCode || !designAssessmentName) {
      alert("Please fill in the Semester/Class, Course,, Course Code and Assessment Name at the top before saving.");
      return;
    }
    if (designedQuestions.length === 0) {
      alert("Please add at least one question before saving to the database.");
      return;
    }

    const totalCalculatedMarks = designedQuestions
      .filter(q => !q.isSubpart)
      .reduce((acc, q) => acc + (Number(q.totalMarks) || 0), 0);

    const payload = {
      semester: designSemester,
      course: designCourse,
      courseCode: designCourseCode,
      course_id: designCourseId || null,
      assessmentName: designAssessmentName,
      totalMarks: totalCalculatedMarks,
      questions: designedQuestions
    };

    try {
      await onSaveRubric(payload); // Push back up to Parent to execute the API call
      
      // Clear Local Form After Success
      setDesignedQuestions([]);
      setDesignAssessmentName('');
      setDesignCourse('');
      setDesignCourseCode('');
      setDesignCourseId('');
      setDesignSemester('');
      setCurrentQNum('');
      setCurrentQText('');
      setCurrentQMarks('');
      setCurrentQCloId('');
      setPartLabel('');
      setParentId('');
      setIsSubpart(false);
      setEditingQuestionId(null);
      setCurrentCriteria([{ id: Date.now().toString(), rubricName: '', description: '', marks: '', isRequired: true }]);
      
    } catch (error: any) {
      console.error(error);
    }
  };

  // --- RENDER COMPONENT ---
  return (
    <div className="flex flex-col gap-8 animate-fadeIn max-w-7xl mx-auto">
      
      <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
        <h2 className="text-xl font-bold text-gray-800 mb-4 border-b pb-4">1. Assessment Details</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <div>
            <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Semester / Class</label>
            <input 
              type="text" 
              placeholder="e.g. Spring 2026 / Class 10" 
              value={designSemester} 
              onChange={(e) => setDesignSemester(e.target.value)} 
              className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500" 
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Course</label>
            {courses.length > 0 ? (
              <select
                value={designCourseId}
                onChange={async (e) => {
                  const selectedId = e.target.value;
                  const selectedCourse = courses.find(c => c.id === selectedId);
                  setDesignCourseId(selectedId);
                  setDesignCourse(selectedCourse?.course_name || '');
                  setDesignCourseCode(selectedCourse?.course_code || '');
                  
                  if (selectedId) {
                    try {
                      const res = await axios.get(
                        `http://localhost:8000/courses/${selectedId}/clos`,
                        getAuthHeaders()
                      );
                      setDesignCourseCLOs(res.data.clos || []);
                    } catch {
                      setDesignCourseCLOs([]);
                    }
                  }
                }}
                className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="" disabled>-- Select a course --</option>
                {courses.map(c => (
                  <option key={c.id} value={c.id}>
                    {c.course_name} ({c.course_code})
                  </option>
                ))}
              </select>
            ) : (
              <div className="w-full border border-gray-300 rounded-lg p-2.5 bg-gray-50 text-gray-400 text-sm">
                No courses found. Create one in Course & CLO Setup first.
              </div>
            )}
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Course Code </label>
            <input 
              type="text" 
              placeholder="e.g. CS-201" 
              value={designCourseCode} 
              onChange={(e) => setDesignCourseCode(e.target.value)} 
              className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500" 
            />
          </div>
          {/*<div>
            <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Assessment Name</label>
            <input 
              type="text" 
              placeholder="e.g. Midterm Exam" 
              value={designAssessmentName} 
              onChange={e => setDesignAssessmentName(e.target.value)} 
              className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500" 
            />
          </div>*/}
          <div>
  <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Assessment Type</label>
  <select 
    value={designAssessmentName} 
    onChange={e => setDesignAssessmentName(e.target.value)} 
    className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500 bg-white" 
  >
    <option value="" disabled>-- Select Assessment --</option>
    <option value="Quiz">Quiz</option>
    <option value="Assignment">Assignment</option>
    <option value="Midterm Exam">Midterm Exam</option>
    <option value="Final Exam">Final Exam</option>
  </select>
</div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
        {/* Add Question Form */}
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
          <div className="flex justify-between items-center mb-6 border-b pb-4">
            <h2 className="text-xl font-bold text-gray-800">
              {editingQuestionId ? 'Edit Question' : '2. Add Questions & Criteria'}
            </h2>
          </div>
          
          <div className="space-y-5 animate-fadeIn">
            <div className="flex gap-4">
              <div className="w-1/3">
                <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Q. Number</label>
                <input type="text" placeholder="e.g. Q1" value={currentQNum} onChange={e => setCurrentQNum(e.target.value)} className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500" />
              </div>
              <div className="w-2/3">
                <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Total Marks</label>
                <input type="number" placeholder="e.g. 10" value={currentQMarks} onChange={e => setCurrentQMarks(e.target.value ? Number(e.target.value) : '')} className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Question Text</label>
              <textarea placeholder="Write the complete question here..." value={currentQText} onChange={e => setCurrentQText(e.target.value)} className="w-full border border-gray-300 rounded-lg p-3 outline-none focus:ring-2 focus:ring-blue-500 resize-none h-24" />
            </div>

            <div className="p-4 bg-blue-50/50 border border-blue-100 rounded-xl">
              <div className="flex items-center gap-2 mb-1">
                <input type="checkbox" id="isSubpart" checked={isSubpart} onChange={(e) => setIsSubpart(e.target.checked)} className="w-4 h-4 text-blue-600 cursor-pointer" />
                <label htmlFor="isSubpart" className="text-sm font-bold text-blue-900 cursor-pointer select-none">This is a sub-part of another question</label>
              </div>
              
              {isSubpart && (
                <div className="flex gap-4 animate-fadeIn mt-4">
                  <div className="w-1/3">
                    <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Part Label</label>
                    <input type="text" placeholder="e.g. a, b, i" value={partLabel} onChange={e => setPartLabel(e.target.value)} className="w-full border border-white rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 shadow-sm" />
                  </div>
                  <div className="w-2/3">
                    <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">Parent Question</label>
                    <select value={parentId} onChange={e => setParentId(e.target.value)} className="w-full border border-white rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 bg-white shadow-sm">
                      <option value="" disabled>Select Parent Question...</option>
                      {designedQuestions.filter(q => q.id !== editingQuestionId && !q.isSubpart).map(q => (
                        <option key={q.id} value={q.id}>{q.qNum} - {q.text.substring(0, 40)}...</option>
                      ))}
                    </select>
                  </div>
                </div>
              )}
            </div>

            {designCourseCLOs.length > 0 && (
              <div>
                <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">
                  Assign CLO <span className="text-gray-400 font-normal lowercase">(Optional)</span>
                </label>
                <select
                  value={currentQCloId}
                  onChange={e => setCurrentQCloId(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">— None (no CLO) —</option>
                  {designCourseCLOs.map(clo => (
                    <option key={clo.id} value={clo.id || ''}>
                      CLO{clo.clo_no} ({clo.cognitive_level}): {clo.description.substring(0, 50)}...
                    </option>
                  ))}
                </select>
                {currentQCloId && (
                  <p className="text-xs text-blue-600 mt-1 font-medium">
                    {(() => {
                      const bloom: Record<string, string> = {
                        C1:'Remembering', C2:'Understanding', C3:'Applying',
                        C4:'Analyzing', C5:'Evaluating', C6:'Creating'
                      };
                      const clo = designCourseCLOs.find(c => c.id === currentQCloId);
                      return clo ? `${clo.cognitive_level} — ${bloom[clo.cognitive_level] || ''}` : '';
                    })()}
                  </p>
                )}
              </div>
            )}

            <div className="bg-purple-50 p-4 rounded-xl border border-purple-100 shadow-sm flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-purple-800">✨ Auto-Generate Criteria</h3>
                <p className="text-xs text-purple-600 mt-0.5">Let AI build the rubric criteria based on your Question Text above.</p>
              </div>
              <button 
                onClick={handleGenerateRubricWithAI} 
                disabled={isGeneratingRubric || !currentQText.trim()}
                className={`px-5 py-2.5 font-bold rounded-lg transition shadow-sm text-sm whitespace-nowrap ${isGeneratingRubric || !currentQText.trim() ? 'bg-blue-400 text-white cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-700 text-white'}`}
              >
                {isGeneratingRubric ? '✨ Generating...' : '✨ Generate with AI'}
              </button>
            </div>
            
            <div className="bg-gray-50 p-5 rounded-xl border border-gray-200">
              <div className="flex justify-between items-center mb-4">
                <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider">Detailed Rubric Criteria</label>
                <button onClick={handleAddCriterion} className="text-xs font-bold text-blue-600 bg-blue-100 hover:bg-blue-200 px-2 py-1 rounded transition flex items-center gap-1">➕ Add Criterion</button>
              </div>

              <div className="space-y-3">
                {currentCriteria.map((criterion, index) => (
                  <div key={criterion.id} className="flex items-start gap-3 bg-white p-3 rounded-lg border border-gray-200 shadow-sm relative">
                    <button onClick={() => handleRemoveCriterion(criterion.id)} className="absolute top-2 right-2 text-red-400 hover:text-red-600" title="Remove">&times;</button>
                    <span className="text-xs font-bold text-gray-400 mt-2">{index + 1}.</span>
                    
                    <div className="flex-1 flex flex-col pr-6">
                      <input 
                        type="text" 
                        placeholder="Rubric Name (e.g. Logic)" 
                        value={criterion.rubricName} 
                        onChange={(e) => handleUpdateCriterion(criterion.id, 'rubricName', e.target.value)} 
                        className="w-full text-sm font-bold border-b border-gray-200 p-1 mb-2 outline-none focus:border-blue-500" 
                      />
                      <input 
                        type="text" 
                        placeholder="Detailed Description (e.g. Correct loop usage)" 
                        value={criterion.description} 
                        onChange={(e) => handleUpdateCriterion(criterion.id, 'description', e.target.value)} 
                        className="w-full text-sm border-b border-gray-200 p-1 outline-none focus:border-blue-500" 
                      />
                      
                      <div className="mt-3 flex items-center gap-2">
                        <input 
                          type="checkbox" 
                          id={`req-${criterion.id}`} 
                          checked={criterion.isRequired} 
                          onChange={(e) => handleUpdateCriterion(criterion.id, 'isRequired', e.target.checked)} 
                          className="cursor-pointer w-3.5 h-3.5" 
                        />
                        <label htmlFor={`req-${criterion.id}`} className="text-xs text-gray-600 font-medium cursor-pointer select-none">
                          Is this criterion required?
                        </label>
                      </div>
                    </div>
                    
                    <div className="w-20 pt-1">
                      <input 
                        type="number" 
                        placeholder="Marks" 
                        value={criterion.marks} 
                        onChange={(e) => handleUpdateCriterion(criterion.id, 'marks', e.target.value ? Number(e.target.value) : '')} 
                        className="w-full text-sm border-b border-gray-200 p-1 outline-none focus:border-blue-500 text-center" 
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <button 
              onClick={handleAddOrUpdateQuestion} 
              className="w-full bg-slate-900 hover:bg-slate-800 text-white font-bold py-3 rounded-xl transition shadow-md"
            >
              {editingQuestionId ? 'Update Manual Question' : 'Add Manual Question to Assessment'}
            </button>
            
            {editingQuestionId && (
              <button 
                onClick={() => {
                  setEditingQuestionId(null);
                  setCurrentQNum('');
                  setCurrentQText('');
                  setCurrentQMarks('');
                  setCurrentCriteria([{ id: Date.now().toString(), rubricName: '', description: '', marks: '', isRequired: true }]);
                }}
                className="w-full mt-2 bg-gray-100 hover:bg-gray-200 text-gray-600 font-bold py-2 rounded-xl transition"
              >
                Cancel Edit
              </button>
            )}
          </div>
        </div>

        {/* RIGHT: Assessment Preview */}
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200 flex flex-col h-full max-h-[800px]">
          <h2 className="text-xl font-bold text-gray-800 mb-2 border-b pb-4">
            {designSemester && designCourse && designAssessmentName 
              ? `${designCourse} - ${designAssessmentName} (${designSemester})` 
              : 'Question Paper & Rubric Preview'
            }
          </h2>
          
          <div className="flex-1 overflow-y-auto pr-2 space-y-4 py-4">
            {designedQuestions.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-gray-400">
                <span className="text-4xl mb-2">📄</span>
                <p className="font-medium">No questions added yet.</p>
              </div>
            ) : (
              designedQuestions.map((q) => (
                <div key={q.id} className="bg-blue-50/50 border border-blue-100 rounded-xl p-4">
                  <div className="flex justify-between items-start mb-2">
                   {/* <div className="flex items-center gap-2">
                      <h4 className="font-extrabold text-blue-900 text-lg">
                        {q.isSubpart ? `${q.qNum}${q.partLabel}` : q.qNum} 
                      </h4>
                      {q.isSubpart && <span className="bg-blue-100 text-blue-700 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider">Sub-part</span>}
                      <span className="text-gray-500 font-medium text-sm ml-1">({q.totalMarks} Marks)</span>
                    </div> */}
                    <div className="flex items-center gap-2">
                   <h4 className="font-extrabold text-blue-900 text-lg">
                  {q.isSubpart ? `${q.qNum}${q.partLabel}` : q.qNum} 
                           </h4>
                {q.isSubpart && <span className="bg-blue-100 text-blue-700 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider">Sub-part</span>}
                <span className="text-gray-500 font-medium text-sm ml-1">({q.totalMarks} Marks)</span>
  
                 {q.cloId && (
                 <span className="bg-purple-100 text-blue-700 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider ml-1">
                 CLO {designCourseCLOs.find(c => c.id === q.cloId)?.clo_no || '?'}
                 </span>
                 )}
                 </div>
                    <button onClick={() => handleEditQuestion(q)} className="text-blue-500 hover:text-blue-700 text-sm font-bold bg-white px-2 py-1 rounded shadow-sm border border-blue-100 transition">✏️ Edit</button>
                  </div>
                  <p className="text-sm text-gray-700 mb-4">{q.text}</p>
                  
                  <div className="bg-white rounded-lg border border-gray-100 overflow-hidden">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-gray-50">
                        <tr><th className="p-2 font-bold text-gray-500">Criteria Breakdowns</th><th className="p-2 font-bold text-gray-500 text-right">Marks</th></tr>
                      </thead>
                      <tbody className="divide-y divide-gray-50">
                        {q.criteria.map(c => (
                          <tr key={c.id}>
                            <td className="p-2">
                              <span className="font-bold text-gray-700 block">
                                {c.rubricName} 
                                {c.isRequired && <span className="text-red-500 text-[10px] ml-1 uppercase font-bold">*(Required)*</span>}
                              </span>
                              <span className="text-gray-600 block mt-0.5">{c.description}</span>
                            </td>
                            <td className="p-2 text-right font-bold text-gray-700 align-top">{c.marks}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="pt-4 border-t mt-auto">
             <button 
              onClick={handleSaveRubricToDB}
              disabled={designedQuestions.length === 0}
              className={`w-full py-3 rounded-xl font-bold transition shadow-md ${designedQuestions.length === 0 ? 'bg-gray-200 text-gray-400 cursor-not-allowed' : 'bg-emerald-600 hover:bg-emerald-700 text-white'}`}
             >
               💾 Save Question Paper & Rubric to Database
             </button>
          </div>
        </div>
      </div>
    </div>
  );
};