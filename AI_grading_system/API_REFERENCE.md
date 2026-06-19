# AI Grading System — API Reference
**For the React Frontend Team**

Base URL (development): `http://localhost:8000`

All responses are JSON. All request bodies are JSON unless noted.
File uploads use `multipart/form-data`.

---

## How the grading pipeline works

The grading job is long-running (30s–several minutes depending on batch size).
The frontend must NOT wait for it synchronously. The flow is:

```
1. POST /grade/batch  →  get back { job_id }
2. Poll GET /grade/status/{job_id} every 3 seconds
3. When status == "done"  →  read results from the response body
4. Render student cards from results
5. Faculty edits marks: PUT /grades/{grade_id}  (one call per question edited)
6. Faculty submits: POST /results/submit  { rolls: [...] }
```

---

## Endpoints

---

### System

#### `GET /health`
Confirm the API is running.

**Response**
```json
{ "status": "ok", "timestamp": "2025-01-01T00:00:00Z" }
```

---

### Exam Setup

#### `GET /papers`
Get all exam papers for the dropdown.

**Response**
```json
{
  "papers": [
    {
      "id": "uuid",
      "course_name": "Object Oriented Programming",
      "course_code": "CS-301",
      "created_at": "2025-01-01T00:00:00Z"
    }
  ]
}
```

---

#### `POST /papers`
Create a new exam paper.

**Request body**
```json
{
  "course_name": "Object Oriented Programming",
  "course_code": "CS-301"
}
```

**Response**
```json
{
  "paper_id": "uuid",
  "course_name": "Object Oriented Programming",
  "course_code": "CS-301"
}
```

---

#### `GET /papers/{paper_id}/questions`
Get all questions and rubrics for a paper.

**Response**
```json
{
  "questions": [
    {
      "id": "uuid",
      "question_no": 1,
      "question_text": "What is OOP?",
      "max_marks": 10,
      "model_answer": "OOP is...",
      "rubric": [
        {
          "criterion": "Definition",
          "details": "Must mention objects and classes",
          "max_marks_of_criterion": 5,
          "required": true
        }
      ]
    }
  ]
}
```

---

#### `POST /questions`
Save a question with its rubric and model answer in one call.

**Request body**
```json
{
  "paper_id": "uuid",
  "question_no": 1,
  "question_text": "What is OOP?",
  "max_marks": 10,
  "model_answer": "OOP is a paradigm...",
  "rubric": [
    {
      "criterion": "Definition",
      "max_marks": 5,
      "details": "Must mention objects and classes",
      "required": true
    },
    {
      "criterion": "Principles",
      "max_marks": 5,
      "details": "Must list at least 3 of the 4 core principles",
      "required": true
    }
  ]
}
```

**Response**
```json
{
  "question_id": "uuid",
  "question_no": 1,
  "message": "Question 1 saved successfully."
}
```

---

### Grading

#### `POST /grade/batch`
Upload student PDFs and start the grading pipeline.

**Content-Type:** `multipart/form-data`

**Form fields**
| Field | Type | Description |
|-------|------|-------------|
| `paper_id` | string | UUID of the exam paper to grade against |
| `files` | file[] | One or more PDF files |

**Example (JavaScript fetch)**
```javascript
const formData = new FormData();
formData.append("paper_id", "your-paper-uuid");
files.forEach(file => formData.append("files", file));

const res = await fetch("http://localhost:8000/grade/batch", {
  method: "POST",
  body: formData
});
const { job_id } = await res.json();
```

**Response**
```json
{
  "job_id": "uuid",
  "message": "Grading started for 3 file(s). Poll /grade/status/{job_id} for updates."
}
```

---

#### `GET /grade/status/{job_id}`
Poll for the status of a running grading job.

**Response (while running)**
```json
{
  "status": "running",
  "progress": 45,
  "current_file": "student_22FA066.pdf",
  "total_files": 3,
  "results": [],
  "error": null,
  "created_at": "2025-01-01T00:00:00Z"
}
```

