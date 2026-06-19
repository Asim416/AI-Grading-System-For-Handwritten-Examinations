import { api } from '../api/client';
import React, { useState, useEffect } from 'react';
import axios from 'axios'; 
import { useNavigate, useSearchParams } from 'react-router-dom'; 

// Import your newly created sub-components!
import { CourseSetupTab } from '../components/facultydashboard/CourseSetupTab';
import { DesignAssessmentTab } from '../components/facultydashboard/DesignAssessmentTab';
import { ModelAnswerTab } from '../components/facultydashboard/ModelAnswerTab';
import { UploadGradingTab } from '../components/facultydashboard/UploadGradingTab';
import { ResultsTab } from '../components/facultydashboard/ResultsTab';

// --- TYPES & INTERFACES ---
type TabMode = 'course-setup'| 'design' | 'model-answer'|'upload' | 'results';

export interface RubricCriterion {
  id: string;
  rubricName: string; 
  description: string;
  marks: number | '';
  isRequired: boolean; 
}

export interface DesignedQuestion {
  id: string;
  qNum: string;
  text: string;
  totalMarks: number | '';
  criteria: RubricCriterion[];
  isSubpart?: boolean; 
  partLabel?: string;  
  parentId?: string;
  cloId?: string;
}

export interface SavedAssessment {
  id: string;
  semester: string;
  course: string;
  courseCode?: string; 
  assessmentName: string;
  totalMarks: number;
  questions: DesignedQuestion[];
}

export interface QuestionScore {
  qNum: string;
  topic: string;
  earned: number | string;
  max: number;
  feedback: string;
  teacherFeedback?: string; 
}

export interface StudentResult {
  id: string;
  studentId: string;
  name: string;
  semester: string; 
  course: string;
  courseCode: string;
  aiScore: number;
  maxScore: number;
  detailedAiFeedback: string;
  teacherFeedback: string; 
  finalScore: number | string;
  questionBreakdown: QuestionScore[];
  question_breakdown?: QuestionScore[];
  assessmentName?: string; 
  answer_sheet_url?: string;
}

export interface Course {
  id: string;
  course_name: string;
  course_code: string;
}

export interface CLOItem {
  id?: string;
  clo_no: number;
  description: string;
  cognitive_level: string;
}

export interface PLOItem {
  id?: string;
  plo_no: number;
  description: string;
  level_of_emphasis: number;
}

export interface MappingItem {
  clo_no: number;
  plo_no: number;
}

