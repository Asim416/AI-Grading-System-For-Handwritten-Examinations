import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom'; // Added useNavigate

export default function Register() {
  const [role, setRole] = useState<'STUDENT' | 'FACULTY'>('STUDENT');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [identifier, setIdentifier] = useState(''); 
  const [isLoading, setIsLoading] = useState(false); // Added loading state
  const [errorMessage, setErrorMessage] = useState(''); // Added error state
  const navigate = useNavigate(); // Added for redirecting after success

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMessage('');
    
    const newUser = {
      role,
      fullName,
      email,
      password,
      identifier // Roll Number for Students, empty for Faculty
    };

    try {
      // Sending the data to your FastAPI backend
      const response = await fetch("http://localhost:8000/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(newUser),
      });

      if (!response.ok) {
        // If the backend returns an error (e.g., email already exists)
        const errorData = await response.json();
        throw new Error(errorData.detail || "Registration failed");
      }

      // Success!
      alert(`Account created successfully for ${fullName}!`);
      navigate('/login'); // Redirect to login page

    } catch (error: any) {
      console.error("Registration error:", error);
      setErrorMessage(error.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-100 p-4">
      <div className="bg-white p-8 rounded-2xl shadow-xl w-full max-w-md my-8">
        
        <div className="text-center mb-8">
          <h2 className="text-3xl font-bold text-gray-800">Create Account</h2>
          <p className="text-gray-500 mt-2">Join the AI Grading System</p>
        </div>

        {/* --- ADDED ERROR MESSAGE DISPLAY --- */}
        {errorMessage && (
          <div className="mb-4 p-3 bg-red-100 border border-red-400 text-red-700 rounded">
            {errorMessage}
          </div>
        )}

        <div className="flex bg-gray-200 p-1 rounded-lg mb-6">
          <button
            type="button"
            onClick={() => {
              setRole('STUDENT');
              setIdentifier('');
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
              setIdentifier('');
            }}
            className={`flex-1 py-2 text-sm font-semibold rounded-md transition-all ${
              role === 'FACULTY' ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Faculty
          </button>
        </div>

        <form className="space-y-4" onSubmit={handleRegister}>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Full Name</label>
            <input 
              type="text"
              placeholder="e.g., Enter your name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">University Email</label>
            <input 
              type="email"
              placeholder="name@uituniversity.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              required
            />
          </div>

          {/* Only render the Roll Number input if the role is STUDENT */}
          {role === 'STUDENT' && (
            <div className="animate-fade-in">
              <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number</label>
              <input 
                type="text"
                placeholder="e.g., 23FA-001-CS"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none uppercase"
                required={role === 'STUDENT'}
              />
            </div>
          )}
        
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input 
              type="password" 
              placeholder="••••••••" 
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:outline-none"
              required
            />
          </div>

          {/* --- UPDATED BUTTON TO SHOW LOADING STATE --- */}
          <button 
            type="submit" 
            disabled={isLoading}
            className={`w-full text-white font-semibold py-3 rounded-lg transition-colors mt-6 ${
                isLoading ? 'bg-blue-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-700'
            }`}
          >
            {isLoading ? 'Creating Account...' : `Create ${role === 'STUDENT' ? 'Student' : 'Faculty'} Account`}
          </button>
        </form>

        <div className="mt-6 text-center text-sm text-gray-500">
          Already have an account?{' '}
          <Link to="/login" className="text-blue-600 hover:underline font-semibold">
            Sign in here
          </Link>
        </div>

      </div>
    </div>
  );
}