**Response (when done)**
```json
{
  "status": "done",
  "progress": 100,
  "current_file": null,
  "total_files": 3,
  "results": [
    {
      "roll": "22FA-066-CS",
      "name": "Zaeem Syed",
      "file": "zaeem.pdf",
      "error": null,
      "total_awarded": 14.5,
      "total_max": 20,
      "answer_sheet_url": "https://supabase-url.../22FA-066-CS.pdf",
      "graded_questions": [
        {
          "id": "grade-uuid",
          "question_no": "1",
          "marks_awarded": 8,
          "max_marks": 10,
          "feedback": "Good explanation of OOP. Missing polymorphism.",
          "faculty_feedback": ""
        }
      ]
    },
    {
      "roll": null,
      "name": null,
      "file": "unreadable.pdf",
      "error": "Could not extract roll number from PDF.",
      "total_awarded": 0,
      "total_max": 0,
      "graded_questions": []
    }
  ],
  "error": null,
  "created_at": "2025-01-01T00:00:00Z"
}
```

**Suggested polling logic (React)**
```javascript
const pollStatus = async (jobId) => {
  const interval = setInterval(async () => {
    const res = await fetch(`http://localhost:8000/grade/status/${jobId}`);
    const data = await res.json();

    setProgress(data.progress);
    setCurrentFile(data.current_file);

    if (data.status === "done") {
      clearInterval(interval);
      setResults(data.results);
    }
    if (data.status === "failed") {
      clearInterval(interval);
      setError(data.error);
    }
  }, 3000); // poll every 3 seconds
};
```

---

### Student Results

#### `GET /students`
Get all graded students (for the student card list).

**Response**
```json
{
  "students": [
    {
      "roll": "22FA-066-CS",
      "name": "Zaeem Syed",
      "total_awarded": 14.5,
      "total_max": 20,
      "percentage": 72.5,
      "answer_sheet_url": "https://..."
    }
  ]
}
```

---

#### `GET /students/{roll}/results`
Get full grading details for one student (for the edit modal).

**Response**
```json
{
  "roll": "22FA-066-CS",
  "name": "Zaeem Syed",
  "total_awarded": 14.5,
  "total_max": 20,
  "percentage": 72.5,
  "answer_sheet_url": "https://...",
  "grades": [
    {
      "id": "grade-uuid",
      "question_no": "1",
      "marks_awarded": 8,
      "max_marks": 10,
      "feedback": "LLM feedback text here.",
      "faculty_feedback": ""
    },
    {
      "id": "grade-uuid-2",
      "question_no": "2",
      "marks_awarded": 6.5,
      "max_marks": 10,
      "feedback": "LLM feedback for Q2.",
      "faculty_feedback": "Good effort but definition was incomplete."
    }
  ]
}
```

---

#### `GET /students/{roll}/answer-sheet-url`
Get the direct PDF URL for a student's scanned answer sheet.

**Response**
```json
{
  "roll": "22FA-066-CS",
  "url": "https://huznivnk...supabase.co/storage/v1/object/public/answer_sheets/22FA-066-CS.pdf"
}
```

---

### Faculty Review

#### `PUT /grades/{grade_id}`
Update marks and/or faculty feedback for a single question grade.
Call this once per question when the faculty saves edits.

**Request body**
```json
{
  "marks_awarded": 7.5,
  "faculty_feedback": "Good answer but missed one key point."
}
```

**Response**
```json
{
  "grade_id": "uuid",
  "message": "Grade updated successfully."
}
```

---

#### `POST /results/submit`
Finalize and submit results for multiple students at once.
This is the "Submit All Results" button.

**Request body**
```json
{
  "rolls": ["22FA-066-CS", "22FA-067-CS", "22FA-068-CS"]
}
```

**Response**
```json
{
  "message": "Submitted 3 student result(s).",
  "summary": [
    { "roll": "22FA-066-CS", "submitted": true },
    { "roll": "22FA-067-CS", "submitted": true }
  ]
}
```

---

#### `POST /results/submit/{roll}`
Finalize result for a single student. Use this for per-student submit buttons.

**Response**
```json
{
  "roll": "22FA-066-CS",
  "message": "Result submitted successfully."
}
```

---

## Interactive Docs

When the API is running, visit:
- `http://localhost:8000/docs` — Swagger UI (try every endpoint in the browser)
- `http://localhost:8000/redoc` — ReDoc (cleaner reading format)

These are auto-generated. The React team can use Swagger to test all endpoints
before writing any frontend code.

---

## Error format

All errors follow this shape:
```json
{
  "detail": "Human readable error message here."
}
```

HTTP status codes used:
- `200` — success
- `400` — bad request (missing fields, invalid input)
- `404` — record not found
- `500` — server/database error
