import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

// --- TYPES ---
type AssessmentFilter = 'All' | 'Midterm' | 'Final Term';

interface QuestionScore {
  qNum: string;
  topic: string;
  earned: number;
  max: number;
  feedback: string;
  teacherFeedback?: string;
}

interface Assessment {
  id: string;
  semester: string;
  course: string;
  courseCode: string;
  assessmentType: 'Midterm' | 'Final Term';
  assessmentName: string;
  datePublished: string;
  score: number;
  maxScore: number;
  aiFeedback: string;
  teacherFeedback: string;
  questionBreakdown: QuestionScore[];
  status: 'excellent' | 'average' | 'poor';
}

const StudentDashboard: React.FC = () => {
  const navigate = useNavigate();

  // --- STATE MANAGEMENT ---
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [studentName, setStudentName] = useState<string>('');
  const [studentRoll, setStudentRoll] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // MODAL STATES
  const [selectedAssessment, setSelectedAssessment] = useState<Assessment | null>(null);
  const [selectedQuestion, setSelectedQuestion] = useState<QuestionScore | null>(null);

  // Answer Sheet & Student Answers states
const [showAnswerTextModal, setShowAnswerTextModal] = useState<boolean>(false);
const [allAnswerTexts, setAllAnswerTexts] = useState<{question_no: string, answer_text: string}[]>([]);
const [isLoadingAnswers, setIsLoadingAnswers] = useState<boolean>(false);
const [answerSheetUrl, setAnswerSheetUrl] = useState<string | null>(null);

  // FILTER STATES
  // FIX: Default to 'All Semesters' — do NOT auto-select any semester.
  // Previously the useEffect was overriding this to sems[0], which caused
  // Student B's results to be hidden if their semester wasn't first in the list.
  const [selectedSemester, setSelectedSemester] = useState<string>('All Semesters');
  const [selectedCourseFilter, setSelectedCourseFilter] = useState<string>('All Courses');
  const [assessmentFilter, setAssessmentFilter] = useState<AssessmentFilter>('All');

  // --- FETCH DATA FROM BACKEND ---
  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const token = localStorage.getItem('token');
        if (!token) {
          navigate('/');
          return;
        }

        const response = await fetch('http://localhost:8000/api/student/dashboard', {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (!response.ok) {
          if (response.status === 401) {
            // Token expired or invalid — redirect to login
            localStorage.removeItem('token');
            localStorage.removeItem('role');
            navigate('/');
            return;
          }
          throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();
        setStudentName(data.studentName ?? '');
        setStudentRoll(data.studentRoll ?? '');

        // FIX: Normalise assessments — guard against null/undefined from backend
        const fetchedAssessments: Assessment[] = (data.assessments ?? []).map((a: Assessment) => ({
          ...a,
          questionBreakdown: a.questionBreakdown ?? [],
        }));
        setAssessments(fetchedAssessments);

        // FIX REMOVED: The old code did:
        //   if (data.assessments.length > 0) {
        //     const sems = Array.from(new Set(...));
        //     if (sems.length > 0) setSelectedSemester(sems[0] as string);
        //   }
        // This silently filtered out results for any student whose assessments
        // weren't in that first semester. We now leave selectedSemester as
        // 'All Semesters' so every student always sees all their results.

      } catch (error) {
        console.error('Error fetching dashboard:', error);
      } finally {
        setIsLoading(false);
      }
    };

    fetchDashboardData();
  }, [navigate]);

  // --- HANDLERS ---
  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('role');
    navigate('/');
  };

  const handleSemesterChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setSelectedSemester(e.target.value);
    setSelectedCourseFilter('All Courses');
  };

  const closeFeedbackModal = () => {
    setSelectedAssessment(null);
    setSelectedQuestion(null);
  };
  const handleViewStudentAnswers = async () => {
  if (!studentRoll) return;
  setIsLoadingAnswers(true);
  setShowAnswerTextModal(true);
  try {
    const token = localStorage.getItem('token');
    const response = await fetch(
      `http://localhost:8000/students/${studentRoll}/answers`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    const data = await response.json();
    setAllAnswerTexts(data.answers || []);
  } catch (error) {
    console.error('Error fetching answers:', error);
    setAllAnswerTexts([]);
  } finally {
    setIsLoadingAnswers(false);
  }
};

const handleViewAnswerSheet = async () => {
  if (!studentRoll) return;
  try {
    const token = localStorage.getItem('token');
    const response = await fetch(
      `http://localhost:8000/students/${studentRoll}/answer-sheet-url`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    if (!response.ok) {
      alert('Answer sheet not available.');
      return;
    }
    const data = await response.json();
    if (data.url) {
      window.open(data.url, '_blank');
    } else {
      alert('Answer sheet not available.');
    }
  } catch (error) {
    console.error('Error fetching answer sheet URL:', error);
    alert('Could not load answer sheet.');
  }
};

  const getProgressColor = (status: string) => {
    if (status === 'excellent') return 'bg-emerald-500';
    if (status === 'average') return 'bg-amber-500';
    return 'bg-rose-500';
  };

  // --- DERIVED DATA FOR UI ---
  const availableSemesters = Array.from(new Set(assessments.map((a) => a.semester)))
    .sort()
    .reverse();

  const availableCoursesForSemester = Array.from(
    new Set(
      assessments
        .filter(
          (a) => selectedSemester === 'All Semesters' || a.semester === selectedSemester
        )
        .map((a) => a.course)
    )
  );

  const filteredAssessments = assessments.filter((assessment) => {
    const matchSemester =
      selectedSemester === 'All Semesters' || assessment.semester === selectedSemester;
    const matchCourse =
      selectedCourseFilter === 'All Courses' || assessment.course === selectedCourseFilter;
    const matchType =
      assessmentFilter === 'All' || assessment.assessmentType === assessmentFilter;
    return matchSemester && matchCourse && matchType;
  });

  const totalEarned = assessments.reduce((sum, a) => sum + a.score, 0);
  const totalMax = assessments.reduce((sum, a) => sum + a.maxScore, 0);
  const overallAverage = totalMax > 0 ? ((totalEarned / totalMax) * 100).toFixed(1) : '0.0';

  // --- SKELETON LOADER (replaces full-page block) ---
  // FIX: Instead of replacing the whole screen with a spinner, we render the
  // shell of the dashboard immediately and show subtle pulsing skeletons
  // inside the content area. This feels much faster and less jarring.
  const SkeletonCard = () => (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 flex flex-col gap-4 animate-pulse">
      <div className="flex justify-between">
        <div className="h-5 bg-gray-200 rounded w-20" />
        <div className="h-4 bg-gray-100 rounded w-16" />
      </div>
      <div className="h-6 bg-gray-200 rounded w-3/4" />
      <div className="h-4 bg-gray-100 rounded w-1/2" />
      <div className="mt-auto">
        <div className="h-8 bg-gray-200 rounded w-24 mb-2" />
        <div className="w-full bg-gray-100 rounded-full h-2.5" />
      </div>
      <div className="h-10 bg-gray-100 rounded-xl" />
    </div>
  );

  return (
    <div className="flex h-screen bg-gray-50 font-sans relative">

      {/* DETAILED FEEDBACK MODAL */}
      {selectedAssessment && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-5xl flex flex-col max-h-[90vh] animate-fadeIn overflow-hidden">

            {/* Modal Header */}
            <div className="p-6 border-b border-gray-100 flex justify-between items-start bg-white z-10 shadow-sm relative">
              <div>
                <div className="flex items-center gap-3">
                  <span className="text-xs font-bold text-blue-600 uppercase tracking-wider bg-blue-50 px-2 py-1 rounded">
                    {selectedAssessment.courseCode}
                  </span>
                  <span className="text-xs font-bold text-purple-600 uppercase tracking-wider bg-purple-50 px-2 py-1 rounded">
                    {selectedAssessment.assessmentType}
                  </span>
                </div>
                <h2 className="text-3xl font-extrabold text-gray-800 mt-2">
                  {selectedAssessment.assessmentName}
                </h2>
                <p className="text-sm text-gray-500 mt-1">
                  Published: {selectedAssessment.datePublished}
                </p>
              </div>
              <div className="text-right">
                <p className="text-sm text-gray-500 font-bold uppercase tracking-wider mb-1">Final Score</p>
                <div className="flex items-baseline justify-end gap-1">
                  <p className="text-4xl font-extrabold text-gray-900">{selectedAssessment.score}</p>
                  <p className="text-xl text-gray-400 font-bold">/ {selectedAssessment.maxScore}</p>
                </div>
              </div>
            </div>

            {/* Modal Body */}
            <div className="flex-1 overflow-y-auto p-6 bg-slate-50">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 h-full">

                {/* LEFT COLUMN: Question Breakdown */}
                <div className="space-y-4 flex flex-col h-full">
                  {/* Action Buttons ABOVE Score Breakdown */}
  <div className="flex items-center gap-3">
    <button
      onClick={handleViewAnswerSheet}
      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-bold text-sm rounded-lg border border-indigo-200 transition"
    >
       View Original Answer Sheet
    </button>
    <button
      onClick={handleViewStudentAnswers}
      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-violet-50 hover:bg-violet-100 text-violet-700 font-bold text-sm rounded-lg border border-violet-200 transition"
    >
     View Your Answers Text
    </button>
  </div>

                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xl">📊</span>
                      <h3 className="text-lg font-bold text-gray-800">Score Breakdown</h3>
                    </div>
                    <span className="text-xs font-semibold text-blue-500 animate-pulse">
                      Click a row for details 👇
                    </span>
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
                        {selectedAssessment.questionBreakdown.map((q, idx) => {
                          const isSelected = selectedQuestion?.qNum === q.qNum;
                          const lostMarks = q.earned < q.max;
                          return (
                            <tr
                              key={idx}
                              onClick={() => setSelectedQuestion(q)}
                              className={`transition cursor-pointer border-l-4 
                                ${isSelected
                                  ? 'bg-blue-50 border-l-blue-500'
                                  : 'hover:bg-gray-50 border-l-transparent'
                                }`}
                            >
                              <td className={`p-3 font-bold ${isSelected ? 'text-blue-700' : 'text-gray-700'}`}>
                                {q.qNum}
                              </td>
                              <td className={`p-3 text-sm font-medium ${isSelected ? 'text-blue-700' : 'text-gray-600'}`}>
                                {q.topic}
                              </td>
                              <td className="p-3 text-right font-bold flex items-center justify-end gap-2">
                                {lostMarks && !isSelected && (
                                  <span className="text-[10px] bg-amber-100 text-amber-700 px-1.5 py-0.5 rounded" title="Marks Deducted">
                                    ⚠️
                                  </span>
                                )}
                                <div>
                                  <span className={q.earned === q.max ? 'text-emerald-600' : 'text-amber-600'}>
                                    {q.earned}
                                  </span>
                                  <span className="text-gray-400 text-xs ml-1">/ {q.max}</span>
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                      <tfoot className="bg-gray-50 border-t border-gray-200">
                        <tr>
                          <td colSpan={2} className="p-3 text-right font-bold text-gray-600 uppercase text-xs">
                            Total
                          </td>
                          <td className="p-3 text-right font-extrabold text-gray-900">
                            {selectedAssessment.score} / {selectedAssessment.maxScore}
                          </td>
                        </tr>
                      </tfoot>
                    </table>
                  </div>
                  
                </div>

                {/* RIGHT COLUMN: Question Feedback */}
                <div className="space-y-6 relative h-full">
                  {selectedQuestion ? (
                    <div className="animate-fadeIn h-full flex flex-col">
                      <div className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden flex-1 flex flex-col">
                        <div
                          className={`p-5 border-b flex justify-between items-center ${
                            selectedQuestion.earned === selectedQuestion.max
                              ? 'bg-emerald-50 border-emerald-100'
                              : 'bg-amber-50 border-amber-100'
                          }`}
                        >
                          <div>
                            <p className="text-xs font-bold text-gray-500 uppercase tracking-wider">
                              {selectedQuestion.qNum}
                            </p>
                            <h3 className="text-xl font-extrabold text-gray-800">{selectedQuestion.topic}</h3>
                          </div>
                          <div className="text-right bg-white px-3 py-1.5 rounded-lg shadow-sm border border-gray-100">
                            <span
                              className={`text-2xl font-extrabold ${
                                selectedQuestion.earned === selectedQuestion.max
                                  ? 'text-emerald-600'
                                  : 'text-amber-600'
                              }`}
                            >
                              {selectedQuestion.earned}
                            </span>
                            <span className="text-gray-400 font-bold"> / {selectedQuestion.max}</span>
                          </div>
                        </div>

                        <div className="p-6 flex-1 bg-gray-50 flex flex-col gap-6">
                          <div>
                            <p className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">
                              AI Reasoning & Feedback
                            </p>
                            <div className="bg-white p-5 rounded-lg border border-gray-200 text-gray-700 text-sm leading-relaxed shadow-sm">
                              {selectedQuestion.feedback}
                            </div>
                          </div>

                          <div className="flex-1 flex flex-col">
                            <p className="text-sm font-bold text-gray-500 uppercase tracking-wider mb-2">
                              Instructor Feedback
                            </p>
                            <textarea
                              readOnly
                              value={selectedQuestion.teacherFeedback || ''}
                              className="flex-1 w-full bg-amber-50/30 p-4 rounded-lg border border-amber-200 text-gray-800 text-sm leading-relaxed shadow-sm outline-none resize-none min-h-[100px] italic"
                              placeholder="No additional feedback provided for this question."
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="h-full flex items-center justify-center text-gray-400 text-sm font-medium">
                      ← Select a question row to see feedback
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            {/* Modal Footer */}
<div className="p-5 border-t border-gray-100 flex justify-end bg-white z-10">
 
      

  {/* Right side — close button */}
  <button
    onClick={closeFeedbackModal}
    className="px-8 py-2.5 bg-gray-900 hover:bg-gray-800 text-white font-bold rounded-xl shadow-md transition"
  >
    Close Details
  </button>
</div>
    
          </div>
          {/* ========================================= */}
{/* STUDENT ANSWERS MODAL                     */}
{/* ========================================= */}
{showAnswerTextModal && (
  <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-[60] p-4">
    <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl flex flex-col max-h-[85vh] overflow-hidden">

      {/* Header */}
      <div className="p-6 border-b border-gray-100 flex justify-between items-center bg-white shadow-sm">
        <div>
          <h2 className="text-2xl font-extrabold text-gray-800">My Written Answers</h2>
          <p className="text-sm text-gray-500 mt-0.5">
            {studentName} — {studentRoll}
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
            <p className="font-semibold text-gray-500">Loading your answers...</p>
          </div>
        ) : allAnswerTexts.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-gray-400">
            <span className="text-5xl mb-3">📭</span>
            <p className="font-bold text-gray-500 text-lg">No answers found</p>
            <p className="text-sm mt-1">No answer text was recorded for your submission.</p>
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
        </div>
      )}

      {/* LEFT SIDEBAR */}
      <aside className="w-64 bg-blue-900 text-white flex flex-col shadow-xl z-10">
        <div className="p-6 text-2xl font-bold border-b border-blue-800 text-center tracking-wide flex flex-col items-center">
          <div className="w-16 h-16 bg-white/20 rounded-full mb-3 flex items-center justify-center text-3xl">
            👨‍🎓
          </div>
          Student Dashboard
        </div>

        <div className="px-6 py-4 text-center border-b border-blue-800">
          {/* FIX: Show skeleton placeholders instead of 'Loading...' text */}
          {isLoading ? (
            <div className="animate-pulse space-y-2 flex flex-col items-center">
              <div className="h-5 bg-blue-700 rounded w-32" />
              <div className="h-4 bg-blue-800 rounded w-20" />
            </div>
          ) : (
            <>
              <p className="font-bold text-lg">{studentName}</p>
              <p className="text-blue-300 text-sm">{studentRoll}</p>
            </>
          )}
        </div>

        <nav className="flex-1 p-4 space-y-3 mt-2">
          <div className="w-full text-left px-4 py-3 rounded-lg font-bold transition flex items-center gap-3 bg-white/10 shadow-md text-white border border-white/20">
            My Grades
          </div>
        </nav>
        <div className="p-4 border-t border-blue-800 mt-auto">
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-4 py-3 text-red-300 hover:text-red-100 hover:bg-red-500/20 rounded-lg transition font-bold"
          >
            Logout
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 flex flex-col h-screen overflow-y-auto">
        <header className="bg-white p-8 shadow-sm border-b border-gray-200 flex justify-between items-center z-0">
          <div>
            <h1 className="text-3xl font-extrabold text-gray-800 tracking-tight">Welcome back</h1>
            <p className="text-gray-500 mt-2 font-medium">
              Here is a summary of your recent academic performance.
            </p>
          </div>
        </header>

        <div className="p-8 max-w-7xl mx-auto w-full space-y-8">
          {/* STAT CARDS */}
          <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-100 flex items-center gap-5 border-l-4 border-l-blue-500">
              <div className="p-4 bg-blue-50 rounded-xl text-blue-600 text-2xl">📈</div>
              <div>
                <p className="text-sm font-bold text-gray-500 uppercase tracking-wider">Overall Average Grade</p>
                {isLoading ? (
                  <div className="h-8 w-20 bg-gray-200 rounded animate-pulse mt-1" />
                ) : (
                  <p className="text-3xl font-extrabold text-gray-800">{overallAverage}%</p>
                )}
              </div>
            </div>

            <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-100 flex items-center gap-5 border-l-4 border-l-emerald-500">
              <div className="p-4 bg-emerald-50 rounded-xl text-emerald-600 text-2xl">📝</div>
              <div>
                <p className="text-sm font-bold text-gray-500 uppercase tracking-wider">Graded Assessments</p>
                {isLoading ? (
                  <div className="h-8 w-10 bg-gray-200 rounded animate-pulse mt-1" />
                ) : (
                  <p className="text-3xl font-extrabold text-gray-800">{assessments.length}</p>
                )}
              </div>
            </div>
          </section>

          {/* FILTERS + CARDS */}
          <section>
            <div className="flex flex-col lg:flex-row justify-between items-start lg:items-end gap-6 mb-8 bg-white p-5 rounded-2xl border border-gray-100 shadow-sm">
              <div className="flex flex-col sm:flex-row gap-5 w-full lg:w-auto">
                <div className="flex-1 sm:flex-none min-w-[200px]">
                  <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">
                    Semester
                  </label>
                  <select
                    value={selectedSemester}
                    onChange={handleSemesterChange}
                    className="w-full bg-gray-50 border border-gray-200 text-sm font-bold text-gray-700 rounded-xl px-4 py-2.5 outline-none focus:bg-white focus:ring-2 focus:ring-blue-500 transition cursor-pointer"
                  >
                    <option value="All Semesters">All Semesters</option>
                    {availableSemesters.map((sem) => (
                      <option key={sem} value={sem}>{sem}</option>
                    ))}
                  </select>
                </div>
                <div className="flex-1 sm:flex-none min-w-[250px]">
                  <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">
                    Course
                  </label>
                  <select
                    value={selectedCourseFilter}
                    onChange={(e) => setSelectedCourseFilter(e.target.value)}
                    className="w-full bg-gray-50 border border-gray-200 text-sm font-bold text-gray-700 rounded-xl px-4 py-2.5 outline-none focus:bg-white focus:ring-2 focus:ring-blue-500 transition cursor-pointer"
                  >
                    <option value="All Courses">All Courses</option>
                    {availableCoursesForSemester.map((course) => (
                      <option key={course} value={course}>{course}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">
                  Assessment Type
                </label>
                <div className="flex bg-gray-100 p-1 rounded-xl border border-gray-200">
                  {(['All', 'Midterm', 'Final Term'] as AssessmentFilter[]).map((type) => (
                    <button
                      key={type}
                      onClick={() => setAssessmentFilter(type)}
                      className={`px-5 py-2 text-sm font-bold rounded-lg transition-all ${
                        assessmentFilter === type
                          ? 'bg-white text-blue-600 shadow-sm'
                          : 'text-gray-500 hover:text-gray-700'
                      }`}
                    >
                      {type === 'All' ? 'All' : type + 's'}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* FIX: Show skeleton cards while loading instead of "No assessments found" */}
            {isLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {[1, 2, 3].map((i) => <SkeletonCard key={i} />)}
              </div>
            ) : filteredAssessments.length === 0 ? (
              <div className="bg-white rounded-2xl border border-dashed border-gray-300 p-12 text-center">
                <p className="text-gray-500 font-medium">No assessments found for the selected filters.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {filteredAssessments.map((assessment) => {
                  const percentage = Math.round((assessment.score / assessment.maxScore) * 100);
                  return (
                    <div
                      key={assessment.id}
                      className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 flex flex-col hover:shadow-lg hover:-translate-y-1 transition cursor-pointer group"
                      onClick={() => {
                        setSelectedAssessment(assessment);
                        if (assessment.questionBreakdown && assessment.questionBreakdown.length > 0) {
                          setSelectedQuestion(assessment.questionBreakdown[0]);
                        } else {
                          setSelectedQuestion(null);
                        }
                      }}
                    >
                      <div className="flex justify-between items-start mb-4">
                        <div className="flex flex-col gap-1.5">
                          <span className="text-xs font-extrabold text-blue-600 bg-blue-50 px-2.5 py-1 rounded-md uppercase tracking-wider w-fit">
                            {assessment.courseCode}
                          </span>
                          <span className="text-[10px] font-bold text-purple-600 bg-purple-50 px-2 py-0.5 rounded uppercase tracking-wider w-fit">
                            {assessment.assessmentType}
                          </span>
                        </div>
                        <span className="text-xs font-bold text-gray-400">{assessment.datePublished}</span>
                      </div>

                      <h3 className="font-extrabold text-lg text-gray-800 mb-1 group-hover:text-blue-600 transition">
                        {assessment.assessmentName}
                      </h3>
                      <p className="text-sm text-gray-500 font-medium mb-6">{assessment.course}</p>

                      <div className="mt-auto">
                        <div className="flex justify-between items-end mb-2">
                          <span className="text-3xl font-extrabold text-gray-900">
                            {assessment.score}
                            <span className="text-lg text-gray-400 font-medium">/{assessment.maxScore}</span>
                          </span>
                          <span className="text-sm font-bold text-gray-600">{percentage}%</span>
                        </div>
                        <div className="w-full bg-gray-100 rounded-full h-2.5 mb-4 overflow-hidden">
                          <div
                            className={`h-2.5 rounded-full ${getProgressColor(assessment.status)}`}
                            style={{ width: `${percentage}%` }}
                          />
                        </div>
                      </div>

                      <button className="w-full py-2.5 bg-gray-50 group-hover:bg-blue-50 text-gray-600 group-hover:text-blue-700 text-sm font-bold rounded-xl border border-gray-200 group-hover:border-blue-200 transition flex justify-center items-center gap-2">
                        🔍 View Details & Feedback
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
};

export default StudentDashboard;