import { useState } from 'react';
import { Link,useNavigate} from 'react-router-dom';

export default function Login() {
  const navigate = useNavigate();
  // 1. The States: Remembering what the user types and clicks
  const [role, setRole] = useState<'STUDENT' | 'FACULTY'>('STUDENT');
  const [identifier, setIdentifier] = useState(''); // Holds Roll Number OR Username
  const [password, setPassword] = useState('');

  // 2. The Submit Function: Now wired to FastAPI
  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault(); // Prevents the page from refreshing
    
    try {
      // Send the request to your FastAPI backend
      const response = await fetch("http://127.0.0.1:8000/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: identifier, // Sending the identifier as the email
          password: password,
        }),
      });

      const data = await response.json();

      if (response.ok) {
        // Success!
        alert(`Success! Logged in as ${data.role}`);
        
        // Save the secure token to the browser so the user stays logged in
        localStorage.setItem("token", data.access_token);
        localStorage.setItem("role", data.role);
        // --- THIS IS THE NEW REDIRECT CODE ---
        if (data.role === "faculty") {
            navigate("/faculty-dashboard");
        } else if (data.role === "student") {
            navigate("/student-dashboard");
        }
        
       
        
      } else {
        // Backend rejected the login (wrong password, etc.)
        alert(`Login failed: ${data.detail}`);
      }
    } catch (error) {
      console.error("Fetch error:", error);
      alert("Failed to connect to the backend server. Is Uvicorn running?");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-100 p-4">
      <div className="bg-white p-8 rounded-2xl shadow-xl w-full max-w-md">
        
        <div className="text-center mb-8">
          <h2 className="text-3xl font-bold text-gray-800">Welcome Back</h2>
          <p className="text-gray-500 mt-2">Sign in to the AI Grading System</p>
        </div>

        {/* The Toggle Switch */}
        <div className="flex bg-gray-200 p-1 rounded-lg mb-6">
          <button
            type="button"
            onClick={() => {
              setRole('STUDENT');
              setIdentifier(''); // Clear the input when switching roles
            }}
            className={`flex-1 py-2 text-sm font-semibold rounded-md transition-all ${
              role === 'STUDENT' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Student
          </button>
          <button
            type="button"
            onClick={() => {
              setRole('FACULTY');
              setIdentifier(''); // Clear the input when switching roles
            }}
            className={`flex-1 py-2 text-sm font-semibold rounded-md transition-all ${
              role === 'FACULTY' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Faculty
          </button>
        </div>

        {/* 3. The Form: Now connected to our handleLogin function */}
        <form className="space-y-4" onSubmit={handleLogin}>
          
          {role === 'STUDENT' ? (
            <div className="animate-fade-in">
              <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number</label>
              <input 
                type="text"
                inputMode="text" 
                placeholder="e.g., 23FA-001-CS"
                value={identifier} // Connects the input to our state
                onChange={(e) => setIdentifier(e.target.value)} // Updates state on every keystroke
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none uppercase"
                required
              />
            </div>
          ) : (
            <div className="animate-fade-in">
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input 
                type="email" 
                placeholder="xyz@uituniversity.edu"
                value={identifier} // Connects the input to our state
                onChange={(e) => setIdentifier(e.target.value)} // Updates state on every keystroke
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
                required
              />
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input 
              type="password" 
              placeholder="••••••••" 
              value={password} // Connects the input to our state
              onChange={(e) => setPassword(e.target.value)} // Updates state on every keystroke
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              required
            />
          </div>
          
          <button 
            type="submit" 
            className="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 rounded-lg transition-colors mt-6"
          >
            Sign In as {role === 'STUDENT' ? 'Student' : 'Faculty'}
          </button>
        </form>

        {/* 🚨 MOVE THIS BLOCK HERE 🚨 */}
        {/* It must be placed UNDER the </form> but BEFORE the next </div> */}
        <div className="mt-6 text-center text-sm text-gray-500">
          Don't have an account?{' '}
          <Link to="/register" className="text-blue-600 hover:underline font-semibold">
            Sign up here
          </Link>
        </div>

      </div> {/* <-- This closes the White Card */}
    </div> 
  );
}