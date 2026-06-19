const BASE_URL = "http://localhost:8000";
const getAuthHeader = () => {
    const token = localStorage.getItem("token") || ""; // Adjust this if you store your token differently
    return { 
        "Authorization": `Bearer ${token}`,
        "Content-Type": "application/json"
    };
};

export const api = {
    // --- NEW METHODS FOR DROPDOWNS ---
    getCourses: async () => {
        const response = await fetch(`${BASE_URL}/courses`);
        if (!response.ok) throw new Error("Failed to fetch courses");
        return response.json(); // Returns { courses: [...] }
    },

    getAssessments: async () => {
        const response = await fetch(`${BASE_URL}/api/rubrics`, {
            headers: getAuthHeader()
        });
        if (!response.ok) throw new Error("Failed to fetch assessments");
        return response.json(); // Returns { assessments: [...] }
    },
    // 1. Start the background grading job
    startBatchGrading: async (formData: FormData) => {
        const response = await fetch(`${BASE_URL}/grade/batch`, {
            method: "POST",
            body: formData,
        });
        if (!response.ok) throw new Error("Failed to start grading job");
        return response.json(); // Returns { job_id: "xyz" }
    },

    // 2. Poll the job status
    checkJobStatus: async (jobId: string) => {
        const response = await fetch(`${BASE_URL}/grade/status/${jobId}`);
        if (!response.ok) throw new Error("Failed to check status");
        return response.json(); // Returns { status: "processing" | "done", results?: [...] }
    },

    // 3. Get student results
    getStudentResults: async (rollNumber: string) => {
        const response = await fetch(`${BASE_URL}/students/${rollNumber}/results`);
        if (!response.ok) throw new Error("Failed to fetch student results");
        return response.json();
    }
};