const FacultyDashboard: React.FC = () => {
  const navigate = useNavigate(); 
  const [searchParams, setSearchParams] = useSearchParams();
  
  // --- GLOBAL STATE ---
  const [facultyName, setFacultyName] = useState<string>('Faculty Member');
  const [activeTab, _setActiveTab] = useState<TabMode>((searchParams.get('tab') as TabMode) || 'design');
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [isFromFreshGrading, setIsFromFreshGrading] = useState<boolean>(false);

  // --- SHARED DATA COLLECTIONS ---
  const [courses, setCourses] = useState<Course[]>([]);
  const [savedAssessments, setSavedAssessments] = useState<SavedAssessment[]>([]);
  const [modelAnswerAssessments, setModelAnswerAssessments] = useState<any[]>([]);
  const [isLoadingModelAnswers, setIsLoadingModelAnswers] = useState<boolean>(false);
  
  // Shared Course Setup States
  const [activeCourseId, setActiveCourseId] = useState<string>('');
  const [activeCourseName, setActiveCourseName] = useState<string>('');
  const [dbCLOs, setDbCLOs] = useState<CLOItem[]>([]);
  const [dbPLOs, setDbPLOs] = useState<PLOItem[]>([]);

  // Results State
  const [resultsData, setResultsData] = useState<StudentResult[]>(() => {
    try {
      const token = localStorage.getItem('token');
      if (!token) return [];
      const base64Url = token.split('.')[1];
      const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
      const payload = JSON.parse(decodeURIComponent(window.atob(base64).split('').map(c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)).join('')));
      const facultyId = payload.sub || payload.user_id || payload.id || 'unknown';
      const saved = localStorage.getItem(`facultyResultsData_${facultyId}`);
      return saved ? JSON.parse(saved) : [];
    } catch { return []; }
  });

  // Modal States (For Rubrics and Model Answers)
  const [showRubricModal, setShowRubricModal] = useState<'view' | 'edit' | null>(null);
  const [editingRubric, setEditingRubric] = useState<SavedAssessment | null>(null);
  const [showModelAnswerModal, setShowModelAnswerModal] = useState<'view' | 'edit' | null>(null);
  const [modalModelAnswers, setModalModelAnswers] = useState<{id: string; question_no: string; answer_text: string}[]>([]);
  const [modalMaAssessmentId, setModalMaAssessmentId] = useState<string>('');
  const [modalCLOs, setModalCLOs] = useState<CLOItem[]>([]);

  const getAuthHeaders = () => ({ headers: { Authorization: `Bearer ${localStorage.getItem('token')}` } });

  // --- GLOBAL EFFECTS ---
  // 1. JWT Parsing
  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      try {
        const base64Url = token.split('.')[1];
        const payload = JSON.parse(decodeURIComponent(window.atob(base64Url.replace(/-/g, '+').replace(/_/g, '/')).split('').map(c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)).join('')));
        if (payload.user_metadata?.full_name) setFacultyName(payload.user_metadata.full_name);
      } catch (e) { console.error(e); }
    }
  }, []);

  // 2. Fetch Initial Data (Courses, Rubrics, Model Answers)
  const fetchInitialData = async () => {
    try {
      const token = localStorage.getItem('token');
      if (!token) return; 

      // Fetch Courses
      const crsRes = await axios.get("http://localhost:8000/courses", getAuthHeaders());
      if (crsRes.data?.courses) setCourses(crsRes.data.courses);

      // Fetch Rubrics
      const rubricRes = await axios.get("http://localhost:8000/api/rubrics", getAuthHeaders());
      if (rubricRes.data?.assessments) setSavedAssessments(rubricRes.data.assessments);

      // Fetch Model Answers
      const maRes = await axios.get("http://localhost:8000/api/model-answers/saved-assessments", getAuthHeaders());
      if (maRes.data?.assessments) setModelAnswerAssessments(maRes.data.assessments);
    } catch (error) {
      console.error("Failed to load initial data:", error);
    }
  };

  useEffect(() => { fetchInitialData(); }, []);

  // 3. Load CLOs/PLOs when active course changes
  useEffect(() => {
    if (!activeCourseId) return;
    const fetchCLOsPLOs = async () => {
      try {
        const [cloRes, ploRes] = await Promise.all([
          axios.get(`http://localhost:8000/courses/${activeCourseId}/clos`, getAuthHeaders()),
          axios.get(`http://localhost:8000/courses/${activeCourseId}/plos`, getAuthHeaders()),
        ]);
        setDbCLOs(cloRes.data.clos || []);
        setDbPLOs(ploRes.data.plos || []);
      } catch (e) { console.error(e); }
    };
    fetchCLOsPLOs();
  }, [activeCourseId]);

  // 4. Load Live Results on Results Tab
  useEffect(() => {
    if (activeTab === 'results') {
      if (isFromFreshGrading) {
        setIsFromFreshGrading(false);
        return;
      }
      const fetchLiveResults = async () => {
        try {
          const res = await axios.get("http://localhost:8000/students", getAuthHeaders());
          if (res.data?.students) {
            const formattedStudents = res.data.students.map((student: any) => ({
              id: student.roll || Math.random().toString(),
              studentId: student.roll || 'Unknown',
              name: student.name || student.roll || 'Unknown Student',
              semester: student.semester || 'N/A',
              course: student.course || 'N/A',
              courseCode: student.courseCode || 'N/A',
              aiScore: student.total_awarded || 0,
              maxScore: student.total_max || 0,
              finalScore: student.total_awarded || 0,
              detailedAiFeedback: student.detailedAiFeedback || "AI Grading complete.",
              teacherFeedback: student.teacherFeedback || "",
              questionBreakdown: student.questionBreakdown || student.question_breakdown || [],
              assessmentName: student.assessment_name || 'N/A', 
              answer_sheet_url: student.answer_sheet_url || null
            }));
            setAndPersistResults(formattedStudents);
          }
        } catch (error) { console.error(error); }
      };
      fetchLiveResults();
    }
  }, [activeTab, isFromFreshGrading]);

  // --- HELPER FUNCTIONS ---
  const setActiveTab = (tab: TabMode) => {
    _setActiveTab(tab);
    setSearchParams({ tab });
  };

  const setAndPersistResults = (data: StudentResult[]) => {
    setResultsData(data);
    try {
      const token = localStorage.getItem('token');
      if (!token) return;
      const base64Url = token.split('.')[1];
      const payload = JSON.parse(decodeURIComponent(window.atob(base64Url.replace(/-/g, '+').replace(/_/g, '/')).split('').map(c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)).join('')));
      localStorage.setItem(`facultyResultsData_${payload.sub || payload.user_id || payload.id || 'unknown'}`, JSON.stringify(data));
    } catch (e) { console.error(e); }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    navigate("/"); 
  };

  // --- API ROUTE HANDLERS (Passed down to Tabs) ---
  // Course Setup Actions
  const handleCreateCourse = async (name: string, code: string) => {
    try {
      const res = await axios.post("http://localhost:8000/courses", { course_name: name, course_code: code }, getAuthHeaders());
      const newCourse = { id: res.data.course_id, course_name: name, course_code: code };
      setCourses([...courses, newCourse]);
      setActiveCourseId(res.data.course_id);
      setActiveCourseName(`${name} (${code})`);
      alert(`✅ Course "${name}" created and activated.`);
    } catch (e: any) { alert(e.response?.data?.detail || "Failed to create course."); }
  };

  const handleExtractCLOsFromPDF = async (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    const res = await axios.post(`http://localhost:8000/courses/${activeCourseId}/upload-document`, formData, { headers: { ...getAuthHeaders().headers, "Content-Type": "multipart/form-data" } });
    return res.data;
  };

  const handleSaveOBEToDB = async (clos: CLOItem[], plos: PLOItem[], mappings: MappingItem[]) => {
    await axios.post(`http://localhost:8000/courses/${activeCourseId}/obe`, { clos, plos, clo_plo_mapping: mappings }, getAuthHeaders());
    const [cloRes, ploRes] = await Promise.all([
      axios.get(`http://localhost:8000/courses/${activeCourseId}/clos`, getAuthHeaders()),
      axios.get(`http://localhost:8000/courses/${activeCourseId}/plos`, getAuthHeaders()),
    ]);
    setDbCLOs(cloRes.data.clos || []);
    setDbPLOs(ploRes.data.plos || []);
  };

  // Design Actions
  const handleSaveRubricToDB = async (payload: any) => {
    try {
      const response = await axios.post("http://localhost:8000/api/rubrics", payload, getAuthHeaders());
      setSavedAssessments([...savedAssessments, response.data.rubric]);
      alert("Rubric successfully saved to the database! You can now proceed to Upload & Grade.");
      setActiveTab('upload');
    } catch (error: any) { alert(error.response?.data?.detail || "Failed to save rubric to database."); throw error; }
  };

  // Upload Actions
  const handleStartGrading = async (rubricId: string, modelAnswerId: string, files: File[]) => {
    setIsProcessing(true);
    try {
      const activeAssessment = savedAssessments.find(a => a.id === rubricId);
      if (!activeAssessment) return;

      const formData = new FormData();
      formData.append("assessment_name", activeAssessment.assessmentName);
      formData.append("course", activeAssessment.course);
      formData.append("semester", activeAssessment.semester);
      files.forEach(file => formData.append("files", file));
      
      const startResponse = await axios.post("http://localhost:8000/grade/batch", formData, {
        headers: { "Content-Type": "multipart/form-data", ...getAuthHeaders().headers }
      });

      const jobId = startResponse.data.job_id;
      let isDone = false;
      
      while (!isDone) {
        await new Promise(resolve => setTimeout(resolve, 2000));
        const statusResponse = await axios.get(`http://localhost:8000/grade/status/${jobId}`);
        if (statusResponse.data.status === "done") {
          isDone = true;
          setIsFromFreshGrading(true);
          setAndPersistResults(statusResponse.data.results);
          setActiveTab('results');
        } else if (statusResponse.data.status === "failed") {
          isDone = true;
          alert("Grading failed: " + statusResponse.data.error);
        }
      }
    } catch (error: any) {
      console.error(error);
      alert(error.response?.data?.detail || "An error occurred during AI grading.");
    } finally {
      setIsProcessing(false);
    }
  };

  // Modal Actions
  const handleOpenModelAnswerModal = async (mode: 'view' | 'edit', assessmentId: string) => {
    setModalMaAssessmentId(assessmentId);
    setShowModelAnswerModal(mode);
    setIsLoadingModelAnswers(true);
    try {
      const response = await axios.get(`http://localhost:8000/api/model-answers/${assessmentId}`, getAuthHeaders());
      setModalModelAnswers(response.data.model_answers || []);
    } catch { setModalModelAnswers([]); } finally { setIsLoadingModelAnswers(false); }
  };

  const handleSaveModalModelAnswers = async () => {
    const assessment = savedAssessments.find(a => a.id === modalMaAssessmentId);
    if (!assessment) return;
    try {
      for (const ma of modalModelAnswers) {
        const formData = new FormData();
        formData.append("assessment_name", assessment.assessmentName);
        formData.append("course", assessment.course);
        formData.append("semester", assessment.semester);
        formData.append("question_no", ma.question_no);
        formData.append("answer_text", ma.answer_text);
        await axios.post("http://localhost:8000/api/model-answer/save", formData, getAuthHeaders());
      }
      setShowModelAnswerModal(null);
      alert("Model answers updated successfully!");
    } catch (err: any) { alert(err.response?.data?.detail || "Failed to save model answers."); }
  };

  const handleDeleteModelAnswers = async (id: string) => {
    const assessment = savedAssessments.find(a => a.id === id);
    if (!window.confirm(`Delete all model answers for "${assessment?.assessmentName}"?`)) return;
    try {
      await axios.delete(`http://localhost:8000/api/model-answers/${id}`, getAuthHeaders());
      fetchInitialData();
      alert("Model answers deleted successfully.");
    } catch (err: any) { alert(err.response?.data?.detail || "Could not delete model answers."); }
  };
  // Helper function to fetch CLOs for the modal
  const fetchModalCLOs = async (courseName: string) => {
    setModalCLOs([]);
    const courseObj = courses.find(c => c.course_name === courseName);
    if (courseObj) {
      try {
        const res = await axios.get(`http://localhost:8000/courses/${courseObj.id}/clos`, getAuthHeaders());
        setModalCLOs(res.data.clos || []);
      } catch (e) { console.error(e); }
    }
  };
  const handleViewRubric = async (id: string) => {
    const assessment = savedAssessments.find(a => a.id === id);
    if (assessment) { setEditingRubric(JSON.parse(JSON.stringify(assessment))); setShowRubricModal('view');
      await fetchModalCLOs(assessment.course);
     }
  };

  const handleEditRubric = async (id: string) => {
    const assessment = savedAssessments.find(a => a.id === id);
    if (assessment) { setEditingRubric(JSON.parse(JSON.stringify(assessment))); setShowRubricModal('edit');
      await fetchModalCLOs(assessment.course);
     }
  };

  const handleDeleteRubric = async (id: string) => {
    const assessment = savedAssessments.find(a => a.id === id);
    if (!window.confirm(`Permanently delete "${assessment?.assessmentName}"?`)) return;
    try {
      await axios.delete(`http://localhost:8000/api/rubrics/${id}`, getAuthHeaders());
      setSavedAssessments(savedAssessments.filter(a => a.id !== id));
      alert("Rubric deleted successfully.");
    } catch (error: any) { alert(error.response?.data?.detail || "Failed to delete rubric."); }
  };

  const handleSaveEditedRubric = async () => {
    if (!editingRubric) return;
    const totalCalculatedMarks = editingRubric.questions.filter(q => !q.isSubpart).reduce((acc, q) => acc + (Number(q.totalMarks) || 0), 0);
    const payload = { ...editingRubric, totalMarks: totalCalculatedMarks };
    try {
      const response = await axios.put(`http://localhost:8000/api/rubrics/${editingRubric.id}`, payload, getAuthHeaders());
      setSavedAssessments(savedAssessments.map(a => a.id === response.data.rubric.id ? { ...a, ...response.data.rubric } : a));
      setShowRubricModal(null);
      alert("Rubric updated successfully!");
    } catch (error: any) { alert(error.response?.data?.detail || "Failed to update rubric."); }
  };

  // Helpers for Modals
  const resolveQMarks = (q: DesignedQuestion): number => q.totalMarks && Number(q.totalMarks) > 0 ? Number(q.totalMarks) : q.criteria.reduce((sum, c) => sum + (Number(c.marks) || 0), 0);
  const resolveGrandTotal = (): number => editingRubric?.questions.some(q => q.isSubpart) ? editingRubric.questions.filter(q => q.isSubpart).reduce((acc, q) => acc + resolveQMarks(q), 0) : editingRubric?.questions.reduce((acc, q) => acc + resolveQMarks(q), 0) || 0;

  // --- RENDER ---
  return (
    <div className="flex h-screen bg-gray-50 font-sans relative">
      
      {/* LEFT SIDEBAR */}
      <aside className="w-64 bg-blue-900 text-white flex flex-col shadow-xl z-10">
        <div className="p-6 text-2xl font-bold border-b border-blue-800 text-center tracking-wide flex flex-col items-center">
          Faculty Dashboard
        </div>
        <div className="px-6 py-4 text-center border-b border-blue-800">
          <p className="font-bold text-lg">{facultyName}</p>
          <p className="text-blue-300 text-sm">Instructor</p>
        </div>
        <nav className="flex-1 p-4 space-y-3 mt-4 flex flex-col">
          {[
            { id: 'course-setup', label: 'Course & OBE Setup' },
            { id: 'design', label: 'Design Assessment' },
            { id: 'model-answer', label: 'Design Model Answer' },
            { id: 'upload', label: 'Upload & Grade' },
            { id: 'results', label: 'Results' }
          ].map(tab => (
            <button key={tab.id} onClick={() => setActiveTab(tab.id as TabMode)} className={`w-full text-left px-4 py-3 rounded-lg font-medium transition flex items-center gap-3 ${activeTab === tab.id ? 'bg-white/10 shadow-md text-white border border-white/20' : 'text-blue-200 hover:bg-blue-800/50'}`}>
              {tab.label}
            </button>
          ))}
        </nav>
        <div className="p-4 border-t border-blue-800 mt-auto">
          <button onClick={handleLogout} className="w-full flex items-center justify-center gap-2 px-4 py-3 text-red-300 hover:text-red-100 hover:bg-red-500/20 rounded-lg transition font-bold">Logout</button>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 flex flex-col h-screen overflow-y-auto">
        <header className="bg-white p-6 shadow-sm border-b border-gray-200">
          <h1 className="text-3xl font-bold text-gray-800">
            {activeTab === 'course-setup' ? 'Course & CLO/PLO Setup' : activeTab === 'design' ? 'Design Paper & Rubric' : activeTab === 'model-answer' ? 'Design Model Answer' : activeTab === 'upload' ? 'Initialize AI Grading' : 'Review Graded Results'}
          </h1>
          <p className="text-gray-500 mt-1">
            {activeTab === 'course-setup' ? 'Create courses, define CLOs & PLOs, and configure OBE structure.' : activeTab === 'design' ? 'Build your assessment question by question with structured grading criteria.' : activeTab === 'model-answer' ? 'Write model answers for each question of your designed assessments.' : activeTab === 'upload' ? 'Select a designed assessment and upload student answer sheets for evaluation.' : `Reviewing AI evaluated submissions.`}
          </p>
        </header>

        <div className="p-8 w-full space-y-6">
          
          {activeTab === 'course-setup' && (
            <CourseSetupTab 
              courses={courses} activeCourseId={activeCourseId} activeCourseName={activeCourseName} 
              dbCLOs={dbCLOs} dbPLOs={dbPLOs} setActiveCourseId={setActiveCourseId} setActiveCourseName={setActiveCourseName}
              onCreateCourse={handleCreateCourse} onExtractCLOs={handleExtractCLOsFromPDF} onSaveOBE={handleSaveOBEToDB}
            />
          )}

          {activeTab === 'design' && (
            <DesignAssessmentTab 
              courses={courses} getAuthHeaders={getAuthHeaders} onSaveRubric={handleSaveRubricToDB} 
            />
          )}

          {activeTab === 'model-answer' && (
            <ModelAnswerTab 
              savedAssessments={savedAssessments} 
              onSaveSuccess={() => { fetchInitialData(); setActiveTab('upload'); }} 
            />
          )}

          {activeTab === 'upload' && (
            <UploadGradingTab 
              savedAssessments={savedAssessments} modelAnswerAssessments={modelAnswerAssessments} isLoadingModelAnswers={isLoadingModelAnswers} isProcessing={isProcessing}
              onStartGrading={handleStartGrading} onViewModelAnswer={(id) => handleOpenModelAnswerModal('view', id)} onEditModelAnswer={(id) => handleOpenModelAnswerModal('edit', id)}
              onDeleteModelAnswer={handleDeleteModelAnswers} onViewRubric={handleViewRubric} onEditRubric={handleEditRubric} onDeleteRubric={handleDeleteRubric}
            />
          )}

          {activeTab === 'results' && (
            <ResultsTab 
              resultsData={resultsData} onUpdateResults={setAndPersistResults} getAuthHeaders={getAuthHeaders} 
            />
          )}

        </div>
      </main>

      {/* ========================================= */}
      {/* GLOBAL MODALS                             */}
      {/* ========================================= */}
      {showRubricModal && editingRubric && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-4xl flex flex-col max-h-[90vh] overflow-hidden">
            <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-white shadow-sm">
              <div>
                <span className={`text-xs font-bold uppercase tracking-wider px-2 py-1 rounded mr-2 ${showRubricModal === 'edit' ? 'bg-amber-100 text-amber-700' : 'bg-blue-100 text-blue-700'}`}>
                  {showRubricModal === 'edit' ? 'Edit Mode' : 'View Mode'}
                </span>
                <h2 className="text-2xl font-extrabold text-gray-800 mt-2">{editingRubric.course} — {editingRubric.assessmentName} <span className="text-gray-400 font-semibold text-lg">({editingRubric.semester})</span></h2>
                <p className="text-sm text-gray-500 mt-0.5">Total Marks: <span className="font-bold text-gray-700">{resolveGrandTotal()}</span></p>
              </div>
              <button onClick={() => { setShowRubricModal(null); setEditingRubric(null); }} className="text-gray-400 hover:text-gray-600 text-3xl font-bold leading-none">&times;</button>
            </div>
            
            <div className="flex-1 overflow-y-auto p-6 space-y-4 bg-slate-50">
              {editingRubric.questions.length === 0 ? (
                <p className="text-center text-gray-400 py-12">No questions in this rubric.</p>
              ) : (
                editingRubric.questions.map((q, qIdx) => (
                  <div key={q.id} className="bg-blue-50/50 border border-blue-100 rounded-xl p-5">
                    <div className="flex justify-between items-start mb-3">
                      <div className="flex items-center gap-2 flex-1 min-w-0">
                        <h4 className="font-extrabold text-blue-900 text-lg shrink-0">{q.isSubpart ? `${q.qNum}${q.partLabel ?? ''}` : q.qNum}</h4>
                        {q.isSubpart && <span className="bg-blue-100 text-blue-700 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider">Sub-part</span>}
                        {/* ✅ FIX: Display the assigned CLO dynamically in the Modal */}
                        {showRubricModal === 'edit' ? (
                         <select
                         value={q.cloId || ""}
                         onChange={(e) => {
                         const updated = { ...editingRubric };
                         updated.questions[qIdx].cloId = e.target.value;
                          setEditingRubric({ ...updated });
                            }}
                         className="text-xs border border-blue-200 rounded px-1.5 py-0.5 outline-none focus:border-blue-400 text-blue-700 bg-white ml-1"
                           >
                         <option value="">-- No CLO --</option>
                         {modalCLOs.map(c => (
                        <option key={c.id} value={c.id}>CLO {c.clo_no}</option>
                       ))}
                     </select>
                       ) : (
                        q.cloId && (
                        <span className="bg-purple-100 text-purple-700 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider ml-1">
                          CLO {modalCLOs.find(c => c.id === q.cloId)?.clo_no || '?'}
                        </span>)
                        )}
                        {showRubricModal === 'edit' ? (
                          <div className="flex items-center gap-1 ml-1">
                            <span className="text-gray-400 text-sm">(</span>
                            <input type="number" value={resolveQMarks(q) || ''} onChange={(e) => {
                              const updated = { ...editingRubric };
                              updated.questions[qIdx].totalMarks = e.target.value ? Number(e.target.value) : '';
                              const thisQ = updated.questions[qIdx];
                              if (thisQ.isSubpart && thisQ.parentId) {
                                const parentIdx = updated.questions.findIndex(parent => parent.id === thisQ.parentId);
                                if (parentIdx !== -1) {
                                  const siblingSubparts = updated.questions.filter(sub => sub.isSubpart && sub.parentId === thisQ.parentId);
                                  const newParentTotal = siblingSubparts.reduce((sum, sub) => sum + (Number(sub.totalMarks) || 0), 0);
                                  updated.questions[parentIdx].totalMarks = newParentTotal;
                                  const parentCriteria = updated.questions[parentIdx].criteria;
                                  if (parentCriteria.length === 1) updated.questions[parentIdx].criteria[0].marks = newParentTotal;
                                  else if (parentCriteria.length > 1) {
                                    const oldTotal = parentCriteria.reduce((s, c) => s + (Number(c.marks) || 0), 0);
                                    if (oldTotal > 0) updated.questions[parentIdx].criteria = parentCriteria.map(c => ({ ...c, marks: Math.round(((Number(c.marks) || 0) / oldTotal) * newParentTotal * 100) / 100 }));
                                    else updated.questions[parentIdx].criteria = parentCriteria.map(c => ({ ...c, marks: newParentTotal / parentCriteria.length }));
                                  }
                                }
                              }
                              setEditingRubric({ ...updated });
                            }} className="w-16 text-sm border border-blue-200 bg-white rounded px-1.5 py-0.5 outline-none focus:ring-2 focus:ring-blue-400 text-center font-bold text-blue-900" placeholder="Marks" />
                            <span className="text-gray-400 text-sm">Marks)</span>
                          </div>
                        ) : <span className="text-gray-500 font-medium text-sm">({resolveQMarks(q)} Marks)</span>}
                      </div>
                      {showRubricModal === 'view' && <button onClick={() => setShowRubricModal('edit')} className="text-blue-500 hover:text-blue-700 text-sm font-bold bg-white px-2 py-1 rounded shadow-sm border border-blue-100 transition shrink-0">✏️ Edit</button>}
                    </div>
                    {showRubricModal === 'edit' ? (
                      <textarea value={q.text} onChange={(e) => { const updated = { ...editingRubric }; updated.questions[qIdx].text = e.target.value; setEditingRubric({ ...updated }); }} className="w-full text-sm border border-blue-200 bg-white rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-400 resize-none h-16 mb-4" />
                    ) : <p className="text-sm text-gray-700 mb-4">{q.text}</p>}
                    <div className="bg-white rounded-lg border border-gray-100 overflow-hidden">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-gray-50"><tr><th className="p-2 font-bold text-gray-500">Criteria Breakdowns</th><th className="p-2 font-bold text-gray-500 text-right">Marks</th></tr></thead>
                        <tbody className="divide-y divide-gray-50">
                          {q.criteria.map((c, cIdx) => (
                            <tr key={c.id}>
                              <td className="p-2">
                                {showRubricModal === 'edit' ? (
                                  <div className="space-y-1">
                                    <input type="text" value={c.rubricName} onChange={(e) => { const updated = { ...editingRubric }; updated.questions[qIdx].criteria[cIdx].rubricName = e.target.value; setEditingRubric({ ...updated }); }} placeholder="Criterion name" className="w-full border-b border-gray-300 p-1 outline-none focus:border-blue-400 text-xs font-bold bg-transparent" />
                                    <input type="text" value={c.description} onChange={(e) => { const updated = { ...editingRubric }; updated.questions[qIdx].criteria[cIdx].description = e.target.value; setEditingRubric({ ...updated }); }} placeholder="Description" className="w-full border-b border-gray-300 p-1 outline-none focus:border-blue-400 text-xs bg-transparent" />
                                    
                                  </div>
                                ) : <><span className="font-bold text-gray-700 block">{c.rubricName}{c.isRequired && <span className="text-red-500 text-[10px] ml-1 font-bold">*(Required)*</span>}</span><span className="text-gray-600 block mt-0.5">{c.description}</span></>}
                              </td>
                              <td className="p-2 text-right font-bold text-gray-700 align-top">
                                {showRubricModal === 'edit' ? (
                                  <input type="number" value={c.marks} onChange={(e) => {
                                    const updated = { ...editingRubric };
                                    updated.questions[qIdx].criteria[cIdx].marks = e.target.value ? Number(e.target.value) : '';
                                    updated.questions[qIdx].totalMarks = updated.questions[qIdx].criteria.reduce((sum, crit) => sum + (Number(crit.marks) || 0), 0);
                                    const thisQ = updated.questions[qIdx];
                                    if (thisQ.isSubpart && thisQ.parentId) {
                                      const parentIdx = updated.questions.findIndex(parent => parent.id === thisQ.parentId);
                                      if (parentIdx !== -1) {
                                        const siblingSubparts = updated.questions.filter(sub => sub.isSubpart && sub.parentId === thisQ.parentId);
                                        const newParentTotal = siblingSubparts.reduce((sum, sub) => sum + (Number(sub.totalMarks) || 0), 0);
                                        updated.questions[parentIdx].totalMarks = newParentTotal;
                                        const parentCriteria = updated.questions[parentIdx].criteria;
                                        if (parentCriteria.length === 1) updated.questions[parentIdx].criteria[0].marks = newParentTotal;
                                        else if (parentCriteria.length > 1) {
                                          const oldTotal = parentCriteria.reduce((s, cr) => s + (Number(cr.marks) || 0), 0);
                                          if (oldTotal > 0) updated.questions[parentIdx].criteria = parentCriteria.map(cr => ({ ...cr, marks: Math.round(((Number(cr.marks) || 0) / oldTotal) * newParentTotal * 100) / 100 }));
                                          else updated.questions[parentIdx].criteria = parentCriteria.map(cr => ({ ...cr, marks: newParentTotal / parentCriteria.length }));
                                        }
                                      }
                                    }
                                    setEditingRubric({ ...updated });
                                  }} className="w-16 border-b border-gray-300 p-1 outline-none focus:border-blue-400 text-xs text-center bg-transparent" />
                                ) : c.marks}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))
              )}
            </div>
            
            <div className="p-5 border-t border-gray-100 flex justify-end gap-3 bg-white">
              <button onClick={() => { setShowRubricModal(null); setEditingRubric(null); }} className="px-6 py-2.5 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold rounded-xl transition">{showRubricModal === 'edit' ? 'Cancel' : 'Close'}</button>
              {showRubricModal === 'edit' && <button onClick={handleSaveEditedRubric} className="px-8 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow transition">💾 Save Changes</button>}
            </div>
          </div>
        </div>
      )}

      {showModelAnswerModal && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl flex flex-col max-h-[90vh] overflow-hidden">
            <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-white shadow-sm">
              <div>
                <span className={`text-xs font-bold uppercase tracking-wider px-2 py-1 rounded mr-2 ${showModelAnswerModal === 'edit' ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'}`}>
                  {showModelAnswerModal === 'edit' ? 'Edit Mode' : 'View Mode'}
                </span>
                <h2 className="text-2xl font-extrabold text-gray-800 mt-2">{savedAssessments.find(a => a.id === modalMaAssessmentId)?.assessmentName || 'Model Answers'}</h2>
                <p className="text-sm text-gray-500 mt-0.5">{savedAssessments.find(a => a.id === modalMaAssessmentId)?.course} — {savedAssessments.find(a => a.id === modalMaAssessmentId)?.semester}</p>
              </div>
              <button onClick={() => { setShowModelAnswerModal(null); setModalModelAnswers([]); }} className="text-gray-400 hover:text-gray-600 text-3xl font-bold leading-none">&times;</button>
            </div>
            
            <div className="flex-1 overflow-y-auto p-6 space-y-4 bg-slate-50">
              {isLoadingModelAnswers ? (
                <div className="flex flex-col items-center justify-center py-16 text-emerald-500 gap-3">
                  <svg className="animate-spin w-8 h-8" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/></svg>
                  <p className="font-semibold text-gray-500">Loading model answers...</p>
                </div>
              ) : modalModelAnswers.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-16 text-gray-400">
                  <span className="text-5xl mb-3">📭</span>
                  <p className="font-bold text-gray-500 text-lg">No model answers found</p>
                  <p className="text-sm mt-1">No model answers have been saved for this assessment yet.</p>
                </div>
              ) : (
                modalModelAnswers.map((ma, idx) => (
                  <div key={ma.id || idx} className="bg-white rounded-xl border border-emerald-100 shadow-sm overflow-hidden">
                    <div className="px-5 py-3 bg-emerald-50 border-b border-emerald-100 flex items-center gap-2"><span className="font-extrabold text-emerald-800 text-base">Question {ma.question_no}</span></div>
                    <div className="p-5">
                      {showModelAnswerModal === 'edit' ? (
                        <textarea value={ma.answer_text} onChange={(e) => { const updated = [...modalModelAnswers]; updated[idx] = { ...updated[idx], answer_text: e.target.value }; setModalModelAnswers(updated); }} className="w-full text-sm border border-emerald-200 bg-white rounded-lg p-3 outline-none focus:ring-2 focus:ring-emerald-400 resize-none min-h-[120px] text-gray-700 leading-relaxed" />
                      ) : <p className="text-gray-700 text-sm leading-relaxed whitespace-pre-wrap">{ma.answer_text}</p>}
                    </div>
                  </div>
                ))
              )}
            </div>
            
            <div className="p-5 border-t border-gray-100 flex justify-end gap-3 bg-white">
              <button onClick={() => { setShowModelAnswerModal(null); setModalModelAnswers([]); }} className="px-6 py-2.5 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold rounded-xl transition">{showModelAnswerModal === 'edit' ? 'Cancel' : 'Close'}</button>
              {showModelAnswerModal === 'edit' && <button onClick={handleSaveModalModelAnswers} className="px-8 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow transition">💾 Save Changes</button>}
            </div>
          </div>
        </div>
      )}

    </div>
  );
};

export default FacultyDashboard;