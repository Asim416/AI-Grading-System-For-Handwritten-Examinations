import React, { useState, useRef } from 'react';
import type { Course, CLOItem, PLOItem, MappingItem } from '../../pages/FacultyDashboard';

interface CourseSetupProps {
  courses: Course[];
  activeCourseId: string;
  activeCourseName: string;
  dbCLOs: CLOItem[];
  dbPLOs: PLOItem[];
  setActiveCourseId: (id: string) => void;
  setActiveCourseName: (name: string) => void;
  onCreateCourse: (name: string, code: string) => Promise<void>;
  onExtractCLOs: (file: File) => Promise<any>;
  onSaveOBE: (clos: CLOItem[], plos: PLOItem[], mappings: MappingItem[]) => Promise<void>;
}

export const CourseSetupTab: React.FC<CourseSetupProps> = ({
  courses, activeCourseId, activeCourseName, dbCLOs, dbPLOs,
  setActiveCourseId, setActiveCourseName, onCreateCourse, onExtractCLOs, onSaveOBE
}) => {
  // 1. ALL LOCAL UI STATES (Moved here from the parent)
  const [newCourseName, setNewCourseName] = useState('');
  const [newCourseCode, setNewCourseCode] = useState('');
  
  const [obeInputMethod, setObeInputMethod] = useState<'upload' | 'manual'>('manual');
  
  // File Upload States
  const [cloUploadFile, setCloUploadFile] = useState<File | null>(null);
  const cloUploadRef = useRef<HTMLInputElement>(null);
  const [isExtractingCLOs, setIsExtractingCLOs] = useState<boolean>(false);
  const [extractedOBE, setExtractedOBE] = useState<{clos: CLOItem[], plos: PLOItem[], clo_plo_mapping: MappingItem[]} | null>(null);
  
  // Manual Entry States
  const [manualCLOs, setManualCLOs] = useState<CLOItem[]>([]);
  const [manualPLOs, setManualPLOs] = useState<PLOItem[]>([]);
  const [manualMappings, setManualMappings] = useState<MappingItem[]>([]);
  const [cloInputNo, setCloInputNo] = useState<number>(1);
  const [cloInputDesc, setCloInputDesc] = useState<string>('');
  const [cloInputLevel, setCloInputLevel] = useState<string>('C1');
  const [ploInputNo, setPloInputNo] = useState<number>(1);
  const [ploInputDesc, setPloInputDesc] = useState<string>('');
  const [ploInputEmphasis, setPloInputEmphasis] = useState<number>(1);
  const [mapCloNo, setMapCloNo] = useState<number>(1);
  const [mapPloNo, setMapPloNo] = useState<number>(1);
  
  // Save States
  const [isSavingOBE, setIsSavingOBE] = useState<boolean>(false);
  const [obeSaveStatus, setObeSaveStatus] = useState<string>('');

  // 2. INTERNAL WRAPPER FUNCTIONS (To handle loading states safely)
  const handleLocalCreateCourse = async () => {
    if (!newCourseName || !newCourseCode) {
      alert("Please enter both Course Name and Course Code.");
      return;
    }
    await onCreateCourse(newCourseName, newCourseCode);
    setNewCourseName('');
    setNewCourseCode('');
  };

  const handleLocalExtract = async () => {
    if (!cloUploadFile) return;
    setIsExtractingCLOs(true);
    try {
      const data = await onExtractCLOs(cloUploadFile);
      setExtractedOBE(data);
    } catch (e) {
      console.error(e);
    } finally {
      setIsExtractingCLOs(false);
    }
  };

  const handleLocalSave = async (clos: CLOItem[], plos: PLOItem[], mappings: MappingItem[]) => {
    setIsSavingOBE(true);
    try {
      await onSaveOBE(clos, plos, mappings);
      setObeSaveStatus('✅ OBE structure saved successfully!');
      setManualCLOs([]); setManualPLOs([]); setManualMappings([]);
      setExtractedOBE(null);
      setTimeout(() => setObeSaveStatus(''), 4000);
    } catch (e) {
      console.error(e);
    } finally {
      setIsSavingOBE(false);
    }
  };

  // 3. THE CLEAN RENDER BLOCK (No more activeTab checks!)
  return (
    <div className="flex flex-col gap-8 animate-fadeIn max-w-5xl mx-auto">
      {/* Section 1: Create or Load Course */}
      <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
        <h2 className="text-xl font-bold text-gray-800 mb-4 border-b pb-4">1. Create or Load a Course</h2>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">

          {/* Create New */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider">Create New Course</h3>
            <div>
              <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">Course Name</label>
              <input
                type="text" placeholder="e.g. Data Structures"
                value={newCourseName} onChange={e => setNewCourseName(e.target.value)}
                className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-500 uppercase tracking-wider mb-1">Course Code</label>
              <input
                type="text" placeholder="e.g. CS-201"
                value={newCourseCode} onChange={e => setNewCourseCode(e.target.value)}
                className="w-full border border-gray-300 rounded-lg p-2.5 outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <button
              onClick={handleLocalCreateCourse}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2.5 rounded-xl transition shadow-md"
            >
              ➕ Create & Activate Course
            </button>
          </div>

          {/* Load Existing */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider">Load Existing Course</h3>
            {courses.length === 0 ? (
              <p className="text-sm text-gray-400 italic">No courses yet. Create one first.</p>
            ) : (
              <select
                value={activeCourseId || ""}
                onChange={(e) => {
                  const selected = courses.find(c => c.id === e.target.value);
                  if (selected) {
                    setActiveCourseId(selected.id);
                    setActiveCourseName(`${selected.course_name} (${selected.course_code})`);
                  }
                }}
                className="w-full border-2 border-blue-100 rounded-lg p-3 outline-none focus:ring-2 focus:ring-blue-500 bg-gray-50 focus:bg-white transition"
              >
                <option value="" disabled>-- Select a course --</option>
                {courses.map(c => (
                  <option key={c.id} value={c.id}>{c.course_name} ({c.course_code})</option>
                ))}
              </select>
            )}
          </div>
        </div>

        {activeCourseId && (
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <p className="text-sm font-bold text-blue-800">📌 Active Course: {activeCourseName}</p>
          </div>
        )}
      </div>

      {/* Section 2: CLO & PLO Configuration — only if course is active */}
      {activeCourseId && (
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200">
          <h2 className="text-xl font-bold text-gray-800 mb-4 border-b pb-4">2. CLO & PLO Configuration</h2>

          {/* Input method toggle */}
          <div className="flex gap-3 mb-6">
            <button
              onClick={() => setObeInputMethod('manual')}
              className={`px-5 py-2 rounded-lg font-bold text-sm transition ${obeInputMethod === 'manual' ? 'bg-blue-600 text-white shadow' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
            >
              ✏️ Enter Manually
            </button>
            <button
              onClick={() => setObeInputMethod('upload')}
              className={`px-5 py-2 rounded-lg font-bold text-sm transition ${obeInputMethod === 'upload' ? 'bg-blue-600 text-white shadow' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
            >
              📄 Upload Course Document (PDF)
            </button>
          </div>

          {/* PDF Upload Method */}
          {obeInputMethod === 'upload' && (
            <div className="space-y-4">
              <p className="text-sm text-gray-500">Upload your course outline or OBE specification PDF. The AI will extract CLOs, PLOs, and their mappings automatically.</p>
              <div
                onClick={() => cloUploadRef.current?.click()}
                className="border-2 border-dashed border-blue-200 hover:border-blue-400 rounded-xl p-6 flex items-center gap-4 cursor-pointer bg-gray-50 hover:bg-blue-50 transition"
              >
                {cloUploadFile ? (
                  <div className="flex items-center gap-4 w-full">
                    <span className="text-2xl">📄</span>
                    <div className="flex-1">
                      <p className="font-bold text-blue-700">{cloUploadFile.name}</p>
                      <p className="text-xs text-gray-500">{(cloUploadFile.size / 1024).toFixed(1)} KB</p>
                    </div>
                    <button
                      onClick={(e) => { e.stopPropagation(); setCloUploadFile(null); if (cloUploadRef.current) cloUploadRef.current.value = ''; }}
                      className="text-sm font-bold text-red-500 hover:text-red-700 bg-red-50 px-3 py-1 rounded-lg"
                    >Remove</button>
                  </div>
                ) : (
                  <div className="flex items-center gap-3 text-gray-400">
                    <span className="text-3xl">📁</span>
                    <div>
                      <p className="font-bold text-gray-600">Click to upload course document PDF</p>
                      <p className="text-sm mt-0.5">AI will extract CLOs, PLOs, and mappings</p>
                    </div>
                  </div>
                )}
                <input type="file" ref={cloUploadRef} accept=".pdf" className="hidden"
                  onChange={e => { if (e.target.files?.[0]) setCloUploadFile(e.target.files[0]); }}
                />
              </div>
              <button
                onClick={handleLocalExtract}
                disabled={isExtractingCLOs || !cloUploadFile}
                className={`px-6 py-2.5 rounded-xl font-bold transition shadow-md ${isExtractingCLOs || !cloUploadFile ? 'bg-gray-200 text-gray-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-700 text-white'}`}
              >
                {isExtractingCLOs ? '🤖 Extracting...' : '🤖 Extract CLOs & PLOs from Document'}
              </button>

              {/* Extracted Preview */}
              {extractedOBE && (
                <div className="space-y-4 mt-4">
                  <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg">
                    <p className="text-sm font-bold text-emerald-700">
                      ✅ Extracted {extractedOBE.clos.length} CLOs, {extractedOBE.plos.length} PLOs, {extractedOBE.clo_plo_mapping.length} mappings. Review below.
                    </p>
                  </div>

                  <h4 className="font-bold text-gray-700">Extracted CLOs</h4>
                  {extractedOBE.clos.map((clo, idx) => (
                    <div key={idx} className="bg-blue-50/50 border border-blue-100 rounded-xl p-4 space-y-2">
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-blue-800 shrink-0">CLO {clo.clo_no}</span>
                        <select
                          value={clo.cognitive_level}
                          onChange={e => {
                            const updated = [...extractedOBE.clos];
                            updated[idx].cognitive_level = e.target.value;
                            setExtractedOBE({ ...extractedOBE, clos: updated });
                          }}
                          className="border border-blue-200 rounded px-2 py-1 text-xs font-bold text-blue-700 bg-white outline-none"
                        >
                          {['C1','C2','C3','C4','C5','C6'].map(l => <option key={l} value={l}>{l}</option>)}
                        </select>
                      </div>
                      <textarea
                        value={clo.description}
                        onChange={e => {
                          const updated = [...extractedOBE.clos];
                          updated[idx].description = e.target.value;
                          setExtractedOBE({ ...extractedOBE, clos: updated });
                        }}
                        className="w-full text-sm border border-blue-200 bg-white rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-400 resize-none h-16"
                      />
                    </div>
                  ))}

                  <h4 className="font-bold text-gray-700 mt-4">Extracted PLOs</h4>
                  {extractedOBE.plos.map((plo, idx) => (
                    <div key={idx} className="bg-purple-50/50 border border-purple-100 rounded-xl p-4 space-y-2">
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-purple-800 shrink-0">PLO {plo.plo_no}</span>
                        <select
                          value={plo.level_of_emphasis}
                          onChange={e => {
                            const updated = [...extractedOBE.plos];
                            updated[idx].level_of_emphasis = Number(e.target.value);
                            setExtractedOBE({ ...extractedOBE, plos: updated });
                          }}
                          className="border border-purple-200 rounded px-2 py-1 text-xs font-bold text-purple-700 bg-white outline-none"
                        >
                          <option value={1}>1 - High</option>
                          <option value={2}>2 - Medium</option>
                          <option value={3}>3 - Low</option>
                        </select>
                      </div>
                      <textarea
                        value={plo.description}
                        onChange={e => {
                          const updated = [...extractedOBE.plos];
                          updated[idx].description = e.target.value;
                          setExtractedOBE({ ...extractedOBE, plos: updated });
                        }}
                        className="w-full text-sm border border-purple-200 bg-white rounded-lg p-2 outline-none focus:ring-2 focus:ring-purple-400 resize-none h-16"
                      />
                    </div>
                  ))}

                  {obeSaveStatus && <p className="text-sm font-bold text-emerald-600 text-center">{obeSaveStatus}</p>}
                  <button
                    onClick={() => handleLocalSave(extractedOBE.clos, extractedOBE.plos, extractedOBE.clo_plo_mapping)}
                    disabled={isSavingOBE}
                    className={`w-full py-3 rounded-xl font-bold transition shadow-md ${isSavingOBE ? 'bg-gray-200 text-gray-400 cursor-not-allowed' : 'bg-emerald-600 hover:bg-emerald-700 text-white'}`}
                  >
                    {isSavingOBE ? 'Saving...' : '💾 Save CLOs, PLOs & Mappings to Database'}
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Manual Entry Method */}
          {obeInputMethod === 'manual' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              {/* CLOs */}
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider">CLOs</h3>
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200 space-y-3">
                  <div className="flex gap-2">
                    <div className="w-16">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">CLO #</label>
                      <input type="number" min={1} value={cloInputNo}
                        onChange={e => setCloInputNo(Number(e.target.value))}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 text-sm text-center"
                      />
                    </div>
                    <div className="flex-1">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">Description</label>
                      <input type="text" placeholder="e.g. Apply sorting algorithms..."
                        value={cloInputDesc} onChange={e => setCloInputDesc(e.target.value)}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 text-sm"
                      />
                    </div>
                    <div className="w-16">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">Level</label>
                      <select value={cloInputLevel} onChange={e => setCloInputLevel(e.target.value)}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 text-sm"
                      >
                        {['C1','C2','C3','C4','C5','C6'].map(l => <option key={l} value={l}>{l}</option>)}
                      </select>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      if (!cloInputDesc.trim()) { alert("Please enter a CLO description."); return; }
                      setManualCLOs([...manualCLOs, { clo_no: cloInputNo, description: cloInputDesc, cognitive_level: cloInputLevel }]);
                      setCloInputNo(cloInputNo + 1);
                      setCloInputDesc('');
                    }}
                    className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 rounded-lg text-sm transition"
                  >
                    ➕ Add CLO
                  </button>
                </div>
                {manualCLOs.length > 0 && (
                  <div className="space-y-2">
                    {manualCLOs.map((c, idx) => (
                      <div key={idx} className="flex items-start gap-2 bg-blue-50 border border-blue-100 rounded-lg p-3">
                        <span className="text-xs font-bold text-blue-700 shrink-0 mt-0.5">CLO{c.clo_no} ({c.cognitive_level})</span>
                        <span className="text-xs text-gray-700 flex-1">{c.description}</span>
                        <button onClick={() => setManualCLOs(manualCLOs.filter((_, i) => i !== idx))}
                          className="text-red-400 hover:text-red-600 text-sm font-bold shrink-0"
                        >&times;</button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* PLOs */}
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider">PLOs</h3>
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200 space-y-3">
                  <div className="flex gap-2">
                    <div className="w-16">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">PLO #</label>
                      <input type="number" min={1} value={ploInputNo}
                        onChange={e => setPloInputNo(Number(e.target.value))}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-purple-500 text-sm text-center"
                      />
                    </div>
                    <div className="flex-1">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">Description</label>
                      <input type="text" placeholder="e.g. Apply technical knowledge..."
                        value={ploInputDesc} onChange={e => setPloInputDesc(e.target.value)}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-purple-500 text-sm"
                      />
                    </div>
                    <div className="w-24">
                      <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">Emphasis</label>
                      <select value={ploInputEmphasis} onChange={e => setPloInputEmphasis(Number(e.target.value))}
                        className="w-full border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-purple-500 text-sm"
                      >
                        <option value={1}>1-High</option>
                        <option value={2}>2-Med</option>
                        <option value={3}>3-Low</option>
                      </select>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      if (!ploInputDesc.trim()) { alert("Please enter a PLO description."); return; }
                      setManualPLOs([...manualPLOs, { plo_no: ploInputNo, description: ploInputDesc, level_of_emphasis: ploInputEmphasis }]);
                      setPloInputNo(ploInputNo + 1);
                      setPloInputDesc('');
                    }}
                    className="w-full bg-purple-600 hover:bg-purple-700 text-white font-bold py-2 rounded-lg text-sm transition"
                  >
                    ➕ Add PLO
                  </button>
                </div>
                {manualPLOs.length > 0 && (
                  <div className="space-y-2">
                    {manualPLOs.map((p, idx) => (
                      <div key={idx} className="flex items-start gap-2 bg-purple-50 border border-purple-100 rounded-lg p-3">
                        <span className="text-xs font-bold text-purple-700 shrink-0 mt-0.5">PLO{p.plo_no}</span>
                        <span className="text-xs text-gray-700 flex-1">{p.description}</span>
                        <button onClick={() => setManualPLOs(manualPLOs.filter((_, i) => i !== idx))}
                          className="text-red-400 hover:text-red-600 text-sm font-bold shrink-0"
                        >&times;</button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Mappings */}
              <div className="lg:col-span-2 space-y-4">
                <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider">CLO → PLO Mappings</h3>
                <div className="bg-gray-50 p-4 rounded-xl border border-gray-200 flex items-end gap-3">
                  <div>
                    <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">CLO #</label>
                    <input type="number" min={1} value={mapCloNo} onChange={e => setMapCloNo(Number(e.target.value))}
                      className="w-20 border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-blue-500 text-sm text-center"
                    />
                  </div>
                  <span className="text-gray-400 font-bold mb-2">→</span>
                  <div>
                    <label className="block text-[10px] font-bold text-gray-500 uppercase mb-1">PLO #</label>
                    <input type="number" min={1} value={mapPloNo} onChange={e => setMapPloNo(Number(e.target.value))}
                      className="w-20 border border-gray-300 rounded-lg p-2 outline-none focus:ring-2 focus:ring-purple-500 text-sm text-center"
                    />
                  </div>
                  <button
                    onClick={() => {
                      const exists = manualMappings.some(m => m.clo_no === mapCloNo && m.plo_no === mapPloNo);
                      if (!exists) setManualMappings([...manualMappings, { clo_no: mapCloNo, plo_no: mapPloNo }]);
                    }}
                    className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white font-bold rounded-lg text-sm transition mb-0"
                  >
                    ➕ Add Mapping
                  </button>
                </div>
                {manualMappings.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {manualMappings.map((m, idx) => (
                      <div key={idx} className="flex items-center gap-1.5 bg-slate-100 border border-slate-200 rounded-full px-3 py-1.5">
                        <span className="text-xs font-bold text-slate-700">CLO{m.clo_no} → PLO{m.plo_no}</span>
                        <button onClick={() => setManualMappings(manualMappings.filter((_, i) => i !== idx))}
                          className="text-red-400 hover:text-red-600 text-sm font-bold"
                        >&times;</button>
                      </div>
                    ))}
                  </div>
                )}

                {obeSaveStatus && <p className="text-sm font-bold text-emerald-600 text-center">{obeSaveStatus}</p>}
                <button
                  onClick={() => handleLocalSave(manualCLOs, manualPLOs, manualMappings)}
                  disabled={isSavingOBE || manualCLOs.length === 0}
                  className={`w-full py-3 rounded-xl font-bold transition shadow-md ${isSavingOBE || manualCLOs.length === 0 ? 'bg-gray-200 text-gray-400 cursor-not-allowed' : 'bg-emerald-600 hover:bg-emerald-700 text-white'}`}
                >
                  {isSavingOBE ? 'Saving...' : '💾 Save All to Database'}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Section 3: Current OBE Structure in DB */}
      {activeCourseId && (
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-gray-200 mt-8">
          <h2 className="text-xl font-bold text-gray-800 mb-4 border-b pb-4">3. Current OBE Structure in Database</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div>
              <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider mb-3">CLOs ({dbCLOs.length})</h3>
              {dbCLOs.length === 0 ? (
                <p className="text-sm text-gray-400 italic bg-gray-50 p-3 rounded-lg border border-gray-100">No CLOs saved yet.</p>
              ) : (
                <div className="space-y-2">
                  {dbCLOs.map(c => (
                    <div key={c.id || c.clo_no} className="flex items-start gap-3 bg-blue-50 border border-blue-100 rounded-lg p-3">
                      <span className="text-xs font-bold text-blue-700 shrink-0 mt-0.5 bg-blue-100 px-2 py-0.5 rounded">CLO{c.clo_no} · {c.cognitive_level}</span>
                      <span className="text-xs text-gray-700">{c.description}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div>
              <h3 className="text-sm font-bold text-gray-600 uppercase tracking-wider mb-3">PLOs ({dbPLOs.length})</h3>
              {dbPLOs.length === 0 ? (
                <p className="text-sm text-gray-400 italic bg-gray-50 p-3 rounded-lg border border-gray-100">No PLOs saved yet.</p>
              ) : (
                <div className="space-y-2">
                  {dbPLOs.map(p => {
                    const empLabel = {1: 'High', 2: 'Medium', 3: 'Low'}[p.level_of_emphasis] || 'High';
                    return (
                      <div key={p.id || p.plo_no} className="flex items-start gap-3 bg-purple-50 border border-purple-100 rounded-lg p-3">
                        <span className="text-xs font-bold text-purple-700 shrink-0 mt-0.5 bg-purple-100 px-2 py-0.5 rounded">PLO{p.plo_no} · {empLabel}</span>
                        <span className="text-xs text-gray-700">{p.description}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};